"""Tool adapters for wrapping tools with resilience patterns.

NOTE: `MCPToolAdapter` is deliberately NOT imported here. It depends on the
optional `mcp` package, and this package's `__init__.py` runs on every import
of `mentor.application.tools.*` (including the local-only tool registry that
most of the app uses). Eagerly importing it here would make the entire tool
layer fail to import whenever `mcp` isn't installed. Import it directly when
needed:

    from mentor.application.tools.adapters.mcp_adapter import MCPToolAdapter
"""

from mentor.application.tools.adapters.base import ToolAdapter
from mentor.application.tools.adapters.local import LocalToolAdapter, LocalToolRegistry

__all__ = [
    "ToolAdapter",
    "LocalToolAdapter",
    "LocalToolRegistry",
]
