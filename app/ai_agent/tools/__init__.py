"""
AI Agent tools - organized by domain.
Tools are defined inline in agent_service.py for LangChain compatibility,
but this module provides standalone versions for testing and reuse.
"""
from .nutrition_tools import NUTRITION_TOOL_DESCRIPTIONS
from .workout_tools import WORKOUT_TOOL_DESCRIPTIONS
from .medicine_tools import MEDICINE_TOOL_DESCRIPTIONS

ALL_TOOL_DESCRIPTIONS = {
    **NUTRITION_TOOL_DESCRIPTIONS,
    **WORKOUT_TOOL_DESCRIPTIONS,
    **MEDICINE_TOOL_DESCRIPTIONS
}

__all__ = ["ALL_TOOL_DESCRIPTIONS", "NUTRITION_TOOL_DESCRIPTIONS",
           "WORKOUT_TOOL_DESCRIPTIONS", "MEDICINE_TOOL_DESCRIPTIONS"]
