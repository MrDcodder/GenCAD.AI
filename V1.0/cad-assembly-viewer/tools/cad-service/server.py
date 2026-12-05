"""
Local CAD conversion service backed by FreeCAD 1.1 / OpenCASCADE.

Start with:
    & "C:\\Program Files\\FreeCAD 1.1\\bin\\FreeCADCmd.exe" tools\\cad-service\\server.py

Set CAD_SERVICE_PORT to listen on a port other than 8730.

Protocol
--------
GET  /health
    Capability matrix, FreeCAD version, and per-target support.

POST /convert?target=<fmt>&name=<base>&input=<fmt>
    Body is the raw geometry bytes. Use input=stl for a browser display mesh
    (produces a faceted solid) or input=step/iges for a real CAD source
    (produces true analytic surfaces).

Successful responses carry the converted bytes plus X-Cad-Filename,
X-Cad-Quality, and X-Cad-Detail headers. Errors return JSON with an "error"
field and an appropriate 4xx/5xx status; unsupported targets use 501.
"""
import json
import os
import re
import struct
import sys
import tempfile
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, HTTPServer

import Part
import Mesh
import importDXF
from service_config import load_service_config

FREECAD_VERSION = ".".join(App.Version()[0:3])
MAX_BODY = 256 * 1024 * 1024
STITCH_TOLERANCE = 1e-6
BIND_HOST, ALLOWED_ORIGINS = load_service_config()

BREP_INPUTS = {"stp", "step", "iges", "igs", "brep"}
MESH_INPUTS = {"stl", "obj", "3mf", "ply", "ast"}

TARGETS = {
    "stp": ("brep", ".stp"),
    "step": ("brep", ".step"),
    "iges": ("brep", ".iges"),
    "igs": ("brep", ".igs"),
    "brep": ("brep", ".brep"),
    "stl": ("mesh", ".stl"),
    "obj": ("mesh", ".obj"),
    "3mf": ("mesh", ".3mf"),
    "dxf": ("dxf", ".dxf"),
}

UNSUPPORTED = {
    "dwg": "FreeCAD 1.1 has no DWG writer. It only reads DWG through the optional ODA converter.",
    "x_t": "FreeCAD 1.1 has no Parasolid X_T writer in this build.",
    "sat": "FreeCAD 1.1 has no ACIS SAT writer in this build.",
}

MIME = {
    ".stp": "application/step",
    ".step": "application/step",
    ".iges": "model/iges",
    ".igs": "model/iges",
    ".brep": "application/octet-stream",
    ".stl": "model/stl",
    ".obj": "model/obj",
    ".3mf": "model/3mf",
    ".dxf": "image/vnd.dxf",
}


class ConversionError(Exception):
    def __init__(self, message, status=400):
        Exception.__init__(self, message)
        self.status = status


def safe_name(raw):
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", (raw or "model").strip()).strip("-.")
    return cleaned or "model"


def write_feature(shape, name):
    doc = App.newDocument(name)
    obj = doc.addObject("Part::Feature", "Shape")
    obj.Shape = shape
    doc.recompute()
    return doc, obj


def write_mesh_feature(mesh, name):
    doc = App.newDocument(name)
    obj = doc.addObject("Mesh::Feature", "Mesh")
    obj.Mesh = mesh
    doc.recompute()
    return doc, obj


def load_mesh(path):
    mesh = Mesh.Mesh(path)
    if mesh.CountFacets == 0:
        raise ConversionError("Source mesh contains no facets.", 422)
    return mesh


def load_shape_from_brep(path):
    try:
        shape = Part.read(path)
    except Exception:
        shape = Part.Shape()
        shape.read(path)
    if not shape.Faces:
        raise ConversionError("Source CAD file produced no faces.", 422)
    return shape


def shape_from_mesh(mesh):
    """
    Sew the triangles into shells. Closed shells become solids; an assembly of
    overlapping parts keeps one solid per part. Nothing is merged, so the result
    stays a set of separate bodies rather than one fused blob.
    """
    shell = Part.Shape()
    shell.makeShapeFromMesh(mesh.Topology, STITCH_TOLERANCE, True)
    if not shell.Faces:
        raise ConversionError("Could not build faces from the source mesh.", 422)

    if shell.Solids:
        return Part.Compound(shell.Solids)

    solids = []
    for face_shell in shell.Shells:
        try:
            solid = Part.Solid(face_shell)
        except Exception:
            solid = None
        if solid is not None and solid.isClosed():
            solids.append(solid)
    if solids:
        return Part.Compound(solids)
    return shell


