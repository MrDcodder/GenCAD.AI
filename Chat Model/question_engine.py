"""
Question Engine - Phase 5: Cross-Questioning Engine
First-class component for intelligent, prioritized clarification questioning.
"""

from typing import Dict, Any, List, Optional, Literal, Set
from dataclasses import dataclass, field, asdict
from enum import Enum
import json


class FieldStatus(str, Enum):
    REQUIRED = "required"
    OPTIONAL = "optional"
    UNKNOWN = "unknown"
    ASSUMED = "assumed"
    CONFIRMED = "confirmed"


class PartType(str, Enum):
    PLATE = "plate"
    BRACKET = "bracket"
    SHAFT = "shaft"
    HOLE_PATTERN = "hole_pattern"
    CUSTOM = "custom"


@dataclass
class RequirementField:
    """A single requirement field with status tracking."""
    name: str
    path: str  # e.g., "dimensions.width"
    status: FieldStatus = FieldStatus.UNKNOWN
    value: Any = None
    assumed_value: Any = None
    question: Optional[str] = None
    impact_score: float = 0.0  # 0-1, higher = more critical
    category: str = ""
    dependencies: List[str] = field(default_factory=list)  # Other fields this depends on
    options: List[Any] = field(default_factory=list)
    
    def is_resolved(self) -> bool:
        return self.status in (FieldStatus.CONFIRMED, FieldStatus.ASSUMED)
    
    def is_critical(self) -> bool:
        return self.status == FieldStatus.REQUIRED and self.value is None


