"""Syntax Validator

Validates Python syntax of generated FreeCAD macros using the ast module.
Does not execute the macro.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Any

from ..schemas import ValidationCheck, ValidationResult, ErrorCode, ValidationStatus


def validate_syntax(macro_code: str) -> ValidationCheck:
    """Validate Python syntax of a generated macro.

    Uses Python's built-in ast module to parse the code.
    Does not execute the macro.

    Args:
        macro_code: The Python macro code string to validate.

    Returns:
        A ValidationCheck representing the syntax validation result.
    """
    import ast

    try:
        ast.parse(macro_code)
        return ValidationCheck(
            check_name="syntax_validation",
            status=ValidationStatus.PASS,
            error_code=ErrorCode.VALID,
            message="Python syntax is valid.",
        )
    except SyntaxError as e:
        return ValidationCheck(
            check_name="syntax_validation",
            status=ValidationStatus.FAIL,
            error_code=ErrorCode.SYNTAX_ERROR,
            message=f"Python syntax error: {e.msg}",
            line=e.lineno,
            column=e.offset,
        )


def validate_syntax_result(macro_code: str) -> ValidationResult:
    """Generate a full ValidationResult from syntax checking.

    Args:
        macro_code: The Python macro code string to validate.

    Returns:
        A ValidationResult with syntax check included.
    """
    check = validate_syntax(macro_code)

    errors: List[str] = []
    warnings: List[str] = []

    if check.status == ValidationStatus.FAIL:
        errors.append(check.message)
        validation_status = ValidationStatus.FAIL
    else:
        validation_status = ValidationStatus.PASS

    return ValidationResult(
        validation_status=validation_status,
        execution_allowed=check.status == ValidationStatus.PASS,
        component_id="",
        macro_path="",
        checks=[check],
        errors=errors,
        warnings=warnings,
        summary="Syntax validation " + ("passed" if check.status == ValidationStatus.PASS else "failed"),
    )
