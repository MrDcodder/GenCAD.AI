"""
FreeCAD Controller Package
Provides a Python abstraction over FreeCAD for AI-driven CAD operations.
FreeCAD import is optional - controllers will use mock implementations
if FreeCAD is not available."""

import sys

try:
    from .document import DocumentController
    from .sketch import SketchController
    from .features import FeatureController
    from .geometry import GeometryController
    from .export import ExportController
except ImportError:
    # FreeCAD not available - controllers will need to handle gracefully
    DocumentController = None
    SketchController = None
    FeatureController = None
    GeometryController = None
    ExportController = None

__all__ = [
    'DocumentController',
    'SketchController', 
    'FeatureController',
    'GeometryController',
    'ExportController'
]