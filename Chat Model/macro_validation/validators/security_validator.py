"""Security Validator

Inspects generated macros for unauthorized or dangerous operations.
Detects subprocess creation, network access, dynamic code execution,
and other security violations.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Any, Set

from ..schemas import (
    ValidationCheck,
    ValidationResult,
    ErrorCode,
    ValidationStatus,
)

# Patterns that indicate potentially dangerous operations
_UNSAFE_PATTERNS = [
    # eval and exec
    (r"\beval\s*\(", "UNSAFE_FUNCTION", "eval() usage"),
    (r"\bexec\s*\(", "UNSAFE_FUNCTION", "exec() usage"),
    # __import__
    (r"\b__import__\s*\(", "UNSAFE_FUNCTION", "__import__ usage"),
    # subprocess
    (r"\bsubprocess\.", "UNAUTHORIZED_FILE_ACCESS", "submodule access"),
    (r"\bsubprocess\s*\(", "UNAUTHORIZED_FILE_ACCESS", "subprocess call"),
    # os.system
    (r"\bos\.system\s*\(", "UNAUTHORIZED_FILE_ACCESS", "os.system usage"),
    # os.popen
    (r"\bos\.popen\s*\(", "UNAUTHORIZED_FILE_ACCESS", "os.popen usage"),
    # socket
    (r"\bsocket\.", "UNAUTHORIZED_FILE_ACCESS", "socket module access"),
    # urllib
    (r"\burllib\.", "UNAUTHORIZED_FILE_ACCESS", "urllib module access"),
    # importlib
    (r"\bimportlib\.", "UNAUTHORIZED_FILE_ACCESS", "importlib module access"),
    # open with write mode that could be destructive
    (r"\bopen\s*\(\s*['\"]", "UNAUTHORIZED_FILE_ACCESS", "file open operation"),
]


_UNSAFE_FUNCTION_NAMES = [
    "eval",
    "exec",
    "__import__",
    "pickle.load",
    "pickle.loads",
    "compile",
]


def _check_unsafe_functions(macro_code: str) -> List[ValidationCheck]:
    """Check for unsafe function calls in the macro.

    Uses regex pattern matching to detect dangerous operations.
    """
    import re

    errors: List[ValidationCheck] = []

    for pattern, error_code, description in _UNSAFE_PATTERNS:
        for match in re.finditer(pattern, macro_code, re.IGNORECASE):
            line_info = ""
            # Try to find the line number
            pos = match.start()
            line_num = macro_code[:pos].count("\n") + 1
            line_info = f" (line {line_num})"

            errors.append(
                ValidationCheck(
                    check_name="security_validation",
                    status=ValidationStatus.FAIL,
                    error_code=error_code,
                    message=f"{description}{line_info}",
                    line=line_num,
                )
            )

    # Also check for unsafe function names as standalone calls
    for func_name in _UNSAFE_FUNCTION_NAMES:
        # Match func_name(...) but not as part of a larger word
        pattern = r"(?<!\w)" + re.escape(func_name) + r"\s*\("
        for match in re.finditer(pattern, macro_code, re.IGNORECASE):
            pos = match.start()
            line_num = macro_code[:pos].count("\n") + 1
            errors.append(
                ValidationCheck(
                    check_name="security_validation",
                    status=ValidationStatus.FAIL,
                    error_code=ErrorCode.UNSAFE_FUNCTION,
                    message=f"Unsafe function '{func_name}' detected{line_info}",
                    line=line_num,
                )
            )

    return errors


def _check_security_warnings(macro_code: str) -> List[str]:
    """Check for potential security warnings (less severe)."""
    warnings: List[str] = []

    # Check for open() calls that aren't in a with statement
    if re.search(r"\bopen\s*\(", macro_code):
        # Check if it's inside a with statement
        # Simple heuristic: if there's a 'with' before the open, it's probably safe
        last_with = macro_code.rfind("with")
        open_pos = macro_code.find("open(")
        if open_pos > last_with and last_with > 0:
            warnings.append("open() call outside of 'with' statement - ensure proper file closing")
        else:
            warnings.append("open() call detected - ensure file is closed properly after use")

    return warnings


def validate_security(
    macro_code: str,
) -> List[ValidationCheck]:
    """Validate security of a generated FreeCAD macro.

    Checks for:
    1. Unsafe function calls (eval, exec, __import__, subprocess, etc.)
    2. Potentially dangerous patterns
    3. File operation warnings

    Args:
        macro_code: The Python macro code string to validate.

    Returns:
        List of ValidationCheck objects for any security issues found.
    """
    errors: List[ValidationCheck] = []

    # Check for unsafe functions
    unsafe_errors = _check_unsafe_functions(macro_code)
    errors.extend(unsafe_errors)

    # Check for security warnings
    warnings = _check_security_warnings(macro_code)

    return errors


def validate_security_result(
    macro_code: str,
) -> ValidationResult:
    """Generate a full ValidationResult from security checking.

    Args:
        macro_code: The Python macro code string to validate.

    Returns:
        A ValidationResult with security check included.
    """
    checks_list = validate_security(macro_code)

    # Check if any security checks failed
    has_failure = any(
        check.status == ValidationStatus.FAIL for check in checks_list
    )

    if has_failure:
        validation_status = ValidationStatus.FAIL
        # Collect error messages
        unsafe_checks = [
            c for c in checks_list if c.check_name == "security_validation" and c.status == ValidationStatus.FAIL
        ]
        errors = [check.message for check in unsafe_checks]
        main_message = "Security validation failed - unauthorized code detected."
    else:
        validation_status = ValidationStatus.PASS
        errors = []
        main_message = "Security validation passed - no unauthorized code detected."

    # Create the main check
    main_check = ValidationCheck(
        check_name="security_validation",
        status=validation_status,
        error_code=ErrorCode.VALID if validation_status == ValidationStatus.PASS else ErrorCode.UNSAFE_FUNCTION,
        message=main_message,
    )

    # Collect warnings
    warnings_list = _check_security_warnings(macro_code)

    return ValidationResult(
        validation_status=validation_status,
        execution_allowed=validation_status == ValidationStatus.PASS,
        component_id="",
        macro_path="",
        checks=[main_check] + [
            check for check in checks_list if check.check_name != "security_validation"
        ],
        errors=errors,
        warnings=warnings_list,
        summary="Security validation " + ("passed" if validation_status == ValidationStatus.PASS else "failed"),
    )
