"""
Sketch/Image Analyzer - Phase 8: Image/Sketch Understanding
Converts hand-drawn sketches and technical drawings into structured geometry
for FreeCAD sketch generation.

Pipeline: Image → Preprocessing → OCR → Primitive Detection → Dimension Extraction → Structured Geometry → CAD Commands
"""

import os
import json
import base64
import shutil
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, field, asdict
from enum import Enum
from pathlib import Path
import math
from sketch_vectorizer import OpenSourceSketchVectorizer, SketchVectorizerError


class ImageFormat(Enum):
    PNG = "png"
    JPG = "jpg"
    JPEG = "jpeg"
    BMP = "bmp"
    TIFF = "tiff"


class PrimitiveType(Enum):
    LINE = "line"
    CIRCLE = "circle"
    ARC = "arc"
    RECTANGLE = "rectangle"
    POLYLINE = "polyline"
    POINT = "point"
    TEXT = "text"
    DIMENSION = "dimension"


@dataclass
class Point2D:
    """2D point with optional label."""
    x: float
    y: float
    label: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        return {"x": self.x, "y": self.y, "label": self.label}
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Point2D":
        return cls(x=data["x"], y=data["y"], label=data.get("label", ""))


@dataclass
class Primitive:
    """A detected geometric primitive."""
    type: PrimitiveType
    id: str
    points: List[Point2D] = field(default_factory=list)
    properties: Dict[str, Any] = field(default_factory=dict)
    confidence: float = 1.0
    bbox: Tuple[float, float, float, float] = (0, 0, 0, 0)  # x, y, w, h
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "type": self.type.value,
            "id": self.id,
            "points": [p.to_dict() for p in self.points],
            "properties": self.properties,
            "confidence": self.confidence,
            "bbox": self.bbox
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Primitive":
        return cls(
            type=PrimitiveType(data["type"]),
            id=data["id"],
            points=[Point2D.from_dict(point) for point in data.get("points", [])],
            properties=data.get("properties", {}),
            confidence=data.get("confidence", 1.0),
            bbox=tuple(data.get("bbox", (0, 0, 0, 0))),
        )


@dataclass
class Dimension:
    """An extracted dimension with associated geometry."""
    id: str
    value: float
    unit: str = "mm"
    type: str = "linear"  # linear, angular, radial, diameter
    reference_points: List[Point2D] = field(default_factory=list)
    text_position: Optional[Point2D] = None
    associated_primitive: Optional[str] = None  # primitive id
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "value": self.value,
            "unit": self.unit,
            "type": self.type,
            "reference_points": [p.to_dict() for p in self.reference_points],
            "text_position": self.text_position.to_dict() if self.text_position else None,
            "associated_primitive": self.associated_primitive
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Dimension":
        text_position = data.get("text_position")
        return cls(
            id=data["id"],
            value=data["value"],
            unit=data.get("unit", "mm"),
            type=data.get("type", "linear"),
            reference_points=[
                Point2D.from_dict(point)
                for point in data.get("reference_points", [])
            ],
            text_position=Point2D.from_dict(text_position) if text_position else None,
            associated_primitive=data.get("associated_primitive"),
        )


@dataclass
class SketchAnalysis:
    """Complete analysis result for a sketch image."""
    image_path: str
    width: int
    height: int
    primitives: List[Primitive] = field(default_factory=list)
    dimensions: List[Dimension] = field(default_factory=list)
    ocr_results: List[Dict[str, Any]] = field(default_factory=list)
    constraints: List[Dict[str, Any]] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "image_path": self.image_path,
            "width": self.width,
            "height": self.height,
            "primitives": [p.to_dict() for p in self.primitives],
            "dimensions": [d.to_dict() for d in self.dimensions],
            "ocr_results": self.ocr_results,
            "constraints": self.constraints,
            "metadata": self.metadata
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SketchAnalysis":
        return cls(
            image_path=data["image_path"],
            width=data["width"],
            height=data["height"],
            primitives=[
                Primitive.from_dict(primitive)
                for primitive in data.get("primitives", [])
            ],
            dimensions=[
                Dimension.from_dict(dimension)
                for dimension in data.get("dimensions", [])
            ],
            ocr_results=data.get("ocr_results", []),
            constraints=data.get("constraints", []),
            metadata=data.get("metadata", {}),
        )


