"""Import Validator

Validates that imports in generated FreeCAD macros belong to an approved allowlist.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Any, Set

from ..schemas import (
    ValidationCheck,
    ValidationResult,
    ErrorCode,
    ValidationStatus,
    ImportAllowlist,
)


def _extract_imports(macro_code: str) -> List[Dict[str, str]]:
    """Extract import statements from macro code.

    Uses simple pattern matching to find import statements.
    This is a best-effort extraction - complex imports may not be captured.

    Args:
        macro_code: The Python macro code string.

    Returns:
        List of dictionaries with 'type' ('import' or 'from') and 'name'.
    """
    import re

    imports: List[Dict[str, str]] = []

    # Match "import X" and "import X, Y, Z"
    for match in re.finditer(r"^import\s+([\w.]+)", macro_code, re.MULTILINE):
        imports.append({"type": "import", "name": match.group(1)})

    # Match "from X import Y"
    for match in re.finditer(r"^from\s+([\w.]+)\s+import", macro_code, re.MULTILINE):
        imports.append({"type": "from", "name": match.group(1)})

    return imports


def _is_short_name_allowed(name: str, allowlist: ImportAllowlist) -> bool:
    """Check if a short module name is in the allowlist."""
    return name in allowlist.short_allowed


def _is_full_name_allowed(name: str, allowlist: ImportAllowlist) -> bool:
    """Check if a fully-qualified module name is in the allowlist."""
    return name in allowlist.allowed


def _is_prohibited(name: str, allowlist: ImportAllowlist) -> bool:
    """Check if a module name is in the prohibited list."""
    # Check both short and full forms
    short_ok = _is_short_name_allowed(name, allowlist)
    full_ok = _is_full_name_allowed(name, allowlist)
    prohibited_short = any(
        p in name.split(".") for p in allowlist.prohibited
    )
    prohibited_full = name in allowlist.prohibited
    return prohibited_short or prohibited_full or not (short_ok or full_ok)


def validate_imports(
    macro_code: str,
    allowlist: ImportAllowlist = ImportAllowlist(),
) -> ValidationCheck:
    """Validate that all imports in a macro are from the approved allowlist.

    Args:
        macro_code: The Python macro code string to validate.
        allowlist: The import allowlist configuration.

    Returns:
        A ValidationCheck representing the import validation result.
    """
    imports = _extract_imports(macro_code)

    if not imports:
        # No imports found - check if that's acceptable
        # For FreeCAD macros, basic imports are expected but we'll allow
        # macros with no explicit imports if they use the standard template
        return ValidationCheck(
            check_name="import_validation",
            status=ValidationStatus.PASS,
            error_code=ErrorCode.VALID,
            message="No imports found (or only standard template imports).",
        )

    prohibited_found: List[str] = []
    allowed_found: List[str] = []
    unknown_found: List[str] = []

    for imp in imports:
        name = imp["name"]
        if _is_prohibited(name, allowlist):
            prohibited_found.append(name)
        elif _is_full_name_allowed(name, allowlist) or _is_short_name_allowed(
            name, allowlist
        ):
            allowed_found.append(name)
        else:
            unknown_found.append(name)

    # Build result
    if prohibited_found:
        msg = f"Prohibited imports found: {', '.join(prohibited_found)}"
        return ValidationCheck(
            check_name="import_validation",
            status=ValidationStatus.FAIL,
            error_code=ErrorCode.INVALID_IMPORT,
            message=msg,
        )
    elif unknown_found:
        msg = f"Unknown imports not in allowlist: {', '.join(unknown_found)}"
        return ValidationCheck(
            check_name="import_validation",
            status=ValidationStatus.FAIL,
            error_code=ErrorCode.INVALID_IMPORT,
            message=msg,
        )
    else:
        msg = f"All {len(allowed_found)} imports are approved."
        return ValidationCheck(
            check_name="import_validation",
            status=ValidationStatus.PASS,
            error_code=ErrorCode.VALID,
            message=msg,
        )


def validate_imports_result(
    macro_code: str,
    allowlist: ImportAllowlist = ImportAllowlist(),
) -> ValidationResult:
    """Generate a full ValidationResult from import checking.

    Args:
        macro_code: The Python macro code string to validate.
        allowlist: The import allowlist configuration.

    Returns:
        A ValidationResult with import check included.
    """
    check = validate_imports(macro_code, allowlist)

    errors: List[str] = []
    warnings: List[str] = []

    if check.status == ValidationStatus.FAIL:
        errors.append(check.message)
        validation_status = ValidationStatus.FAIL
    else:
        validation_status = ValidationStatus.PASS

    # Collect all import names for warnings
    imports = _extract_imports(macro_code)
    if imports:
        allowed_names = [
            imp["name"] for imp in imports
            if not _is_prohibited(imp["name"], allowlist)
            and (_is_full_name_allowed(imp["name"], allowlist)
                 or _is_short_name_allowed(imp["name"], allowlist))
        ]
        if allowed_names:
            warnings.append(f"Approved imports found: {', '.join(allowed_names)}")

    return ValidationResult(
        validation_status=validation_status,
        execution_allowed=check.status == ValidationStatus.PASS,
        component_id="",
        macro_path="",
        checks=[check],
        errors=errors,
        warnings=warnings,
        summary="Import validation " + ("passed" if check.status == ValidationStatus.PASS else "failed"),
    )
