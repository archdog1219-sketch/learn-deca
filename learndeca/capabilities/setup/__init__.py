"""Setup loop capability — Learn DECA inspecting and changing its own configuration."""

from learndeca.capabilities.setup.capability import SetupCapability
from learndeca.capabilities.setup.tools import SETUP_TOOL_NAMES, SETUP_TOOL_TYPES

__all__ = ["SETUP_TOOL_NAMES", "SETUP_TOOL_TYPES", "SetupCapability"]
