"""Isolated stdio peer. No external API, credentials or filesystem access."""

from mcp.server.mcpserver import MCPServer

server = MCPServer("ttrfixture")


@server.tool()
def ttr_ping() -> str:
    """Return the fixture's marker."""
    return "MCP_PROOF_OK"


if __name__ == "__main__":
    server.run(transport="stdio")