def mesh_from_shape(shape, workdir, tolerance=0.1):
    """
    FreeCAD 1.1's Mesh.Mesh constructor takes a single argument, so a tessellated
    shape is written out as a binary STL and read back in.
    """
    points, facets = shape.tessellate(tolerance)
    if not facets:
        raise ConversionError("Tessellation produced no facets.", 422)

    records = []
    for i0, i1, i2 in facets:
        p1, p2, p3 = points[i0], points[i1], points[i2]
        ux, uy, uz = p2.x - p1.x, p2.y - p1.y, p2.z - p1.z
        vx, vy, vz = p3.x - p1.x, p3.y - p1.y, p3.z - p1.z
        nx = uy * vz - uz * vy
        ny = uz * vx - ux * vz
        nz = ux * vy - uy * vx
        length = (nx * nx + ny * ny + nz * nz) ** 0.5
        if length > 1e-12:
            nx, ny, nz = nx / length, ny / length, nz / length
        else:
            nx = ny = nz = 0.0
        records.append(
            struct.pack(
                "<12fH",
                nx, ny, nz,
                p1.x, p1.y, p1.z,
                p2.x, p2.y, p2.z,
                p3.x, p3.y, p3.z,
                0,
            )
        )

    path = os.path.join(workdir, "tessellated.stl")
    with open(path, "wb") as handle:
        handle.write(b"FreeCAD tessellation".ljust(80, b"\0"))
        handle.write(struct.pack("<I", len(records)))
        for record in records:
            handle.write(record)
    return Mesh.Mesh(path)


def validate_brep(path, source):
    reread = Part.Shape()
    reread.read(path)
    if not reread.isValid():
        raise ConversionError(
            "FreeCAD wrote the file but it does not re-read as a valid solid.",
            500,
        )
    surfaces = {face.Surface.__class__.__name__ for face in reread.Faces}
    analytic = bool(surfaces - {"Plane", "ConicalSurface"}) and bool(source == "brep")
    if source == "brep":
        quality = "analytic"
    elif analytic:
        quality = "analytic"
    else:
        quality = "faceted"
    return quality


def convert(source_path, source_fmt, target, stem, workdir):
    if target in UNSUPPORTED:
        raise ConversionError(UNSUPPORTED[target], 501)

    spec = TARGETS.get(target)
    if spec is None:
        raise ConversionError("Unknown target format '%s'." % target, 400)

    kind, extension = spec
    out_path = os.path.join(stem + extension)
    is_brep_source = source_fmt in BREP_INPUTS

    docs = []
    try:
        if kind == "brep":
            shape = load_shape_from_brep(source_path) if is_brep_source else shape_from_mesh(load_mesh(source_path))
            doc, obj = write_feature(shape, "convert")
            docs.append(doc)
            Part.export([obj], out_path)
            quality = validate_brep(out_path, "brep" if is_brep_source else "mesh")
            stats = Part.Shape()
            stats.read(out_path)
            extra = "solids=%d faces=%d" % (len(stats.Solids), len(stats.Faces))

        elif kind == "mesh":
            if is_brep_source:
                mesh = mesh_from_shape(load_shape_from_brep(source_path), workdir)
            else:
                mesh = load_mesh(source_path)
            doc, obj = write_mesh_feature(mesh, "convert")
            docs.append(doc)
            Mesh.export([obj], out_path)
            quality = "faceted"
            extra = "facets=%d" % mesh.CountFacets

        else:
            shape = load_shape_from_brep(source_path) if is_brep_source else shape_from_mesh(load_mesh(source_path))
            doc, obj = write_feature(shape, "convert")
            docs.append(doc)
            importDXF.export([obj], out_path)
            quality = "linework"
            extra = "shells=%d" % len(shape.Shells)

        if not os.path.exists(out_path) or os.path.getsize(out_path) == 0:
            raise ConversionError("FreeCAD produced an empty file.", 500)

        with open(out_path, "rb") as handle:
            payload = handle.read()
    finally:
        for doc in docs:
            try:
                App.closeDocument(doc.Name)
            except Exception:
                pass

    return payload, extension, quality, extra


CONVERSION_LOCK = threading.Lock()


CONVERSION_LOCK = threading.Lock()


