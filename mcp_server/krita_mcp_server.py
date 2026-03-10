"""
Krita MCP Server

A Model Context Protocol server that exposes Krita operations as tools.
Connects to the Krita MCP Bridge plugin via TCP.
"""

import asyncio
import json
import sys
from contextlib import asynccontextmanager

from mcp.server.fastmcp import FastMCP

KRITA_HOST = "127.0.0.1"
KRITA_PORT = 52152


async def send_command(command: str, args: dict | None = None) -> dict:
    """Send a command to the Krita TCP bridge and return the result."""
    try:
        reader, writer = await asyncio.open_connection(KRITA_HOST, KRITA_PORT)
    except ConnectionRefusedError:
        return {"error": "Cannot connect to Krita. Make sure Krita is running and the MCP Bridge plugin is started (Tools > Scripts > MCP Bridge: Start/Stop)."}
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


mcp = FastMCP("Krita MCP Server")


# Document tools

@mcp.tool()
async def ping() -> str:
    """Check connection to Krita and get version info."""
    result = await send_command("ping")
    return json.dumps(result, indent=2)


@mcp.tool()
async def get_active_document_info() -> str:
    """Get information about the currently active document in Krita (name, dimensions, color mode, etc.)."""
    result = await send_command("get_active_document_info")
    return json.dumps(result, indent=2)


@mcp.tool()
async def create_document(
    width: int = 1920,
    height: int = 1080,
    name: str = "Untitled",
    color_model: str = "RGBA",
    color_depth: str = "U8",
    dpi: float = 300.0,
) -> str:
    """Create a new document in Krita.

    Args:
        width: Width in pixels
        height: Height in pixels
        name: Document name
        color_model: Color model (RGBA, CMYKA, etc.)
        color_depth: Bit depth (U8, U16, F16, F32)
        dpi: Resolution in dots per inch
    """
    result = await send_command("create_document", {
        "width": width, "height": height, "name": name,
        "colorModel": color_model, "colorDepth": color_depth, "dpi": dpi,
    })
    return json.dumps(result, indent=2)


@mcp.tool()
async def open_document(path: str) -> str:
    """Open an existing document in Krita.

    Args:
        path: Absolute file path to the document
    """
    result = await send_command("open_document", {"path": path})
    return json.dumps(result, indent=2)


@mcp.tool()
async def save_document(path: str = "") -> str:
    """Save the active document. If path is provided, saves to that location (Save As).

    Args:
        path: Optional file path for Save As
    """
    args = {}
    if path:
        args["path"] = path
    result = await send_command("save_document", args)
    return json.dumps(result, indent=2)


@mcp.tool()
async def export_document(path: str) -> str:
    """Export the active document to a file (PNG, JPEG, etc. based on extension).

    Args:
        path: Absolute file path for the export (e.g. /path/to/image.png)
    """
    result = await send_command("export_document", {"path": path})
    return json.dumps(result, indent=2)


@mcp.tool()
async def close_document() -> str:
    """Close the active document."""
    result = await send_command("close_document")
    return json.dumps(result, indent=2)


@mcp.tool()
async def resize_document(width: int, height: int) -> str:
    """Resize the active document canvas.

    Args:
        width: New width in pixels
        height: New height in pixels
    """
    result = await send_command("resize_document", {"width": width, "height": height})
    return json.dumps(result, indent=2)


@mcp.tool()
async def list_documents() -> str:
    """List all open documents in Krita."""
    result = await send_command("list_documents")
    return json.dumps(result, indent=2)


@mcp.tool()
async def set_active_document(name: str = "", file_name: str = "") -> str:
    """Switch to a different open document by name or file path.

    Args:
        name: Document name
        file_name: Document file path
    """
    args = {}
    if name:
        args["name"] = name
    if file_name:
        args["fileName"] = file_name
    result = await send_command("set_active_document", args)
    return json.dumps(result, indent=2)


# Layer tools

@mcp.tool()
async def list_layers() -> str:
    """List all layers in the active document with their properties."""
    result = await send_command("list_layers")
    return json.dumps(result, indent=2)


