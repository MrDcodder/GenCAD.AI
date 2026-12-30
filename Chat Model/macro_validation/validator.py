"""Main Macro Validation Coordinator

Coordinates all validation layers for generated FreeCAD macros.
Integrates syntax, import, API, variable, security, plan consistency,
and output validation into a single validation pipeline.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Any

from macro_validation.schemas import (
    ValidationResult,
    ValidationCheck,
    ErrorCode,
    ValidationStatus,
    ImportAllowlist,
    ApiAllowlist,
)


def validate_macro(
    macro_code: str,
    plan: Optional[Dict[str, Any]] = None,
    import_allowlist: ImportAllowlist = ImportAllowlist(),
    api_allowlist: ApiAllowlist = ApiAllowlist(),
) -> ValidationResult:
    """Run the complete validation pipeline on a generated FreeCAD macro.

    Executes all validation layers in sequence and produces a comprehensive
    validation result. Stops execution if mandatory checks fail.

    Validation layers (in order):
    1. Syntax validation (Python AST parsing)
    2. Import validation (approved allowlist)
    3. API validation (approved FreeCAD API calls)
    4. Variable validation (defined references)
    5. Security validation (no unauthorized code)
    6. Plan consistency (matches CAD Operation Plan)
    7. Output validation (required exports and checks)

    Args:
        macro_code: The Python macro code string to validate.
        plan: Optional CAD Operation Plan JSON for consistency checking.
        import_allowlist: Configuration for import allowlist.
        api_allowlist: Configuration for API allowlist.

    Returns:
        A ValidationResult with all check results and overall status.
    """
    from macro_validation.validators.syntax_validator import validate_syntax_result
    from macro_validation.validators.import_validator import validate_imports_result
    from macro_validation.validators.api_validator import validate_apis_result
    from macro_validation.validators.variable_validator import validate_variables_result
    from macro_validation.validators.security_validator import validate_security_result
    from macro_validation.validators.plan_consistency import validate_plan_consistency_result
    from macro_validation.validators.output_validator import validate_output_result

    # Run all validation layers
    results: List[ValidationResult] = []

    # Layer 1: Syntax validation
    syntax_result = validate_syntax_result(macro_code)
    results.append(syntax_result)
    if not syntax_result.execution_allowed:
        # Stop pipeline if syntax is invalid
        return _finalize_result(
            results,
            validation_status="fail",
            component_id=plan.get("component_id", "") if plan else "",
            errors=[syntax_result.errors[0] if syntax_result.errors else "Syntax error"],
        )

    # Layer 2: Import validation
    import_result = validate_imports_result(macro_code, import_allowlist)
    results.append(import_result)
    if not import_result.execution_allowed:
        return _finalize_result(
            results,
            validation_status="fail",
            component_id=plan.get("component_id", "") if plan else "",
            errors=[import_result.errors[0] if import_result.errors else "Import error"],
        )

    # Layer 3: API validation
    api_result = validate_apis_result(macro_code, api_allowlist)
    results.append(api_result)
    if not api_result.execution_allowed:
        return _finalize_result(
            results,
            validation_status="fail",
            component_id=plan.get("component_id", "") if plan else "",
            errors=[api_result.errors[0] if api_result.errors else "API error"],
        )

    # Layer 4: Variable validation
    variable_result = validate_variables_result(macro_code)
    results.append(variable_result)
    if not variable_result.execution_allowed:
        return _finalize_result(
            results,
            validation_status="fail",
            component_id=plan.get("component_id", "") if plan else "",
            errors=[variable_result.errors[0] if variable_result.errors else "Variable error"],
        )

    # Layer 5: Security validation
    security_result = validate_security_result(macro_code)
    results.append(security_result)
    if not security_result.execution_allowed:
        return _finalize_result(
            results,
            validation_status="fail",
            component_id=plan.get("component_id", "") if plan else "",
            errors=[security_result.errors[0] if security_result.errors else "Security error"],
        )

    # Layer 6: Plan consistency (only if plan provided)
    if plan is not None:
        plan_result = validate_plan_consistency_result(macro_code, plan)
        results.append(plan_result)
        if not plan_result.execution_allowed:
            return _finalize_result(
                results,
                validation_status="fail",
                component_id=plan.get("component_id", ""),
                errors=[plan_result.errors[0] if plan_result.errors else "Plan consistency error"],
            )
    else:
        # Plan not provided - add a note but don't fail
        plan_result = ValidationResult(
            validation_status=ValidationStatus.PASS,
            execution_allowed=True,
            component_id="",
            macro_path="",
            checks=[
                ValidationCheck(
                    check_name="plan_consistency",
                    status=ValidationStatus.PASS,
                    error_code=ErrorCode.VALID,
                    message="Plan consistency check skipped (no plan provided).",
                )
            ],
            errors=[],
            warnings=[],
            summary="Plan consistency check skipped.",
        )
        results.append(plan_result)

    # Layer 7: Output validation
    output_result = validate_output_result(macro_code)
    results.append(output_result)
    if not output_result.execution_allowed:
        return _finalize_result(
            results,
            validation_status="fail",
            component_id=plan.get("component_id", "") if plan else "",
            errors=[output_result.errors[0] if output_result.errors else "Output error"],
        )

    # All checks passed
    return _finalize_result(results, "pass", plan.get("component_id", "") if plan else "")


def _finalize_result(
    results: List[ValidationResult],
    validation_status: str,
    component_id: str,
    errors: List[str],
) -> ValidationResult:
    """Finalize the validation result by combining all layer results.

    Args:
        results: List of ValidationResult from each layer.
        validation_status: Overall validation status string ("pass" or "fail").
        component_id: Component identifier.
        errors: List of error messages from failed checks.

    Returns:
        A consolidated ValidationResult.
    """
    # Collect all checks from all results
    all_checks: List[ValidationCheck] = []
    all_errors: List[str] = []
    all_warnings: List[str] = []

    for result in results:
        all_checks.extend(result.checks)
        all_errors.extend(result.errors)
        all_warnings.extend(result.warnings)

    # Determine the summary
    passed_checks = sum(1 for c in all_checks if c.status.name == "PASS")
    total_checks = len(all_checks)

    if validation_status == "pass" and passed_checks == total_checks:
        summary = f"All {total_checks} validation checks passed."
    elif validation_status == "fail":
        summary = f"Validation failed. {passed_checks}/{total_checks} checks passed."
    else:
        summary = f"Validation completed with issues. {passed_checks}/{total_checks} checks passed."

    # Build the final result status
    final_status = ValidationStatus.PASS if validation_status == "pass" else ValidationStatus.FAIL

    # Build the final result
    final_result = ValidationResult(
        validation_status=final_status,
        execution_allowed=validation_status == "pass",
        component_id=component_id,
        macro_path="",
        checks=all_checks,
        errors=all_errors if all_errors else None,
        warnings=all_warnings if all_warnings else None,
        summary=summary,
    )

    return final_result