class Handler(BaseHTTPRequestHandler):
    server_version = "cad-occt/" + FREECAD_VERSION
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        sys.stderr.write("[cad] %s\n" % (fmt % args))

    def add_cors(self):
        origin = self.headers.get("Origin")
        if origin not in ALLOWED_ORIGINS:
            return
        self.send_header("Access-Control-Allow-Origin", origin)
        self.send_header("Vary", "Origin")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Max-Age", "600")

    def do_OPTIONS(self):
        self.send_response(204)
        self.add_cors()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def send_json(self, status, payload, headers=None):
        body = json.dumps(payload, indent=2).encode("utf-8")
        self.send_response(status)
        self.add_cors()
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        route = urllib.parse.urlparse(self.path).path.rstrip("/") or "/"
        if route == "/health":
            self.send_json(200, {
                "status": "ok",
                "freecad": FREECAD_VERSION,
                "body": "raw binary",
                "maxUploadBytes": MAX_BODY,
                "targets": {
                    fmt: {
                        "supported": True,
                        "kind": spec[0],
                        "extension": spec[1],
                        "preservesAnalyticSurfaces": fmt in ("stp", "step", "iges", "igs", "brep"),
                    }
                    for fmt, spec in TARGETS.items()
                },
                "unsupported": {fmt: reason for fmt, reason in UNSUPPORTED.items()},
                "inputs": sorted(BREP_INPUTS | MESH_INPUTS),
            })
            return
        self.send_json(404, {"error": "Unknown route. Use GET /health or POST /convert."})

    def do_POST(self):
        route = urllib.parse.urlparse(self.path).path.rstrip("/") or "/"
        if route != "/convert":
            self.send_json(404, {"error": "Unknown route. Use GET /health or POST /convert."})
            return

        try:
            params = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            target = (params.get("target") or [""])[0].strip().lower().lstrip(".")
        except ConversionError as exc:
            self.send_json(exc.status, {"error": str(exc), "target": ""})
            return

        try:
            stem = safe_name((params.get("name") or ["model"])[0])
            source_fmt = (params.get("input") or ["stl"])[0].strip().lower().lstrip(".")
            source_name = (params.get("source") or [""])[0].strip()

            if source_fmt not in BREP_INPUTS | MESH_INPUTS:
                raise ConversionError(
                    "Unsupported input format '%s'. Send input=stl for a mesh or input=step/iges for CAD."
                    % source_fmt,
                    400,
                )

            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                raise ConversionError("Invalid Content-Length header.", 400)
            if length <= 0:
                raise ConversionError("Request body is empty.", 400)
            if length > MAX_BODY:
                raise ConversionError(
                    "Upload is %.1f MB; the limit is %.0f MB." % (length / 1048576.0, MAX_BODY / 1048576.0),
                    413,
                )

            body = self.rfile.read(length)
            if len(body) != length:
                raise ConversionError("Upload ended early.", 400)

            suffix = "." + source_fmt
            if source_name.lower().endswith(suffix):
                suffix = source_name[source_name.rfind("."):]

            workdir = tempfile.mkdtemp(prefix="cadconv_")
            source_path = os.path.join(workdir, "source" + suffix)
            try:
                with open(source_path, "wb") as handle:
                    handle.write(body)

                if not CONVERSION_LOCK.acquire(blocking=False):
                    raise ConversionError(
                        "CAD conversion is busy. Retry shortly.",
                        429,
                    )
                try:
                    payload, extension, quality, extra = convert(
                        source_path, source_fmt, target, os.path.join(workdir, "out"), workdir
                    )
                finally:
                    CONVERSION_LOCK.release()
            finally:
                _cleanup(workdir)

        except ConversionError as exc:
            headers = {"Retry-After": "5"} if exc.status == 429 else None
            self.send_json(exc.status, {"error": str(exc), "target": target}, headers)
            return
        except Exception as exc:
            self.log_message("conversion failed: %s: %s", type(exc).__name__, exc)
            self.send_json(500, {"error": "FreeCAD conversion failed: %s" % exc})
            return

        filename = stem + extension
        self.send_response(200)
        self.add_cors()
        self.send_header("Content-Type", MIME.get(extension, "application/octet-stream"))
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Content-Disposition", 'attachment; filename="%s"' % filename)
        self.send_header("X-Cad-Filename", filename)
        self.send_header("X-Cad-Quality", quality)
        self.send_header("X-Cad-Detail", extra)
        self.send_header("X-Cad-Freecad", FREECAD_VERSION)
        self.end_headers()
        self.wfile.write(payload)
        self.log_message("%s -> %s (%d bytes, %s, %s)", source_fmt, extension, len(payload), quality, extra)


def _cleanup(workdir):
    try:
        for entry in os.listdir(workdir):
            try:
                os.remove(os.path.join(workdir, entry))
            except OSError:
                pass
        os.rmdir(workdir)
    except OSError:
        pass


def main():
    # FreeCADCmd consumes its own CLI options, so the port is read from the
    # environment instead of argv: set CAD_SERVICE_PORT to override the default.
    try:
        port = int(os.environ.get("CAD_SERVICE_PORT", "8730"))
    except ValueError:
        port = 8730
    server = HTTPServer((BIND_HOST, port), Handler)
    sys.stderr.write(
        "[cad] FreeCAD %s conversion service on %s:%d\n" % (FREECAD_VERSION, BIND_HOST, port)
    )
    sys.stderr.write("[cad] supports: %s\n" % ", ".join(sorted(TARGETS)))
    sys.stderr.write("[cad] unsupported: %s\n" % ", ".join(sorted(UNSUPPORTED)))
    sys.stderr.flush()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


main()
