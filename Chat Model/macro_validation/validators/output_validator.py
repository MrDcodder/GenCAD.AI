"""Output Validator

Validates that generated FreeCAD macros include the required output operations
and export steps. Checks for shape validation, document saving, STL export,
and execution result generation.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Any

from ..schemas import (
    ValidationCheck,
    ValidationResult,
    ErrorCode,
    ValidationStatus,
)


def _check_shape_validation(macro_code: str) -> bool:
    """Check if the macro includes shape validation checks.

    Looks for isNull(), isValid(), and Solids checks on the final shape.
    """
    checks: List[str] = []

    # Check for isNull() check
    if re.search(r"isNull\(\)", macro_code):
        checks.append("isNull")

    # Check for isValid() check
    if re.search(r"isValid\(\)", macro_code):
        checks.append("isValid")

    # Check for Solids count check
    if re.search(r"len\(.*\.Solids\)", macro_code):
        checks.append("Solids count")

    return len(checks) >= 3  # Require all three for a passing check


def _check_document_operations(macro_code: str) -> bool:
    """Check if the macro includes required document operations.

    Looks for doc.addObject(), doc.recompute(), and doc.saveAs().
    """
    checks: List[str] = []

    # Check for doc.addObject()
    if re.search(r"doc\.addObject", macro_code):
        checks.append("addObject")

    # Check for doc.recompute()
    if re.search(r"doc\.recompute", macro_code):
        checks.append("recompute")

    # Check for doc.saveAs()
    if re.search(r"doc\.saveAs", macro_code):
        checks.append("saveAs")

    return len(checks) >= 3


def _check_stl_export(macro_code: str) -> bool:
    """Check if the macro includes STL export.

    Looks for Mesh.export( pattern.
    """
    return bool(re.search(r"Mesh\.export", macro_code))


def _check_execution_result(macro_code: str) -> bool:
    """Check if the macro includes execution result generation.

    Looks for result dictionary writing and file writing patterns.
    """
    checks: List[str] = []

    # Check for result = {...} pattern with status
    if re.search(r"result\s*=\s*\{(?:.|status)", macro_code):
        checks.append("result_dict")

    # Check for json.dump or file write
    if re.search(r"json\.dump", macro_code):
        checks.append("json_dump")

    # Check for writing execution_result.json
    if re.search(r'/output/execution_result\.json', macro_code):
        checks.append("execution_result_path")

    return len(checks) >= 2


def validate_output(
    macro_code: str,
) -> List[ValidationCheck]:
    """Validate that a generated FreeCAD macro includes required output operations.

    Checks:
    1. Shape validation (isNull, isValid, Solids check).
    2. Document operations (addObject, recompute, saveAs).
    3. STL export (Mesh.export).
    4. Execution result generation.

    Args:
        macro_code: The Python macro code string to validate.

    Returns:
        List of ValidationCheck objects for any issues found.
    """
    errors: List[ValidationCheck] = []

    # Check shape validation
    has_shape_checks = _check_shape_validation(macro_code)
    if not has_shape_checks:
        errors.append(
            ValidationCheck(
                check_name="output_validation",
                status=ValidationStatus.FAIL,
                error_code=ErrorCode.MISSING_SHAPE_CHECK,
                message="Missing required shape validation checks (isNull, isValid, Solids count).",
            )
        )

    # Check document operations
    has_doc_ops = _check_document_operations(macro_code)
    if not has_doc_ops:
        errors.append(
            ValidationCheck(
                check_name="output_validation",
                status=ValidationStatus.FAIL,
                error_code=ErrorCode.MISSING_EXPORT,
                message="Missing required document operations (addObject, recompute, saveAs).",
            )
        )

    # Check STL export
    has_stl_export = _check_stl_export(macro_code)
    if not has_stl_export:
        errors.append(
            ValidationCheck(
                check_name="output_validation",
                status=ValidationStatus.FAIL,
                error_code=ErrorCode.MISSING_EXPORT,
                message="Missing STL export (Mesh.export) operation.",
            )
        )

    # Check execution result
    has_result = _check_execution_result(macro_code)
    if not has_result:
        errors.append(
            ValidationCheck(
                check_name="output_validation",
                status=ValidationStatus.FAIL,
                error_code=ErrorCode.MISSING_EXPORT,
                message="Missing execution result generation.",
            )
        )

    return errors


def validate_output_result(
    macro_code: str,
) -> ValidationResult:
    """Generate a full ValidationResult from output checking.

    Args:
        macro_code: The Python macro code string to validate.

    Returns:
        A ValidationResult with output check included.
    """
    checks_list = validate_output(macro_code)

    # Determine overall status
    has_failure = any(check.status == ValidationStatus.FAIL for check in checks_list)

    if has_failure:
        validation_status = ValidationStatus.FAIL
    else:
        validation_status = ValidationStatus.PASS

    # Collect error messages
    errors: List[str] = []
    warnings: List[str] = []

    for check in checks_list:
        if check.status == ValidationStatus.FAIL:
            errors.append(check.message)

    # If all checks passed, add a success warning
    if not has_failure:
        warnings.append("All required output operations present.")

    # Build the main check
    main_check = ValidationCheck(
        check_name="output_validation",
        status=validation_status,
        error_code=ErrorCode.VALID if validation_status == ValidationStatus.PASS else ErrorCode.MISSING_SHAPE_CHECK,
        message=(
            "All required output operations present."
            if validation_status == ValidationStatus.PASS
            else "Required output operations are missing."
        ),
    )

    return ValidationResult(
        validation_status=validation_status,
        execution_allowed=validation_status == ValidationStatus.PASS,
        component_id="",
        macro_path="",
        checks=[main_check] + [
            check for check in checks_list if check.check_name != "output_validation"
        ],
        errors=errors,
        warnings=warnings,
        summary="Output validation " + ("passed" if validation_status == ValidationStatus.PASS else "failed"),
    )