class ImagePreprocessor:
    """Image preprocessing for sketch analysis."""
    
    def __init__(self):
        self.target_size = (1024, 1024)
    
    def preprocess(self, image_path: str) -> Dict[str, Any]:
        """Preprocess image for analysis."""
        if not os.path.exists(image_path):
            return {"error": f"Image not found: {image_path}"}
        
        try:
            # Load image
            from PIL import Image
            img = Image.open(image_path)
            
            # Convert to RGB if needed
            if img.mode != 'RGB':
                img = img.convert('RGB')
            
            original_size = img.size
            
            # Resize if too large
            if max(img.size) > max(self.target_size):
                img.thumbnail(self.target_size, Image.Resampling.LANCZOS)
            
            # Convert to grayscale
            gray = img.convert('L')
            
            # Enhance contrast
            from PIL import ImageEnhance
            enhancer = ImageEnhance.Contrast(gray)
            gray = enhancer.enhance(2.0)
            
            # Convert to numpy for OpenCV
            import numpy as np
            gray_array = np.array(gray)
            
            # Apply Gaussian blur
            import cv2
            blurred = cv2.GaussianBlur(gray_array, (3, 3), 0)
            
            # Edge detection
            edges = cv2.Canny(blurred, 50, 150)
            
            # Morphological operations to clean up
            kernel = np.ones((2, 2), np.uint8)
            edges = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, kernel)
            
            # Convert back to PIL for further processing
            processed_img = Image.fromarray(edges)
            
            # Encode as base64 for API transport
            buffer = io.BytesIO()
            processed_img.save(buffer, format='PNG')
            encoded = base64.b64encode(buffer.getvalue()).decode('utf-8')
            
            return {
                "original_size": original_size,
                "processed_size": processed_img.size,
                "processed_image_base64": encoded,
                "edges_array": edges,
                "gray_array": gray_array
            }
            
        except Exception as e:
            return {"error": f"Preprocessing failed: {str(e)}"}


