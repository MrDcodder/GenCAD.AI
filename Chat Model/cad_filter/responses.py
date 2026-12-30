"""
User-facing response messages for rejected / clarified / unsupported decisions.

Concise and professional. Keeps the application behaving as a specialised
mechanical CAD assistant rather than a general-purpose chatbot.
"""

from __future__ import annotations

from .schemas import DecisionLabel, ClassificationLabel


def response_for_decision(
    decision: DecisionLabel,
    classification: ClassificationLabel,
) -> str:
    """Return the user-facing message for a non-ACCEPT decision."""
    if decision == DecisionLabel("REJECT"):
        return _reject_message(classification)
    if decision == DecisionLabel("CLARIFY"):
        return _clarify_message(classification)
    if decision == DecisionLabel("UNSUPPORTED"):
        return _unsupported_message(classification)
    return "I cannot process this request. Please provide a CAD-related query."


def _reject_message(classification: ClassificationLabel) -> str:
    if classification == ClassificationLabel("NON_CAD"):
        return (
            "I can assist with mechanical CAD design, geometric parameter "
            "extraction, FreeCAD modelling, and related engineering questions. "
            "Please provide a CAD-related request."
        )
    return (
        "This request is outside the supported scope of this application. "
        "Please provide a mechanical CAD-related request."
    )


def _clarify_message(classification: ClassificationLabel) -> str:
    if classification == ClassificationLabel("AMBIGUOUS"):
        return (
            "Could you clarify which mechanical component or CAD operation "
            "you want to perform? For example: 'Create a 100x80x6 mm plate "
            "with four mounting holes.'"
        )
    return (
        "I'm not sure I understand your request. Please describe the CAD "
        "component or operation you need."
    )


def _unsupported_message(classification: ClassificationLabel) -> str:
    if classification == ClassificationLabel("UNSUPPORTED_CAD"):
        return (
            "I currently support parametric mechanical component generation "
            "and related CAD operations (create, modify, dimension extraction, "
            "FreeCAD modelling, STL export). This request falls outside the "
            "application's supported capabilities."
        )
    return (
        "This capability is not supported by the current application. "
        "Please provide a request within the supported mechanical CAD scope."
    )


# Convenience templates for integration into llm_server / chat
DOMAIN_RESTRICTION_MESSAGE = (
    "I can assist with mechanical CAD design, geometric parameter extraction, "
    "FreeCAD modelling, and related engineering questions. Please provide a "
    "CAD-related request."
)

UNSUPPORTED_CAD_MESSAGE = (
    "I currently support parametric mechanical component generation and related "
    "CAD operations. This request falls outside the application's supported "
    "capabilities."
)

AMBIGUOUS_MESSAGE = (
    "Could you clarify which mechanical component or CAD operation you want "
    "to perform?"
)
