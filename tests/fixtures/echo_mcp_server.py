"""Tiny MCP server used by the MCP transport tests."""
import sys
from mcp.server.mcpserver import MCPServer

app = MCPServer("echo")


@app.tool()
def echo(text: str) -> str:
    """Echo text back."""
    return f"echo: {text}"


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "stdio"
    if mode == "stdio":
        app.run()
    else:
        app.run(mode, host="127.0.0.1", port=int(sys.argv[2]))
