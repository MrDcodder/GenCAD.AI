"""API Validator

Validates that FreeCAD API calls in generated macros are from the approved allowlist.
Checks against the project's operation registry for supported operation types.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Any, Set

from ..schemas import (
    ValidationCheck,
    ValidationResult,
    ErrorCode,
    ValidationStatus,
    ApiAllowlist,
)


def _extract_api_calls(macro_code: str) -> List[Dict[str, Any]]:
    """Extract FreeCAD API call patterns from macro code.

    Uses simple pattern matching to find function calls that match
    known FreeCAD API patterns. This is a best-effort extraction.

    Args:
        macro_code: The Python macro code string.

    Returns:
        List of dictionaries with 'api' (the full call) and 'operation_type'
        if identifiable.
    """
    import re

    calls: List[Dict[str, Any]] = []

    # Match function calls like: Part.makeBox(10, 10, 10)
    # or: outer_cylinder.cut(inner_cylinder)
    # or: doc.addObject(...)
    for match in re.finditer(r"(\w+(?:\.\w+)*)\([^)]*\)", macro_code):
        full_call = match.group(1)
        # Determine if this looks like a FreeCAD API call
        # Part.* functions
        if re.match(r"Part\.(makeBox|makeCylinder|makeSphere|makeCone|makeFillet|makeChamfer)", full_call):
            calls.append({"api": full_call, "type": "Part_API"})
        # App.* functions
        elif re.match(r"App\.(newDocument|)", full_call):
            calls.append({"api": full_call, "type": "App_API"})
        # Shape.* operations
        elif re.match(r"Shape\.(cut|fuse|common)", full_call):
            calls.append({"api": full_call, "type": "Shape_API"})
        # doc. operations
        elif re.match(r"doc\.(addObject|recompute|saveAs)", full_call):
            calls.append({"api": full_call, "type": "Doc_API"})
        # Mesh.export
        elif match.group(1) == "Mesh.export":
            calls.append({"api": full_call, "type": "Mesh_API"})
        else:
            # Generic function call - track but don't classify
            calls.append({"api": full_call, "type": "generic"})

    return calls


def _is_approved_api(api_call: str, allowlist: ApiAllowlist) -> bool:
    """Check if an API call is in the approved allowlist."""


def _extract_operation_type_from_call(api_call: str, operation_type: str) -> Optional[str]:
    """Try to identify the operation type from an API call.

    Args:
        api_call: The API call string.
        operation_type: The operation type from the plan, if known.

    Returns:
        The identified operation type or None.
    """
    # Map common API patterns to operation types
    api_upper = api_call.upper()

    if "MAKEBOX" in api_upper or "makeBox" in api_upper:
        return "CREATE_BOX"
    elif "MAKECYLINDER" in api_upper or "makeCylinder" in api_upper:
        return "CREATE_CYLINDER"
    elif "MAKESPHERE" in api_upper or "makeSphere" in api_upper:
        return "CREATE_SPHERE"
    elif "MAKECONE" in api_upper or "makeCone" in api_upper:
        return "CREATE_CONE"
    elif "CUT" in api_upper and ".cut(" in api_call:
        return "BOOLEAN_CUT"
    elif "FUSE" in api_upper or ".fuse(" in api_call:
        return "BOOLEAN_FUSE"
    elif "FILLET" in api_upper or "makeFillet" in api_call:
        return "FILLET"
    elif "CHAMFER" in api_upper or "makeChamfer" in api_call:
        return "CHAMFER"

    return None


def validate_apis(
    macro_code: str,
    allowlist: ApiAllowlist = ApiAllowlist(),
) -> ValidationCheck:
    """Validate that FreeCAD API calls in a macro are from the approved allowlist.

    Also cross-checks against the approved operation types list.

    Args:
        macro_code: The Python macro code string to validate.
        allowlist: The API allowlist configuration.

    Returns:
        A ValidationCheck representing the API validation result.
    """
    api_calls = _extract_api_calls(macro_code)

    if not api_calls:
        # No API calls found - this could be valid if the macro only has
        # control flow or comments, but for our use case we expect API calls
        return ValidationCheck(
            check_name="api_validation",
            status=ValidationStatus.FAIL,
            error_code=ErrorCode.UNSUPPORTED_API,
            message="No FreeCAD API calls found in macro.",
        )

    approved_found: List[str] = []
    unapproved_found: List[str] = []
    operation_types_found: List[str] = []

    for call_info in api_calls:
        api = call_info["api"]
        call_type = call_info["type"]

        # Check against approved APIs
        is_approved = api in allowlist.approved_apis

        # Try to identify operation type
        op_type = _extract_operation_type_from_call(api, None)
        if op_type:
            operation_types_found.append(op_type)

        if is_approved:
            approved_found.append(api)
        else:
            unapproved_found.append(api)

    # Build result
    if unapproved_found:
        unapproved_str = "; ".join(unapproved_found[:5])  # Limit display
        if len(unapproved_found) > 5:
            unapproved_str += f" and {len(unapproved_found) - 5} more"
        msg = f"Unapproved API calls found: {unapproved_str}"
        return ValidationCheck(
            check_name="api_validation",
            status=ValidationStatus.FAIL,
            error_code=ErrorCode.UNSUPPORTED_API,
            message=msg,
        )
    else:
        # Check if all approved operation types are represented
        missing_from_plan = set(allowlist.approved_operation_types) - set(
            operation_types_found
        )
        # We don't fail for missing types at this layer - that's plan consistency
        msg = f"All {len(approved_found)} API calls are approved. "
        if operation_types_found:
            msg += f"Operation types found: {', '.join(set(operation_types_found))}."
        return ValidationCheck(
            check_name="api_validation",
            status=ValidationStatus.PASS,
            error_code=ErrorCode.VALID,
            message=msg,
        )


def validate_apis_result(
    macro_code: str,
    allowlist: ApiAllowlist = ApiAllowlist(),
) -> ValidationResult:
    """Generate a full ValidationResult from API checking.

    Args:
        macro_code: The Python macro code string to validate.
        allowlist: The API allowlist configuration.

    Returns:
        A ValidationResult with API check included.
    """
    check = validate_apis(macro_code, allowlist)

    errors: List[str] = []
    warnings: List[str] = []

    if check.status == ValidationStatus.FAIL:
        errors.append(check.message)
        validation_status = ValidationStatus.FAIL
    else:
        validation_status = ValidationStatus.PASS

    # Collect warnings about approved APIs used
    api_calls = _extract_api_calls(macro_code)
    approved_names = []
    if api_calls:
        for call_info in api_calls:
            if call_info["api"] in allowlist.approved_apis:
                approved_names.append(call_info["api"])

    if approved_names:
        warnings.append(f"Approved APIs used: {', '.join(set(approved_names))}")

    return ValidationResult(
        validation_status=validation_status,
        execution_allowed=check.status == ValidationStatus.PASS,
        component_id="",
        macro_path="",
        checks=[check],
        errors=errors,
        warnings=warnings,
        summary="API validation " + ("passed" if check.status == ValidationStatus.PASS else "failed"),
    )