class OCREngine:
    """OCR for extracting text and dimensions from sketches."""
    
    def __init__(self):
        self.reader = None
    
    def _get_reader(self):
        """Lazy load EasyOCR reader."""
        if self.reader is None:
            try:
                import easyocr
                self.reader = easyocr.Reader(['en'])
            except Exception:
                # EasyOCR is optional; use the lighter local Tesseract engine when available.
                try:
                    import pytesseract
                    executable = os.environ.get("TESSERACT_CMD") or shutil.which("tesseract")
                    if not executable or not os.path.isfile(executable):
                        self.reader = None
                    else:
                        pytesseract.pytesseract.tesseract_cmd = executable
                        self.reader = "tesseract"
                except ImportError:
                    self.reader = None
        return self.reader
    
    def extract_text(self, image_path: str) -> List[Dict[str, Any]]:
        """Extract text with bounding boxes from image."""
        reader = self._get_reader()
        if reader is None:
            return [{"error": "No OCR engine available. Install easyocr or pytesseract."}]
        
        try:
            if reader == "tesseract":
                import pytesseract
                from PIL import Image
                img = Image.open(image_path)
                data = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT)
                
                results = []
                for i in range(len(data['text'])):
                    if data['text'][i].strip():
                        results.append({
                            "text": data['text'][i],
                            "bbox": (data['left'][i], data['top'][i], data['width'][i], data['height'][i]),
                            "confidence": data['conf'][i] / 100.0
                        })
                return results
            else:
                # EasyOCR
                results = reader.readtext(image_path)
                return [
                    {
                        "text": r[1],
                        "bbox": (r[0][0][0], r[0][0][1], r[0][2][0] - r[0][0][0], r[0][2][1] - r[0][0][1]),
                        "confidence": r[2]
                    }
                    for r in results
                ]
        except Exception as e:
            return [{"error": f"OCR failed: {str(e)}"}]
    
    def extract_dimensions(self, ocr_results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Extract dimension-like text from OCR results."""
        dimension_patterns = [
            r'(\d+(?:\.\d+)?)\s*(?:mm|cm|m|in)?',  # 10, 10.5, 10mm
            r'[Ø⌀]\s*(\d+(?:\.\d+)?)',  # Ø10, ⌀10
            r'[Rr]\s*(\d+(?:\.\d+)?)',  # R5, r5
            r'[Mm]\s*(\d+(?:\.\d+)?)',  # M5, m5 (thread)
        ]
        
        import re
        dimensions = []
        
        for result in ocr_results:
            text = result.get("text", "")
            if not text:
                continue
            
            for pattern in dimension_patterns:
                matches = re.finditer(pattern, text)
                for match in matches:
                    try:
                        value = float(match.group(1))
                        dimensions.append({
                            "raw_text": text,
                            "value": value,
                            "unit": "mm",  # Default
                            "bbox": result.get("bbox"),
                            "pattern": pattern
                        })
                    except:
                        pass
        
        return dimensions


class PrimitiveDetector:
    """Detects geometric primitives from edge maps."""
    
    def __init__(self):
        pass
    
    def detect_primitives(self, edges_array, gray_array) -> List[Primitive]:
        """Detect lines, circles, arcs, rectangles from edge map."""
        import cv2
        import numpy as np
        
        primitives = []
        
        # Detect lines using HoughLinesP
        lines = cv2.HoughLinesP(edges_array, 1, np.pi/180, threshold=50, 
                                minLineLength=30, maxLineGap=10)
        
        if lines is not None:
            for i, line in enumerate(lines):
                x1, y1, x2, y2 = line[0]
                primitives.append(Primitive(
                    type=PrimitiveType.LINE,
                    id=f"line_{i}",
                    points=[Point2D(x=x1, y=y1), Point2D(x=x2, y=y2)],
                    properties={"length": math.hypot(x2-x1, y2-y1)},
                    bbox=(min(x1,x2), min(y1,y2), abs(x2-x1), abs(y2-y1))
                ))
        
        # Detect circles using HoughCircles
        circles = cv2.HoughCircles(edges_array, cv2.HOUGH_GRADIENT, dp=1, 
                                    minDist=30, param1=50, param2=30, 
                                    minRadius=5, maxRadius=200)
        
        if circles is not None:
            circles = np.uint16(np.around(circles))
            for i, circle in enumerate(circles[0, :]):
                x, y, r = circle
                primitives.append(Primitive(
                    type=PrimitiveType.CIRCLE,
                    id=f"circle_{i}",
                    points=[Point2D(x=x, y=y)],
                    properties={"center": (x, y), "radius": r, "diameter": 2*r},
                    bbox=(x-r, y-r, 2*r, 2*r)
                ))
        
        # Detect rectangles (approximate from contours)
        contours, _ = cv2.findContours(edges_array, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        for i, contour in enumerate(contours):
            if cv2.contourArea(contour) < 100:
                continue
            
            # Approximate polygon
            epsilon = 0.02 * cv2.arcLength(contour, True)
            approx = cv2.approxPolyDP(contour, epsilon, True)
            
            if len(approx) == 4:
                # Rectangle
                pts = approx.reshape(-1, 2)
                primitives.append(Primitive(
                    type=PrimitiveType.RECTANGLE,
                    id=f"rect_{i}",
                    points=[Point2D(x=float(p[0]), y=float(p[1])) for p in pts],
                    properties={"area": cv2.contourArea(contour)},
                    bbox=cv2.boundingRect(contour)
                ))
            elif len(approx) > 4:
                # Check if it's a circle/ellipse approximation
                area = cv2.contourArea(contour)
                perimeter = cv2.arcLength(contour, True)
                if perimeter > 0:
                    circularity = 4 * math.pi * area / (perimeter * perimeter)
                    if circularity > 0.7:
                        # Likely a circle
                        (x, y), radius = cv2.minEnclosingCircle(contour)
                        primitives.append(Primitive(
                            type=PrimitiveType.CIRCLE,
                            id=f"circle_contour_{i}",
                            points=[Point2D(x=x, y=y)],
                            properties={"center": (x, y), "radius": radius, "diameter": 2*radius},
                            bbox=(x-radius, y-radius, 2*radius, 2*radius)
                        ))
        
        return primitives


class DimensionExtractor:
    """Extract dimensions from detected primitives and OCR text."""
    
    def __init__(self):
        pass
    
    def extract(self, primitives: List[Primitive], ocr_dimensions: List[Dict[str, Any]], 
                image_width: int, image_height: int) -> List[Dimension]:
        """Extract dimensions by combining geometric analysis with OCR."""
        dimensions = []
        
        # From OCR text
        for ocr_dim in ocr_dimensions:
            if "error" in ocr_dim:
                continue
            dim = Dimension(
                id=f"dim_ocr_{len(dimensions)}",
                value=ocr_dim["value"],
                unit=ocr_dim.get("unit", "mm"),
                type="linear",
                text_position=Point2D(x=ocr_dim["bbox"][0], y=ocr_dim["bbox"][1]) if ocr_dim.get("bbox") else None
            )
            dimensions.append(dim)
        
        # From geometric primitives (infer dimensions)
        for prim in primitives:
            if prim.type == PrimitiveType.LINE and len(prim.points) == 2:
                p1, p2 = prim.points[0], prim.points[1]
                length = math.hypot(p2.x - p1.x, p2.y - p1.y)
                if length > 10:  # Filter noise
                    dim = Dimension(
                        id=f"dim_geo_{len(dimensions)}",
                        value=length,
                        unit="px",  # Would need calibration
                        type="linear",
                        reference_points=[p1, p2],
                        associated_primitive=prim.id
                    )
                    dimensions.append(dim)
            
            elif prim.type == PrimitiveType.CIRCLE:
                radius = prim.properties.get("radius", 0)
                if radius > 5:
                    dim = Dimension(
                        id=f"dim_geo_{len(dimensions)}",
                        value=2 * radius,
                        unit="px",
                        type="diameter",
                        reference_points=[prim.points[0]],
                        associated_primitive=prim.id
                    )
                    dimensions.append(dim)
        
        return dimensions


class ConstraintInferrer:
    """Infers geometric constraints from detected primitives."""
    
    def infer(self, primitives: List[Primitive], dimensions: List[Dimension]) -> List[Dict[str, Any]]:
        """Infer geometric constraints from primitive relationships."""
        constraints = []
        
        # Check for parallel lines
        lines = [p for p in primitives if p.type == PrimitiveType.LINE]
        for i, line1 in enumerate(lines):
            for line2 in lines[i+1:]:
                angle1 = math.atan2(line1.points[1].y - line1.points[0].y,
                                   line1.points[1].x - line1.points[0].x)
                angle2 = math.atan2(line2.points[1].y - line2.points[0].y,
                                   line2.points[1].x - line2.points[0].x)
                angle_diff = abs(angle1 - angle2)
                if angle_diff < 0.05 or abs(angle_diff - math.pi) < 0.05:
                    constraints.append({
                        "type": "parallel",
                        "primitives": [line1.id, line2.id],
                        "confidence": 0.8
                    })
                elif abs(angle_diff - math.pi/2) < 0.05:
                    constraints.append({
                        "type": "perpendicular",
                        "primitives": [line1.id, line2.id],
                        "confidence": 0.8
                    })
        
        # Check for coincident endpoints
        for i, prim1 in enumerate(primitives):
            for prim2 in primitives[i+1:]:
                for p1 in prim1.points:
                    for p2 in prim2.points:
                        dist = math.hypot(p1.x - p2.x, p1.y - p2.y)
                        if dist < 5:  # Threshold for coincidence
                            constraints.append({
                                "type": "coincident",
                                "primitives": [prim1.id, prim2.id],
                                "points": [p1.to_dict(), p2.to_dict()],
                                "confidence": 0.7
                            })
        
        # Check for concentric circles
        circles = [p for p in primitives if p.type == PrimitiveType.CIRCLE]
        for i, c1 in enumerate(circles):
            for c2 in circles[i+1:]:
                center1 = c1.points[0]
                center2 = c2.points[0]
                dist = math.hypot(center1.x - center2.x, center1.y - center2.y)
                if dist < 3:
                    constraints.append({
                        "type": "concentric",
                        "primitives": [c1.id, c2.id],
                        "confidence": 0.9
                    })
        
        return constraints


class SketchToCADConverter:
    """Converts analyzed sketch to FreeCAD commands."""
    
    def __init__(self):
        pass
    
    def convert(self, analysis: SketchAnalysis, scale: float = 1.0) -> List[Dict[str, Any]]:
        """Convert sketch analysis to FreeCAD command sequence."""
        commands = []
        
        # Create document and sketch
        commands.append({
            "operation": "create_document",
            "parameters": {"name": "SketchedPart"}
        })
        commands.append({
            "operation": "create_body",
            "parameters": {"body_name": "Body"}
        })
        commands.append({
            "operation": "create_sketch",
            "parameters": {"id": "Sketch001", "body_name": "Body"}
        })
        
        # Add primitives to sketch
        for prim in analysis.primitives:
            if prim.type == PrimitiveType.LINE and len(prim.points) == 2:
                p1, p2 = prim.points[0], prim.points[1]
                commands.append({
                    "operation": "add_line",
                    "parameters": {
                        "start_point": [p1.x * scale, p1.y * scale, 0],
                        "end_point": [p2.x * scale, p2.y * scale, 0],
                        "sketch_name": "Sketch001"
                    }
                })
            elif prim.type == PrimitiveType.CIRCLE and prim.points:
                center = prim.points[0]
                radius = prim.properties.get("radius", 0)
                commands.append({
                    "operation": "add_circle",
                    "parameters": {
                        "center": [center.x * scale, center.y * scale, 0],
                        "radius": radius * scale,
                        "sketch_name": "Sketch001"
                    }
                })
            elif prim.type == PrimitiveType.RECTANGLE and len(prim.points) >= 4:
                # Use first 4 points
                pts = prim.points[:4]
                # Calculate center and dimensions
                xs = [p.x for p in pts]
                ys = [p.y for p in pts]
                cx, cy = sum(xs)/4, sum(ys)/4
                w = max(xs) - min(xs)
                h = max(ys) - min(ys)
                commands.append({
                    "operation": "add_rectangle",
                    "parameters": {
                        "center": [cx * scale, cy * scale, 0],
                        "width": w * scale,
                        "height": h * scale,
                        "sketch_name": "Sketch001"
                    }
                })
            elif prim.type == PrimitiveType.POLYLINE and len(prim.points) >= 2:
                points = [
                    [point.x * scale, (analysis.height - point.y) * scale, 0]
                    for point in prim.points
                ]
                segments = list(zip(points[:-1], points[1:]))
                if prim.properties.get("closed"):
                    segments.append((points[-1], points[0]))
                for start_point, end_point in segments:
                    commands.append({
                        "operation": "add_line",
                        "parameters": {
                            "start_point": start_point,
                            "end_point": end_point,
                            "sketch_name": "Sketch001"
                        }
                    })
        
        # Add constraints from inferred constraints
        for constraint in analysis.constraints:
            if constraint["type"] in ["parallel", "perpendicular", "coincident", "concentric"]:
                # Map to FreeCAD constraint types
                constraint_map = {
                    "parallel": "parallel",
                    "perpendicular": "perpendicular",
                    "coincident": "coincident",
                    "concentric": "concentric"
                }
                # Note: Actual constraint indices would need proper mapping
                # This is a simplified version
                pass
        
        # Add dimensions as constraints
        for dim in analysis.dimensions:
            if dim.type in ["linear", "diameter"] and dim.reference_points:
                # Would add distance/diameter constraints
                pass
        
        return commands


class SketchAnalyzer:
    """Main entry point for sketch/image analysis."""
    
    def __init__(self, cad_platform=None, vectorizer=None):
        self.preprocessor = ImagePreprocessor()
        self.ocr = OCREngine()
        self.detector = PrimitiveDetector()
        self.dim_extractor = DimensionExtractor()
        self.constraint_inferrer = ConstraintInferrer()
        self.converter = SketchToCADConverter()
        self.vectorizer = vectorizer or OpenSourceSketchVectorizer()
    
    def analyze(self, image_path: str) -> Dict[str, Any]:
        """Analyze a sketch image and return structured geometry."""
        if not os.path.exists(image_path):
            return {"error": f"Image not found: {image_path}"}
        
        # Preprocess
        preprocess_result = self.preprocessor.preprocess(image_path)
        if "error" in preprocess_result:
            return preprocess_result
        
        # Load image for size info
        from PIL import Image
        img = Image.open(image_path)
        width, height = img.size
        
        # OCR
        ocr_results = self.ocr.extract_text(image_path)
        ocr_dimensions = self.ocr.extract_dimensions(ocr_results)
        
        # Detect primitives
        edges = preprocess_result.get("edges_array")
        gray = preprocess_result.get("gray_array")
        
        if edges is not None:
            primitives = self.detector.detect_primitives(edges, preprocess_result.get("gray_array"))
        else:
            primitives = []
        
        # Extract dimensions
        dimensions = self.dim_extractor.extract(primitives, ocr_dimensions, width, height)
        
        # Infer constraints
        constraints = self.constraint_inferrer.infer(primitives, dimensions)
        
        # Build analysis result
        analysis = SketchAnalysis(
            image_path=image_path,
            width=width,
            height=height,
            primitives=primitives,
            dimensions=dimensions,
            ocr_results=ocr_results,
            constraints=constraints,
            metadata={"scale": 1.0}
        )
        
        return analysis.to_dict()
    
    def analyze_with_opensource_vectorizer(
        self,
        image_path: str,
        auto_crop: bool = True,
        reference_points: Optional[List[List[float]]] = None,
        reference_length_mm: Optional[float] = None,
        width_mm: Optional[float] = None,
        ortho_snap: float = 0.0,
    ) -> Dict[str, Any]:
        """Vectorize a sketch with the MIT-licensed sketch-to-cad CLI."""
        try:
            trace = self.vectorizer.vectorize(
                image_path,
                auto_crop=auto_crop,
                reference_points=reference_points,
                reference_length_mm=reference_length_mm,
                width_mm=width_mm,
                ortho_snap=ortho_snap,
            )
        except SketchVectorizerError as exc:
            return {"error": str(exc)}

        width, height = trace["working_size"]
        primitives = []
        for index, stroke in enumerate(trace["strokes"]):
            points = [Point2D(x=float(x), y=float(y)) for x, y in stroke["points"]]
            if len(points) < 2:
                continue
            xs = [point.x for point in points]
            ys = [point.y for point in points]
            primitives.append(Primitive(
                type=PrimitiveType.POLYLINE,
                id=f"upstream_stroke_{index}",
                points=points,
                properties={
                    "closed": bool(stroke.get("closed", False)),
                    "units": "pixels",
                },
                bbox=(min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)),
            ))

        analysis = SketchAnalysis(
            image_path=image_path,
            width=int(width),
            height=int(height),
            primitives=primitives,
            metadata={
                "vectorizer": trace.get("upstream", {}),
                "mm_per_px": trace.get("mm_per_px", 1.0),
                "scale_source": trace.get("scale_source", "unscaled pixels"),
                "dimensions_note": "This vectorizer traces strokes; it does not OCR handwritten dimensions.",
            },
        )
        result = analysis.to_dict()
        result["vectorizer_trace"] = trace
        return result

    def analyze_and_convert(
        self,
        image_path: str,
        scale: float = 1.0,
        backend: str = "internal",
        auto_crop: bool = True,
        reference_points: Optional[List[List[float]]] = None,
        reference_length_mm: Optional[float] = None,
        width_mm: Optional[float] = None,
        ortho_snap: float = 0.0,
    ) -> Dict[str, Any]:
        """Analyze sketch and generate FreeCAD commands."""
        if backend == "sketch-to-cad":
            analysis_result = self.analyze_with_opensource_vectorizer(
                image_path,
                auto_crop=auto_crop,
                reference_points=reference_points,
                reference_length_mm=reference_length_mm,
                width_mm=width_mm,
                ortho_snap=ortho_snap,
            )
        elif backend == "internal":
            analysis_result = self.analyze(image_path)
        else:
            return {"error": f"Unknown sketch vectorizer backend: {backend}"}
        
        if "error" in analysis_result:
            return analysis_result
        
        # Restore typed geometry objects from the JSON-compatible analysis result.
        analysis = SketchAnalysis.from_dict(analysis_result)
        effective_scale = scale
        if backend == "sketch-to-cad":
            effective_scale *= float(analysis_result.get("metadata", {}).get("mm_per_px", 1.0))
        commands = self.converter.convert(analysis, effective_scale)
        
        return {
            "analysis": analysis_result,
            "freecad_commands": commands,
            "backend": backend,
        }


# Operations for FreeCADController
SKETCH_ANALYSIS_OPERATIONS = {
    "analyze_sketch_image": {
        "description": "Analyze sketch image and extract geometry",
        "parameters": {"file_path": {"type": "string"}},
        "required": ["file_path"]
    },
    "sketch_to_freecad": {
        "description": "Analyze sketch and generate FreeCAD commands",
        "parameters": {"file_path": {"type": "string"}, "scale": {"type": "number"}},
        "required": ["file_path"]
    }
}


def add_sketch_analysis_to_controller(controller):
    """Add sketch analysis operations to FreeCADController."""
    
    original_execute = controller.execute_command
    
    def execute_with_sketch(command: Dict[str, Any]) -> Dict[str, Any]:
        operation = command.get("operation")
        params = command.get("parameters", {})
        
        if operation == "analyze_sketch_image":
            analyzer = SketchAnalyzer(controller.cad_platform)
            return analyzer.analyze(params["file_path"])
        
        elif operation == "sketch_to_freecad":
            analyzer = SketchAnalyzer(controller.cad_platform)
            return analyzer.analyze_and_convert(params["file_path"], params.get("scale", 1.0))
        
        return original_execute(command)
    
    controller.execute_command = execute_with_sketch
    return controller


import io

if __name__ == "__main__":
    print("Sketch Analyzer - Phase 8")
    print("=" * 50)
    print("Pipeline:")
    print("  1. Image Preprocessing (grayscale, contrast, edge detection)")
    print("  2. OCR (EasyOCR/Tesseract) - text & dimension extraction")
    print("  3. Primitive Detection (Hough lines, circles, contours)")
    print("  4. Dimension Extraction (OCR + geometric inference)")
    print("  5. Constraint Inference (parallel, perpendicular, coincident, concentric)")
    print("  6. FreeCAD Command Generation")
    print()
    print("Supported image formats:")
    for fmt in ImageFormat:
        print(f"  .{fmt.value}")
    print()
    print("Primitive types detected:")
    for pt in PrimitiveType:
        print(f"  {pt.value}")
    print()
    print("Operations:")
    for op, info in SKETCH_ANALYSIS_OPERATIONS.items():
        print(f"  {op}: {info['description']}")