"""stdio MCP server for PADS Logic and PADS Layout."""

from __future__ import annotations

from mcp.server.mcpserver import MCPServer

from pads_mcp.tools import TOOLS


def build_server() -> MCPServer:
    mcp = MCPServer("pads-mcp")
    for tool in TOOLS:
        mcp.tool(name=tool["name"], description=tool["description"], structured_output=False)(tool["fn"])
    return mcp


def main() -> None:
    build_server().run(transport="stdio")


if __name__ == "__main__":
    main()