@dataclass
class RequirementSchema:
    """
    Complete requirement schema for a part type with status tracking.
    This is the core data structure for the questioning engine.
    """
    part_type: PartType = PartType.CUSTOM
    fields: Dict[str, RequirementField] = field(default_factory=dict)
    field_order: List[str] = field(default_factory=list)  # Priority order for questioning
    
    def __post_init__(self):
        if not self.fields:
            self._initialize_default_schema()
    
    def _initialize_default_schema(self):
        """Initialize default schema based on part type."""
        base_fields = {
            "part_type": RequirementField("part_type", "part_type", FieldStatus.CONFIRMED, self.part_type.value, impact_score=1.0, category="identity"),
            "dimensions.width": RequirementField("width", "dimensions.width", FieldStatus.REQUIRED, None, impact_score=1.0, category="dimensions"),
            "dimensions.height": RequirementField("height", "dimensions.height", FieldStatus.REQUIRED, None, impact_score=1.0, category="dimensions"),
            "dimensions.thickness": RequirementField("thickness", "dimensions.thickness", FieldStatus.REQUIRED, None, impact_score=0.9, category="dimensions"),
            "dimensions.diameter": RequirementField("diameter", "dimensions.diameter", FieldStatus.OPTIONAL, None, impact_score=0.8, category="dimensions"),
            "dimensions.length": RequirementField("length", "dimensions.length", FieldStatus.OPTIONAL, None, impact_score=0.8, category="dimensions"),
            "holes.diameter": RequirementField("hole_diameter", "holes.diameter", FieldStatus.OPTIONAL, None, impact_score=0.8, category="holes"),
            "holes.count": RequirementField("hole_count", "holes.count", FieldStatus.OPTIONAL, None, impact_score=0.7, category="holes"),
            "holes.pattern": RequirementField("hole_pattern", "holes.pattern", FieldStatus.OPTIONAL, None, impact_score=0.6, category="holes"),
            "holes.spacing": RequirementField("hole_spacing", "holes.spacing", FieldStatus.OPTIONAL, None, impact_score=0.6, category="holes"),
            "holes.positions": RequirementField("hole_positions", "holes.positions", FieldStatus.OPTIONAL, None, impact_score=0.7, category="holes"),
            "features.fillet_radius": RequirementField("fillet_radius", "features.fillet_radius", FieldStatus.OPTIONAL, None, impact_score=0.4, category="features"),
            "features.chamfer_distance": RequirementField("chamfer_distance", "features.chamfer_distance", FieldStatus.OPTIONAL, None, impact_score=0.4, category="features"),
            "features.keyway": RequirementField("keyway", "features.keyway", FieldStatus.OPTIONAL, None, impact_score=0.5, category="features"),
            "material": RequirementField("material", "material", FieldStatus.OPTIONAL, None, impact_score=0.7, category="material"),
            "manufacturing": RequirementField("manufacturing", "manufacturing", FieldStatus.OPTIONAL, None, impact_score=0.5, category="manufacturing"),
            "tolerances": RequirementField("tolerances", "tolerances", FieldStatus.OPTIONAL, None, impact_score=0.5, category="tolerances"),
            "surface_finish": RequirementField("surface_finish", "surface_finish", FieldStatus.OPTIONAL, None, impact_score=0.3, category="finish"),
            "load_requirements": RequirementField("load_requirements", "load_requirements", FieldStatus.OPTIONAL, None, impact_score=0.6, category="loads"),
            "assembly_constraints": RequirementField("assembly_constraints", "assembly_constraints", FieldStatus.OPTIONAL, None, impact_score=0.5, category="assembly"),
        }
        
        # Customize required fields per part type
        if self.part_type == PartType.PLATE:
            base_fields["dimensions.width"].status = FieldStatus.REQUIRED
            base_fields["dimensions.height"].status = FieldStatus.REQUIRED
            base_fields["dimensions.thickness"].status = FieldStatus.REQUIRED
        elif self.part_type == PartType.BRACKET:
            base_fields["dimensions.width"].status = FieldStatus.REQUIRED
            base_fields["dimensions.height"].status = FieldStatus.REQUIRED
            base_fields["dimensions.thickness"].status = FieldStatus.REQUIRED
            base_fields["holes.diameter"].status = FieldStatus.REQUIRED
            base_fields["holes.count"].status = FieldStatus.REQUIRED
        elif self.part_type == PartType.SHAFT:
            base_fields["dimensions.diameter"].status = FieldStatus.REQUIRED
            base_fields["dimensions.length"].status = FieldStatus.REQUIRED
            base_fields["dimensions.width"].status = FieldStatus.OPTIONAL
            base_fields["dimensions.height"].status = FieldStatus.OPTIONAL
            base_fields["dimensions.thickness"].status = FieldStatus.OPTIONAL
        elif self.part_type == PartType.HOLE_PATTERN:
            base_fields["holes.diameter"].status = FieldStatus.REQUIRED
            base_fields["holes.count"].status = FieldStatus.REQUIRED
            base_fields["holes.pattern"].status = FieldStatus.REQUIRED
            base_fields["holes.spacing"].status = FieldStatus.REQUIRED
            base_fields["dimensions.width"].status = FieldStatus.OPTIONAL
            base_fields["dimensions.height"].status = FieldStatus.OPTIONAL
            base_fields["dimensions.thickness"].status = FieldStatus.OPTIONAL
        
        # Add part-specific questions
        self._add_questions(base_fields)
        
        self.fields = base_fields
        self.field_order = self._compute_field_order()
    
    def _add_questions(self, fields: Dict[str, RequirementField]):
        """Add default questions for each field."""
        questions = {
            "dimensions.width": "What is the overall width (X dimension) in mm?",
            "dimensions.height": "What is the overall height (Y dimension) in mm?",
            "dimensions.thickness": "What is the thickness (Z dimension) in mm?",
            "dimensions.diameter": "What is the diameter in mm?",
            "dimensions.length": "What is the length in mm?",
            "holes.diameter": "What hole diameter do you need (e.g., M5 = 5mm)?",
            "holes.count": "How many holes?",
            "holes.pattern": "What hole pattern? (grid, circle, linear)",
            "holes.spacing": "What is the spacing between holes in mm?",
            "holes.positions": "What are the exact hole positions as [x, y] coordinates?",
            "features.fillet_radius": "What fillet radius? (0 for none)",
            "features.chamfer_distance": "What chamfer distance? (0 for none)",
            "features.keyway": "Do you need a keyway? (yes/no)",
            "material": "What material? (e.g., aluminum 6061, steel 1045, ABS, PETG)",
            "manufacturing": "How will this be manufactured? (cnc, 3d_print, sheet_metal, casting)",
            "tolerances": "What dimensional tolerances? (e.g., ±0.1mm)",
            "surface_finish": "What surface finish? (e.g., Ra 3.2, as-machined)",
            "load_requirements": "What loads will this part experience? (e.g., 500N axial, 20Nm torque)",
            "assembly_constraints": "Any assembly constraints? (e.g., must fit in 150mm envelope)",
        }
        
        for field_name, question in questions.items():
            if field_name in fields:
                fields[field_name].question = question
    
    def _compute_field_order(self) -> List[str]:
        """Compute priority order for questioning: required first, then by impact."""
        def sort_key(field_path: str) -> tuple:
            field = self.fields.get(field_path)
            if not field:
                return (999, 0)
            # Priority: required unfilled > assumed unfilled > optional unfilled > filled
            if field.status == FieldStatus.REQUIRED and field.value is None:
                priority = 0
            elif field.status == FieldStatus.ASSUMED and field.value is None:
                priority = 1
            elif field.status == FieldStatus.OPTIONAL and field.value is None:
                priority = 2
            else:
                priority = 3
            return (priority, -field.impact_score)
        
        unfilled = [p for p in self.fields if not self.fields[p].is_resolved()]
        return sorted(unfilled, key=sort_key)
    
    def get_next_question(self) -> Optional[RequirementField]:
        """Get the highest-priority unanswered question."""
        for path in self.field_order:
            field = self.fields.get(path)
            if field and not field.is_resolved():
                return field
        return None
    
    def set_value(self, path: str, value: Any, status: FieldStatus = FieldStatus.CONFIRMED):
        """Set a field value and update status."""
        if path in self.fields:
            self.fields[path].value = value
            self.fields[path].status = status
            self.field_order = self._compute_field_order()
    
    def assume_value(self, path: str, value: Any):
        """Set an assumed value (can be overridden by user)."""
        if path in self.fields:
            self.fields[path].assumed_value = value
            self.fields[path].status = FieldStatus.ASSUMED
            self.field_order = self._compute_field_order()
    
    def completeness_score(self) -> float:
        """Calculate overall completeness (0-1)."""
        if not self.fields:
            return 0.0
        total_weight = sum(1.0 for f in self.fields.values() if f.status == FieldStatus.REQUIRED)
        if total_weight == 0:
            return 1.0
        filled_weight = sum(1.0 for f in self.fields.values() 
                           if f.status == FieldStatus.REQUIRED and f.is_resolved())
        return filled_weight / total_weight
    
    def get_missing_required(self) -> List[RequirementField]:
        """Get all required fields that are not resolved."""
        return [f for f in self.fields.values() 
                if f.status == FieldStatus.REQUIRED and not f.is_resolved()]
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "part_type": self.part_type.value,
            "fields": {k: {
                "name": v.name,
                "path": v.path,
                "status": v.status.value,
                "value": v.value,
                "assumed_value": v.assumed_value,
                "question": v.question,
                "impact_score": v.impact_score,
                "category": v.category,
                "dependencies": v.dependencies,
                "options": v.options,
            } for k, v in self.fields.items()},
            "field_order": self.field_order,
            "completeness": self.completeness_score(),
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "RequirementSchema":
        schema = cls(PartType(data.get("part_type", "custom")))
        for path, field_data in data.get("fields", {}).items():
            if path in schema.fields:
                f = schema.fields[path]
                f.status = FieldStatus(field_data.get("status", "unknown"))
                f.value = field_data.get("value")
                f.assumed_value = field_data.get("assumed_value")
                f.question = field_data.get("question")
                f.impact_score = field_data.get("impact_score", 0)
                f.category = field_data.get("category", "")
                f.dependencies = field_data.get("dependencies", [])
                f.options = field_data.get("options", [])
        schema.field_order = data.get("field_order", schema._compute_field_order())
        return schema


