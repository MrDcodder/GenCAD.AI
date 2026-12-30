"""
LLM System Prompts for Clarification Response Interpretation

Contains system prompts and guidance for Qwen2.5-Coder-7B-Instruct when
interpreting natural-language user responses to clarification questions.
"""

# The main system prompt is defined in response_interpreter.py
# This file provides additional prompts for specific scenarios

# Prompt for handling conflicting values
CONFLICT_PROMPT_SUFFIX = """

SPECIAL CASE: Conflicting Values
If the user's response conflicts with a previously specified numerical value,
 you must:
1. Detect the conflict
2. Do NOT overwrite the previous value automatically
3. Mark interpretation_status as "CONFLICTING"
4. Set conflict_detected to true
5. Provide a follow_up_question asking for confirmation:
   "You previously specified [parameter] as [value]. Should I update it to [new_value]?"
6. Maintain the previous value until the user confirms the modification

Example:
Previous: "Outer diameter is 50 mm."
User: "Make it 60 mm."
Response: conflict_detected=true, follow_up_question="You previously specified outer_diameter as 50 mm. Should I update it to 60 mm?"
"""

# Prompt for handling ambiguous responses
AMBIGUITY_PROMPT_SUFFIX = """

SPECIAL CASE: Ambiguous Responses
If the user's response does not provide specific numerical values:
1. Do NOT invent or infer numerical values
2. Mark interpretation_status as "AMBIGUOUS"
3. List ambiguous_indicators from the known phrases:
   - "standard size", "normal size", "big", "small"
   - "make it bigger/smaller", "keep it small/large"
   - "normal thickness", "standard thickness"
4. Set follow_up_required to true
5. Provide a follow_up_question asking for specific numerical values
6. Example follow-up: "Please provide a numerical value in mm."
"""

# Prompt for handling multiple parameters in one response
MULTIPLE_PROMPT_SUFFIX = """

SPECIAL CASE: Multiple Parameters
If the user provides multiple parameters in one response:
1. Extract all identifiable parameters and values
2. Return each as a separate resolved_parameters entry
3. If some parameters cannot be identified, list them in unresolved_parameters
4. Maintain separate confidence scores for each
5. Do not combine unrelated parameters into a single entry
6. If units differ, normalize all to mm
"""


# Priority guide for question generation
QUESTION_PRIORITY_GUIDE = """

QUESTION PRIORITY ORDER (ask in this order):

Priority 1: Component-defining dimensions
  - length, width, height (for boxes)
  - diameter, height (for cylinders)
  - outer_diameter, inner_diameter, height (for hollow cylinders)
  - diameter (for spheres, discs, shafts)

Priority 2: Feature-defining dimensions
  - hole_diameter, slot_width, slot_length
  - fillet_radius, chamfer_size
  - inner_diameter, base_diameter, top_diameter

Priority 3: Feature positioning
  - hole_position, slot_position
  - pattern_position_or_reference, pattern_spacing_or_radius

Priority 3: Optional design details
  - hole_count, pattern_arrangement
  - Additional fillet/chamfer specifications

Always ask component-defining dimensions before feature-defining dimensions.
Always ask feature-defining dimensions before feature positioning.
"""