@mcp.tool()
async def add_layer(name: str = "New Layer", layer_type: str = "paintlayer") -> str:
    """Add a new layer to the active document.

    Args:
        name: Layer name
        layer_type: Type of layer (paintlayer, grouplayer, filterlayer, filllayer)
    """
    result = await send_command("add_layer", {"name": name, "type": layer_type})
    return json.dumps(result, indent=2)


@mcp.tool()
async def remove_layer(name: str) -> str:
    """Remove a layer by name from the active document.

    Args:
        name: Name of the layer to remove
    """
    result = await send_command("remove_layer", {"name": name})
    return json.dumps(result, indent=2)


@mcp.tool()
async def set_active_layer(name: str) -> str:
    """Set the active (selected) layer by name.

    Args:
        name: Name of the layer to activate
    """
    result = await send_command("set_active_layer", {"name": name})
    return json.dumps(result, indent=2)


@mcp.tool()
async def set_layer_visibility(name: str, visible: bool) -> str:
    """Show or hide a layer.

    Args:
        name: Layer name
        visible: Whether the layer should be visible
    """
    result = await send_command("set_layer_visibility", {"name": name, "visible": visible})
    return json.dumps(result, indent=2)


@mcp.tool()
async def set_layer_opacity(name: str, opacity: int) -> str:
    """Set a layer's opacity.

    Args:
        name: Layer name
        opacity: Opacity value (0-255)
    """
    result = await send_command("set_layer_opacity", {"name": name, "opacity": opacity})
    return json.dumps(result, indent=2)


@mcp.tool()
async def duplicate_layer(name: str) -> str:
    """Duplicate a layer by name.

    Args:
        name: Name of the layer to duplicate
    """
    result = await send_command("duplicate_layer", {"name": name})
    return json.dumps(result, indent=2)


# Drawing / Color tools

@mcp.tool()
async def set_foreground_color(r: int, g: int, b: int, a: int = 255) -> str:
    """Set the foreground (painting) color.

    Args:
        r: Red (0-255)
        g: Green (0-255)
        b: Blue (0-255)
        a: Alpha (0-255)
    """
    result = await send_command("set_foreground_color", {"r": r, "g": g, "b": b, "a": a})
    return json.dumps(result, indent=2)


@mcp.tool()
async def set_brush_preset(name: str) -> str:
    """Set the active brush preset by name.

    Args:
        name: Exact name of the brush preset
    """
    result = await send_command("set_brush_preset", {"name": name})
    return json.dumps(result, indent=2)


@mcp.tool()
async def list_brush_presets(filter: str = "", limit: int = 50) -> str:
    """List available brush presets, optionally filtered by name.

    Args:
        filter: Optional substring filter
        limit: Maximum number of presets to return
    """
    result = await send_command("list_brush_presets", {"filter": filter, "limit": limit})
    return json.dumps(result, indent=2)


@mcp.tool()
async def set_brush_size(size: float) -> str:
    """Set the current brush size in pixels.

    Args:
        size: Brush diameter in pixels
    """
    result = await send_command("set_brush_size", {"size": size})
    return json.dumps(result, indent=2)


@mcp.tool()
async def fill_layer(r: int, g: int, b: int, a: int = 255) -> str:
    """Fill the entire active layer with a solid color.

    Args:
        r: Red (0-255)
        g: Green (0-255)
        b: Blue (0-255)
        a: Alpha (0-255)
    """
    result = await send_command("fill_layer", {"r": r, "g": g, "b": b, "a": a})
    return json.dumps(result, indent=2)


@mcp.tool()
async def set_pixel_data(x: int, y: int, width: int, height: int, pixels: list[int]) -> str:
    """Set raw pixel data for a rectangular region on the active layer.
    Pixels should be a flat list of RGBA values: [r,g,b,a, r,g,b,a, ...].

    Args:
        x: Left coordinate of the region
        y: Top coordinate of the region
        width: Width of the region in pixels
        height: Height of the region in pixels
        pixels: Flat list of RGBA byte values (length must be width * height * 4)
    """
    result = await send_command("set_pixel_data", {
        "x": x, "y": y, "width": width, "height": height, "pixels": pixels,
    })
    return json.dumps(result, indent=2)


if __name__ == "__main__":
    mcp.run()