class QuestionPrioritizer:
    """
    Scores and prioritizes questions based on:
    - Field status (required > optional)
    - Impact on downstream geometry
    - Dependency ordering
    - Information gain
    """
    
    # Impact weights per category
    CATEGORY_WEIGHTS = {
        "identity": 1.0,
        "dimensions": 1.0,
        "holes": 0.9,
        "material": 0.7,
        "features": 0.5,
        "manufacturing": 0.5,
        "tolerances": 0.5,
        "loads": 0.6,
        "assembly": 0.5,
        "finish": 0.3,
    }
    
    # Dependency graph: field -> fields that depend on it
    DEPENDENCIES = {
        "dimensions.width": ["holes.positions", "holes.spacing"],
        "dimensions.height": ["holes.positions", "holes.spacing"],
        "dimensions.diameter": ["holes.positions", "features.keyway"],
        "dimensions.length": ["features.keyway"],
        "holes.diameter": ["holes.pattern"],
        "holes.count": ["holes.pattern"],
        "holes.pattern": ["holes.positions"],
        "material": ["manufacturing", "tolerances", "surface_finish"],
        "manufacturing": ["tolerances", "surface_finish", "features.fillet_radius"],
    }
    
    def __init__(self, schema: RequirementSchema):
        self.schema = schema
    
    def compute_impact_score(self, field: RequirementField) -> float:
        """Compute dynamic impact score for a field."""
        base_impact = field.impact_score
        category_weight = self.CATEGORY_WEIGHTS.get(field.category, 0.5)
        
        # Boost for required fields
        if field.status == FieldStatus.REQUIRED:
            base_impact *= 1.5
        
        # Boost for fields with many dependents
        dependents = len(self.DEPENDENCIES.get(field.path, []))
        if dependents > 0:
            base_impact *= (1 + 0.1 * dependents)
        
        # Boost if this unlocks other questions
        unlocked = self._count_unlocked(field.path)
        if unlocked > 0:
            base_impact *= (1 + 0.05 * unlocked)
        
        return min(base_impact * category_weight, 1.0)
    
    def _count_unlocked(self, field_path: str) -> int:
        """Count how many fields would be unlocked by answering this."""
        unlocked = 0
        for dep_path in self.DEPENDENCIES.get(field_path, []):
            if dep_path in self.schema.fields:
                dep_field = self.schema.fields[dep_path]
                # Check if all dependencies for dep_field are met
                dep_dependencies = self.DEPENDENCIES.get(dep_path, [])
                all_met = all(
                    self.schema.fields.get(d, RequirementField("", "")).is_resolved()
                    for d in dep_dependencies
                )
                if all_met:
                    unlocked += 1
        return unlocked
    
    def prioritize_fields(self) -> List[str]:
        """Return field paths ordered by priority."""
        unfilled = [
            (path, self.compute_impact_score(self.schema.fields[path]))
            for path in self.schema.field_order
            if not self.schema.fields[path].is_resolved()
        ]
        unfilled.sort(key=lambda x: -x[1])
        return [path for path, _ in unfilled]


