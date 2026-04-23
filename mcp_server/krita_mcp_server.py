"""
Krita MCP Server

A Model Context Protocol server that exposes Krita operations as tools.
Connects to the Krita MCP Bridge plugin via TCP (localhost:52152).

Tool definitions are loaded from krita_plugin/krita_mcp_bridge/tool_schemas.py
so this server and the in-Krita chat docker stay in sync.
"""

import asyncio
import json
import os
import sys
from contextlib import asynccontextmanager

# Load the shared tool catalog from the plugin package.
_PLUGIN_PKG = os.path.abspath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "krita_plugin", "krita_mcp_bridge")
)
if _PLUGIN_PKG not in sys.path:
    sys.path.insert(0, _PLUGIN_PKG)
from tool_schemas import TOOL_DEFS, tool_command_and_args  # noqa: E402

import mcp.types as types  # noqa: E402
from mcp.server import NotificationOptions, Server  # noqa: E402
from mcp.server.models import InitializationOptions  # noqa: E402
from mcp.server.stdio import stdio_server  # noqa: E402


KRITA_HOST = "127.0.0.1"
KRITA_PORT = 52152


async def send_command(command: str, args: dict | None = None) -> dict:
    """Send a command to the Krita TCP bridge and return the result."""
    try:
        reader, writer = await asyncio.open_connection(KRITA_HOST, KRITA_PORT)
    except ConnectionRefusedError:
        return {"error": "Cannot connect to Krita. Make sure Krita is running with the MCP Bridge plugin enabled."}
    except Exception as e:
        return {"error": f"Connection failed: {e}"}

    request = {"command": command, "args": args or {}}
    writer.write(json.dumps(request).encode("utf-8") + b"\n")
    await writer.drain()

    response_line = await reader.readline()
    writer.close()
    await writer.wait_closed()

    if not response_line:
        return {"error": "Empty response from Krita"}
    response = json.loads(response_line.decode("utf-8"))
    return response.get("result", response)


server = Server("krita-mcp-server")


@server.list_tools()
async def handle_list_tools() -> list[types.Tool]:
    return [
        types.Tool(
            name=td["name"],
            description=td["description"],
            inputSchema=td["input_schema"],
        )
        for td in TOOL_DEFS
    ]


@server.call_tool()
async def handle_call_tool(name: str, arguments: dict | None) -> list[types.TextContent]:
    try:
        command, tcp_args = tool_command_and_args(name, arguments or {})
    except KeyError:
        return [types.TextContent(type="text", text=json.dumps({"error": f"Unknown tool: {name}"}, indent=2))]
    result = await send_command(command, tcp_args)
    return [types.TextContent(type="text", text=json.dumps(result, indent=2))]


async def main():
    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            InitializationOptions(
                server_name="krita-mcp-server",
                server_version="1.0.0",
                capabilities=server.get_capabilities(
                    notification_options=NotificationOptions(),
                    experimental_capabilities={},
                ),
            ),
        )


if __name__ == "__main__":
    asyncio.run(main())