class QuestionEngine:
    """
    Main questioning engine - orchestrates the one-question-at-a-time flow.
    """
    
    def __init__(self, schema: RequirementSchema = None):
        self.schema = schema or RequirementSchema()
        self.prioritizer = QuestionPrioritizer(self.schema)
        self.question_history: List[Dict[str, Any]] = []
        self.answered_fields: Set[str] = set()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "schema": self.schema.to_dict(),
            "question_history": self.question_history,
            "answered_fields": sorted(self.answered_fields),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "QuestionEngine":
        engine = cls(RequirementSchema.from_dict(data["schema"]))
        engine.question_history = data.get("question_history", [])
        engine.answered_fields = set(data.get("answered_fields", []))
        return engine
    
    def get_next_question(self) -> Optional[Dict[str, Any]]:
        """Get the single highest-priority question."""
        # Check if we're complete enough to stop questioning
        if self.schema.completeness_score() >= 0.8:
            return None
        
        # Re-prioritize based on current state
        self.schema.field_order = self.prioritizer.prioritize_fields()
        
        field = self.schema.get_next_question()
        if not field:
            return None
        
        return {
            "field": field.path,
            "name": field.name,
            "question": field.question,
            "category": field.category,
            "status": field.status.value,
            "impact_score": field.impact_score,
            "assumed_value": field.assumed_value,
            "options": field.options,
            "dependencies": field.dependencies,
        }
    
    def answer_question(self, field_path: str, value: Any, 
                        status: FieldStatus = FieldStatus.CONFIRMED) -> bool:
        """Record answer and update schema."""
        if field_path not in self.schema.fields:
            return False
        
        field = self.schema.fields[field_path]
        field.value = value
        field.status = status
        
        if status == FieldStatus.CONFIRMED:
            self.answered_fields.add(field_path)
        
        # Recompute priorities
        self.schema.field_order = self.prioritizer.prioritize_fields()
        
        self.question_history.append({
            "field": field_path,
            "value": value,
            "status": status.value,
            "timestamp": len(self.question_history)
        })
        
        return True
    
    def assume_value(self, field_path: str, value: Any) -> bool:
        """Set an assumed value for a field."""
        return self.answer_question(field_path, value, FieldStatus.ASSUMED)
    
    def is_complete(self, threshold: float = 0.8) -> bool:
        """Check if questioning is complete."""
        return self.schema.completeness_score() >= threshold
    
    def get_progress(self) -> Dict[str, Any]:
        """Get current questioning progress."""
        return {
            "completeness": self.schema.completeness_score(),
            "total_fields": len(self.schema.fields),
            "answered": len(self.answered_fields),
            "required_remaining": len(self.schema.get_missing_required()),
            "next_question": self.get_next_question() is not None,
        }
    
    def get_requirements_dict(self) -> Dict[str, Any]:
        """Export current requirements as flat dict for downstream use."""
        result = {}
        for path, field in self.schema.fields.items():
            if field.is_resolved():
                result[path] = field.value
        return result


def create_schema_from_requirements(requirements: Dict[str, Any]) -> RequirementSchema:
    """Create a RequirementSchema from extracted requirements dict."""
    part_type_str = requirements.get("part_type", "custom")
    part_type = PartType(part_type_str) if part_type_str in [p.value for p in PartType] else PartType.CUSTOM
    
    schema = RequirementSchema(part_type)
    
    # Accept both the nested extraction schema and legacy flat requirement keys.
    field_mapping = {
        "dimensions": {
            "width": "dimensions.width",
            "height": "dimensions.height",
            "thickness": "dimensions.thickness",
            "diameter": "dimensions.diameter",
            "length": "dimensions.length",
        },
        "holes": {
            "diameter": "holes.diameter",
            "count": "holes.count",
            "pattern": "holes.pattern",
            "spacing": "holes.spacing",
            "positions": "holes.positions",
        },
        "features": {
            "fillet_radius": "features.fillet_radius",
            "chamfer_distance": "features.chamfer_distance",
            "keyway": "features.keyway",
        },
    }

    for group, fields in field_mapping.items():
        values = requirements.get(group, {})
        if isinstance(values, dict):
            for key, schema_path in fields.items():
                if values.get(key) is not None:
                    schema.set_value(schema_path, values[key])

    flat_field_mapping = {
        "width": "dimensions.width",
        "height": "dimensions.height",
        "thickness": "dimensions.thickness",
        "diameter": "dimensions.diameter",
        "length": "dimensions.length",
        "hole_diameter": "holes.diameter",
        "hole_count": "holes.count",
        "hole_pattern": "holes.pattern",
        "hole_spacing": "holes.spacing",
        "hole_positions": "holes.positions",
        "fillet_radius": "features.fillet_radius",
        "chamfer_distance": "features.chamfer_distance",
        "keyway": "features.keyway",
        "material": "material",
        "manufacturing": "manufacturing",
        "tolerances": "tolerances",
        "surface_finish": "surface_finish",
        "load_requirements": "load_requirements",
        "assembly_constraints": "assembly_constraints",
    }

    for req_key, schema_path in flat_field_mapping.items():
        if requirements.get(req_key) is not None:
            schema.set_value(schema_path, requirements[req_key])
    
    return schema


# Integration with existing agent
class QuestionEngineIntegration:
    """Integration layer for the existing CAD agent."""
    
    def __init__(self):
        self.engines: Dict[str, QuestionEngine] = {}  # session_id -> engine
    
    def start_session(self, session_id: str, requirements: Dict[str, Any]) -> QuestionEngine:
        """Start a new questioning session."""
        schema = create_schema_from_requirements(requirements)
        engine = QuestionEngine(schema)
        self.engines[session_id] = engine
        return engine
    
    def get_engine(self, session_id: str) -> Optional[QuestionEngine]:
        return self.engines.get(session_id)
    
    def get_next_question(self, session_id: str) -> Optional[Dict[str, Any]]:
        engine = self.engines.get(session_id)
        if engine:
            return engine.get_next_question()
        return None
    
    def answer_question(self, session_id: str, field_path: str, value: Any) -> bool:
        engine = self.engines.get(session_id)
        if engine:
            return engine.answer_question(field_path, value)
        return False
    
    def is_complete(self, session_id: str, threshold: float = 0.8) -> bool:
        engine = self.engines.get(session_id)
        if engine:
            return engine.is_complete(threshold)
        return True
    
    def get_requirements(self, session_id: str) -> Dict[str, Any]:
        engine = self.engines.get(session_id)
        if engine:
            return engine.get_requirements_dict()
        return {}


if __name__ == "__main__":
    # Demo
    schema = RequirementSchema(PartType.BRACKET)
    engine = QuestionEngine(schema)
    
    print("=== Question Engine Demo ===")
    print(f"Part type: {schema.part_type.value}")
    print(f"Initial completeness: {schema.completeness_score():.1%}")
    print(f"Field order: {schema.field_order[:5]}...")
    
    print("\n--- Questioning Flow ---")
    for i in range(8):
        q = engine.get_next_question()
        if not q:
            print("No more questions!")
            break
        print(f"\nQ{i+1}: {q['question']}")
        print(f"  Field: {q['field']} | Status: {q['status']} | Impact: {q['impact_score']:.2f}")
        
        # Simulate answers based on field path
        if q['field'] == "dimensions.width":
            engine.answer_question(q['field'], 100)
        elif q['field'] == "dimensions.height":
            engine.answer_question(q['field'], 80)
        elif q['field'] == "dimensions.thickness":
            engine.answer_question(q['field'], 8)
        elif q['field'] == "holes.diameter":
            engine.answer_question(q['field'], 6)
        elif q['field'] == "holes.count":
            engine.answer_question(q['field'], 4)
        elif q['field'] == "holes.pattern":
            engine.answer_question(q['field'], "grid")
        elif q['field'] == "material":
            engine.answer_question(q['field'], "Aluminum 6061")
        elif q['field'] == "manufacturing":
            engine.answer_question(q['field'], "cnc")
    
    print(f"\nFinal completeness: {engine.schema.completeness_score():.1%}")
    print(f"Requirements: {engine.get_requirements_dict()}")