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


@mcp.tool()
async def rename_layer(name: str, new_name: str) -> str:
    """Rename a layer.

    Args:
        name: Current layer name
        new_name: New name for the layer
    """
    result = await send_command("rename_layer", {"name": name, "newName": new_name})
    return json.dumps(result, indent=2)


@mcp.tool()
async def reorder_layer(name: str, index: int) -> str:
    """Move a layer to a different position in the stack.

    Args:
        name: Layer name
        index: New stack index (0 = bottom)
    """
    result = await send_command("reorder_layer", {"name": name, "index": index})
    return json.dumps(result, indent=2)


@mcp.tool()
async def merge_layer_down(name: str) -> str:
    """Merge a layer with the one below it.

    Args:
        name: Name of the layer to merge down
    """
    result = await send_command("merge_down", {"name": name})
    return json.dumps(result, indent=2)


@mcp.tool()
async def flatten_image() -> str:
    """Flatten all layers in the active document into one."""
    result = await send_command("flatten_image")
    return json.dumps(result, indent=2)


@mcp.tool()
async def set_layer_blend_mode(name: str, blend_mode: str) -> str:
    """Set a layer's blending mode.

    Args:
        name: Layer name
        blend_mode: Blending mode (e.g. "normal", "multiply", "screen", "overlay", "darken", "lighten", "dodge", "burn", "hard_light", "soft_light", "difference")
    """
    result = await send_command("set_layer_blend_mode", {"name": name, "blendMode": blend_mode})
    return json.dumps(result, indent=2)


@mcp.tool()
async def set_layer_locked(name: str, locked: bool) -> str:
    """Lock or unlock a layer.

    Args:
        name: Layer name
        locked: Whether the layer should be locked
    """
    result = await send_command("set_layer_locked", {"name": name, "locked": locked})
    return json.dumps(result, indent=2)


# Selection tools

@mcp.tool()
async def select_rect(x: int = 0, y: int = 0, width: int = 0, height: int = 0) -> str:
    """Create a rectangular selection.

    Args:
        x: Left coordinate
        y: Top coordinate
        width: Width of selection (0 = full document width)
        height: Height of selection (0 = full document height)
    """
    args = {"x": x, "y": y}
    if width:
        args["width"] = width
    if height:
        args["height"] = height
    result = await send_command("select_rect", args)
    return json.dumps(result, indent=2)


@mcp.tool()
async def select_ellipse(x: int = 0, y: int = 0, width: int = 0, height: int = 0) -> str:
    """Create an elliptical selection.

    Args:
        x: Left coordinate of bounding box
        y: Top coordinate of bounding box
        width: Width of bounding box (0 = full document width)
        height: Height of bounding box (0 = full document height)
    """
    args = {"x": x, "y": y}
    if width:
        args["width"] = width
    if height:
        args["height"] = height
    result = await send_command("select_ellipse", args)
    return json.dumps(result, indent=2)


@mcp.tool()
async def select_all() -> str:
    """Select the entire canvas."""
    result = await send_command("select_all")
    return json.dumps(result, indent=2)


@mcp.tool()
async def deselect() -> str:
    """Clear the current selection."""
    result = await send_command("deselect")
    return json.dumps(result, indent=2)


@mcp.tool()
async def invert_selection() -> str:
    """Invert the current selection."""
    result = await send_command("invert_selection")
    return json.dumps(result, indent=2)


@mcp.tool()
async def get_selection_bounds() -> str:
    """Get the bounding box of the current selection."""
    result = await send_command("get_selection_bounds")
    return json.dumps(result, indent=2)


# Filter tools

@mcp.tool()
async def list_filters(filter: str = "") -> str:
    """List available filters in Krita, optionally filtered by name.

    Args:
        filter: Optional substring to filter filter names
    """
    result = await send_command("list_filters", {"filter": filter})
    return json.dumps(result, indent=2)


@mcp.tool()
async def apply_filter(name: str, params: dict | None = None) -> str:
    """Apply a filter to the active layer.

    Args:
        name: Filter name (use list_filters to see available filters)
        params: Optional dict of filter parameters (use get_filter_config to see available params)
    """
    args = {"name": name}
    if params:
        args["params"] = params
    result = await send_command("apply_filter", args)
    return json.dumps(result, indent=2)


@mcp.tool()
async def get_filter_config(name: str) -> str:
    """Get the configurable parameters for a filter.

    Args:
        name: Filter name
    """
    result = await send_command("get_filter_config", {"name": name})
    return json.dumps(result, indent=2)


# Transform tools

@mcp.tool()
async def scale_layer(name: str, width: int, height: int) -> str:
    """Scale a layer to new dimensions.

    Args:
        name: Layer name
        width: New width in pixels
        height: New height in pixels
    """
    result = await send_command("scale_layer", {"name": name, "width": width, "height": height})
    return json.dumps(result, indent=2)


@mcp.tool()
async def rotate_layer(name: str, angle: float) -> str:
    """Rotate a layer by a given angle.

    Args:
        name: Layer name
        angle: Rotation angle in degrees (positive = clockwise)
    """
    result = await send_command("rotate_layer", {"name": name, "angle": angle})
    return json.dumps(result, indent=2)


@mcp.tool()
async def mirror_layer(name: str, axis: str = "horizontal") -> str:
    """Mirror (flip) a layer.

    Args:
        name: Layer name
        axis: "horizontal" or "vertical"
    """
    result = await send_command("mirror_layer", {"name": name, "axis": axis})
    return json.dumps(result, indent=2)


@mcp.tool()
async def crop_layer(name: str, x: int, y: int, width: int, height: int) -> str:
    """Crop a layer to a rectangular region.

    Args:
        name: Layer name
        x: Left coordinate
        y: Top coordinate
        width: Width of crop area
        height: Height of crop area
    """
    result = await send_command("crop_layer", {"name": name, "x": x, "y": y, "width": width, "height": height})
    return json.dumps(result, indent=2)


@mcp.tool()
async def resize_canvas(width: int, height: int, x_offset: int = 0, y_offset: int = 0) -> str:
    """Resize the document canvas with offset control.

    Args:
        width: New canvas width
        height: New canvas height
        x_offset: Horizontal offset for existing content
        y_offset: Vertical offset for existing content
    """
    result = await send_command("resize_canvas", {"width": width, "height": height, "xOffset": x_offset, "yOffset": y_offset})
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


@mcp.tool()
async def set_background_color(r: int, g: int, b: int, a: int = 255) -> str:
    """Set the background color.

    Args:
        r: Red (0-255)
        g: Green (0-255)
        b: Blue (0-255)
        a: Alpha (0-255)
    """
    result = await send_command("set_background_color", {"r": r, "g": g, "b": b, "a": a})
    return json.dumps(result, indent=2)


@mcp.tool()
async def get_pixel_data(x: int, y: int, width: int, height: int) -> str:
    """Read pixel data (RGBA) from a rectangular region of the active layer. Max 65536 pixels per call.

    Args:
        x: Left coordinate
        y: Top coordinate
        width: Width of region
        height: Height of region
    """
    result = await send_command("get_pixel_data", {"x": x, "y": y, "width": width, "height": height})
    return json.dumps(result, indent=2)


@mcp.tool()
async def paint_stroke(points: list[list[float]]) -> str:
    """Paint a brush stroke on the active layer using the current brush and color.
    Each point is [x, y] or [x, y, pressure].

    Args:
        points: List of points, each as [x, y] or [x, y, pressure] where pressure is 0.0-1.0
    """
    result = await send_command("paint_stroke", {"points": points})
    return json.dumps(result, indent=2)


@mcp.tool()
async def paint_rectangle(
    x: int, y: int, width: int, height: int,
    r: int = 0, g: int = 0, b: int = 0, a: int = 255,
    fill: bool = True, thickness: int = 1,
) -> str:
    """Draw a rectangle on the active layer using direct pixel data.

    Args:
        x: Left coordinate
        y: Top coordinate
        width: Rectangle width
        height: Rectangle height
        r: Red (0-255)
        g: Green (0-255)
        b: Blue (0-255)
        a: Alpha (0-255)
        fill: If True, fill the rectangle; if False, draw only the outline
        thickness: Outline thickness in pixels (only used when fill=False)
    """
    result = await send_command("paint_rectangle", {
        "x": x, "y": y, "width": width, "height": height,
        "r": r, "g": g, "b": b, "a": a, "fill": fill, "thickness": thickness,
    })
    return json.dumps(result, indent=2)


# Mask tools

@mcp.tool()
async def create_transparency_mask(layer: str, name: str = "Transparency Mask") -> str:
    """Create a transparency mask on a layer. The mask starts fully opaque (white).

    Args:
        layer: Name of the layer to add the mask to
        name: Name for the mask
    """
    result = await send_command("create_transparency_mask", {"layer": layer, "name": name})
    return json.dumps(result, indent=2)


@mcp.tool()
async def create_filter_mask(layer: str, filter: str, name: str = "Filter Mask", params: dict | None = None) -> str:
    """Create a filter mask on a layer for non-destructive filtering.

    Args:
        layer: Name of the layer to add the mask to
        filter: Filter name (use list_filters to see available filters)
        name: Name for the mask
        params: Optional filter parameters
    """
    args = {"layer": layer, "filter": filter, "name": name}
    if params:
        args["params"] = params
    result = await send_command("create_filter_mask", args)
    return json.dumps(result, indent=2)


@mcp.tool()
async def set_mask_data(mask: str, x: int, y: int, width: int, height: int, data: list[int]) -> str:
    """Set pixel data on a mask. Values are grayscale: 0 = hidden, 255 = visible.

    Args:
        mask: Name of the mask
        x: Left coordinate
        y: Top coordinate
        width: Width of region
        height: Height of region
        data: Flat list of grayscale values (length must be width * height)
    """
    result = await send_command("set_mask_data", {"mask": mask, "x": x, "y": y, "width": width, "height": height, "data": data})
    return json.dumps(result, indent=2)


@mcp.tool()
async def fill_mask(mask: str, value: int = 255) -> str:
    """Fill an entire mask with a single value.

    Args:
        mask: Name of the mask
        value: Grayscale value (0 = fully hidden, 255 = fully visible)
    """
    result = await send_command("fill_mask", {"mask": mask, "value": value})
    return json.dumps(result, indent=2)


@mcp.tool()
async def toggle_mask(mask: str, enabled: bool) -> str:
    """Enable or disable a mask without removing it.

    Args:
        mask: Name of the mask
        enabled: Whether the mask should be active
    """
    result = await send_command("toggle_mask", {"mask": mask, "enabled": enabled})
    return json.dumps(result, indent=2)


@mcp.tool()
async def remove_mask(mask: str) -> str:
    """Remove a mask by name.

    Args:
        mask: Name of the mask to remove
    """
    result = await send_command("remove_mask", {"mask": mask})
    return json.dumps(result, indent=2)


# Copy / Paste tools

@mcp.tool()
async def copy() -> str:
    """Copy the current selection on the active layer to the internal clipboard."""
    result = await send_command("copy")
    return json.dumps(result, indent=2)


@mcp.tool()
async def cut() -> str:
    """Cut the current selection (copy + clear) on the active layer."""
    result = await send_command("cut")
    return json.dumps(result, indent=2)


@mcp.tool()
async def paste_as_layer(name: str = "Pasted Layer") -> str:
    """Paste clipboard content as a new layer.

    Args:
        name: Name for the new layer
    """
    result = await send_command("paste_as_layer", {"name": name})
    return json.dumps(result, indent=2)


# Group layer tools

@mcp.tool()
async def create_group(name: str = "Group") -> str:
    """Create a new group layer.

    Args:
        name: Name for the group
    """
    result = await send_command("create_group", {"name": name})
    return json.dumps(result, indent=2)


@mcp.tool()
async def move_to_group(layer: str, group: str) -> str:
    """Move a layer into a group layer.

    Args:
        layer: Name of the layer to move
        group: Name of the group to move it into
    """
    result = await send_command("move_to_group", {"layer": layer, "group": group})
    return json.dumps(result, indent=2)


# Utility tools

@mcp.tool()
async def sample_color(x: int, y: int) -> str:
    """Read the RGBA color at a specific pixel coordinate on the active layer.

    Args:
        x: X coordinate
        y: Y coordinate
    """
    result = await send_command("sample_color", {"x": x, "y": y})
    return json.dumps(result, indent=2)


@mcp.tool()
async def list_blend_modes(filter: str = "") -> str:
    """List all available layer blending modes.

    Args:
        filter: Optional substring to filter mode names
    """
    result = await send_command("list_blend_modes", {"filter": filter})
    return json.dumps(result, indent=2)


@mcp.tool()
async def crop_document(x: int, y: int, width: int, height: int) -> str:
    """Crop the entire document to a specified rectangle.

    Args:
        x: Left coordinate
        y: Top coordinate
        width: Width of crop area
        height: Height of crop area
    """
    result = await send_command("crop_document", {"x": x, "y": y, "width": width, "height": height})
    return json.dumps(result, indent=2)


@mcp.tool()
async def get_active_layer_info() -> str:
    """Get detailed info about the currently active layer (name, type, visibility, opacity, blend mode, bounds, children)."""
    result = await send_command("get_active_layer_info")
    return json.dumps(result, indent=2)


@mcp.tool()
async def merge_visible() -> str:
    """Merge all visible layers into one."""
    result = await send_command("merge_visible")
    return json.dumps(result, indent=2)


@mcp.tool()
async def import_layer(path: str, name: str = "Imported Layer") -> str:
    """Import an image file as a new layer in the active document.

    Args:
        path: Absolute file path to the image
        name: Name for the new layer
    """
    result = await send_command("import_layer", {"path": path, "name": name})
    return json.dumps(result, indent=2)


# Edit actions

@mcp.tool()
async def clear() -> str:
    """Clear (delete) the content within the current selection on the active layer, making it transparent. If no selection exists, clears the entire layer."""
    result = await send_command("clear")
    return json.dumps(result, indent=2)


@mcp.tool()
async def fill_selection(r: int = 0, g: int = 0, b: int = 0, a: int = 255) -> str:
    """Fill the current selection (or entire layer if no selection) with a color.

    Args:
        r: Red (0-255)
        g: Green (0-255)
        b: Blue (0-255)
        a: Alpha (0-255)
    """
    result = await send_command("fill_selection", {"r": r, "g": g, "b": b, "a": a})
    return json.dumps(result, indent=2)


# Undo / Redo tools

@mcp.tool()
async def undo() -> str:
    """Undo the last action in Krita."""
    result = await send_command("undo")
    return json.dumps(result, indent=2)


@mcp.tool()
async def redo() -> str:
    """Redo the last undone action in Krita."""
    result = await send_command("redo")
    return json.dumps(result, indent=2)


@mcp.tool()
async def list_actions(filter: str = "") -> str:
    """List all available Krita action names. Use this to discover action names for debugging.

    Args:
        filter: Optional substring to filter action names (e.g. "clear", "fill", "edit")
    """
    result = await send_command("list_actions", {"filter": filter})
    return json.dumps(result, indent=2)


# Compound / convenience tools
# Each folds multiple common MCP round-trips into a single call.

@mcp.tool()
async def clear_rect(x: int, y: int, width: int, height: int) -> str:
    """Clear (make transparent) a rectangular region on the active layer in one call.
    Use this instead of select_rect → clear → deselect (3 calls → 1).

    Args:
        x/y: Top-left corner
        width/height: Size of region
    """
    result = await send_command("clear_rect", {"x": x, "y": y, "width": width, "height": height})
    return json.dumps(result, indent=2)


@mcp.tool()
async def add_filled_layer(name: str, r: int, g: int, b: int, a: int = 255) -> str:
    """Create a new layer and fill it with a solid color in one call.
    Use this instead of add_layer → set_active_layer → fill_layer (3 calls → 1).

    Args:
        name: Layer name
        r/g/b/a: Fill color (RGBA 0-255)
    """
    result = await send_command("add_filled_layer", {"name": name, "r": r, "g": g, "b": b, "a": a})
    return json.dumps(result, indent=2)


@mcp.tool()
async def apply_filter_to_layer(layer: str, filter: str, params: dict | None = None) -> str:
    """Apply a filter to a named layer without needing to set it active first.
    Use this instead of set_active_layer → apply_filter (2 calls → 1).

    Args:
        layer: Name of the layer to apply the filter to
        filter: Filter name (use list_filters to see available filters)
        params: Optional filter parameters dict
    """
    args: dict = {"layer": layer, "filter": filter}
    if params:
        args["params"] = params
    result = await send_command("apply_filter_to_layer", args)
    return json.dumps(result, indent=2)


@mcp.tool()
async def paint_stroke_colored(
    points: list[list[float]],
    r: int = 0, g: int = 0, b: int = 0, a: int = 255,
    size: float | None = None,
    preset: str | None = None,
) -> str:
    """Set color, brush size, preset, and paint a stroke all in one call.
    Use this instead of set_foreground_color → set_brush_preset → set_brush_size → paint_stroke (4 calls → 1).

    Args:
        points: List of [x, y] or [x, y, pressure] coordinates
        r/g/b/a: Stroke color (RGBA 0-255)
        size: Optional brush size in pixels
        preset: Optional brush preset name
    """
    args: dict = {"points": points, "r": r, "g": g, "b": b, "a": a}
    if size is not None:
        args["size"] = size
    if preset is not None:
        args["preset"] = preset
    result = await send_command("paint_stroke_colored", args)
    return json.dumps(result, indent=2)


@mcp.tool()
async def export_flat(path: str) -> str:
    """Flatten the document and export to a file in one call.
    Use this instead of flatten_image → export_document (2 calls → 1).

    Args:
        path: Absolute file path for the export (e.g. C:/images/output.png)
    """
    result = await send_command("export_flat", {"path": path})
    return json.dumps(result, indent=2)


@mcp.tool()
async def scale_document(factor: float) -> str:
    """Scale the document by a multiplier rather than absolute pixel dimensions.
    Use this instead of get_active_document_info → compute → resize_document (3 calls → 1).

    Args:
        factor: Scale multiplier (e.g. 0.5 = half size, 2.0 = double size)
    """
    result = await send_command("scale_document", {"factor": factor})
    return json.dumps(result, indent=2)


# Batch helpers
# These perform multi-pixel operations in a single command to avoid the LLM
# falling back to issuing one MCP call per pixel.

@mcp.tool()
async def draw_gradient(
    r1: int, g1: int, b1: int,
    r2: int, g2: int, b2: int,
    x: int = 0, y: int = 0, width: int = 0, height: int = 0,
    a1: int = 255, a2: int = 255,
    mode: str = "linear",
    angle: float = 0.0,
) -> str:
    """Fill a region with a gradient between two colors. Computed server-side in one call.

    Args:
        r1/g1/b1/a1: Start color (RGBA 0-255)
        r2/g2/b2/a2: End color (RGBA 0-255)
        x/y/width/height: Region (defaults to full layer)
        mode: 'linear' or 'radial'
        angle: Angle in degrees for linear gradient (0 = left→right, 90 = top→bottom)
    """
    result = await send_command("draw_gradient", {
        "r1": r1, "g1": g1, "b1": b1, "a1": a1,
        "r2": r2, "g2": g2, "b2": b2, "a2": a2,
        "x": x, "y": y, "width": width, "height": height,
        "mode": mode, "angle": angle,
    })
    return json.dumps(result, indent=2)


@mcp.tool()
async def draw_ellipse_filled(
    x: int, y: int, width: int, height: int,
    r: int = 0, g: int = 0, b: int = 0, a: int = 255,
) -> str:
    """Draw a filled ellipse or circle on the active layer. Computed server-side in one call (no anti-aliasing; for smooth circles use select_ellipse + fill_selection instead).

    Args:
        x/y: Top-left corner of the bounding box
        width/height: Size of the ellipse bounding box
        r/g/b/a: Fill color (RGBA 0-255)
    """
    result = await send_command("draw_ellipse_filled", {
        "x": x, "y": y, "width": width, "height": height,
        "r": r, "g": g, "b": b, "a": a,
    })
    return json.dumps(result, indent=2)


@mcp.tool()
async def draw_polygon_filled(
    points: list[list[int]],
    r: int = 0, g: int = 0, b: int = 0, a: int = 255,
) -> str:
    """Draw a filled polygon on the active layer using scan-line fill. Computed server-side in one call (no anti-aliasing; edges may appear jagged for diagonal lines).

    Args:
        points: List of [x, y] coordinate pairs (minimum 3)
        r/g/b/a: Fill color (RGBA 0-255)
    """
    result = await send_command("draw_polygon_filled", {
        "points": points, "r": r, "g": g, "b": b, "a": a,
    })
    return json.dumps(result, indent=2)


@mcp.tool()
async def flood_fill(
    x: int, y: int,
    r: int = 0, g: int = 0, b: int = 0, a: int = 255,
    tolerance: int = 15,
) -> str:
    """Bucket-fill a connected region of similar color at a seed point. Computed server-side in one call.

    Args:
        x/y: Seed point coordinate
        r/g/b/a: Fill color (RGBA 0-255)
        tolerance: How similar colors need to be to flood (0 = exact, 255 = everything)
    """
    result = await send_command("flood_fill", {
        "x": x, "y": y, "r": r, "g": g, "b": b, "a": a,
        "tolerance": tolerance,
    })
    return json.dumps(result, indent=2)


@mcp.tool()
async def adjust_colors(
    brightness: int = 0,
    contrast: int = 0,
    hue_shift: float = 0.0,
    x: int = 0, y: int = 0, width: int = 0, height: int = 0,
) -> str:
    """Adjust brightness, contrast, and hue of a region in one call. Computed server-side.

    Args:
        brightness: Additive brightness offset (-255 to 255)
        contrast: Contrast adjustment (-255 to 255)
        hue_shift: Hue rotation in degrees (0-360)
        x/y/width/height: Region to adjust (defaults to full layer)
    """
    result = await send_command("adjust_colors", {
        "brightness": brightness, "contrast": contrast, "hue_shift": hue_shift,
        "x": x, "y": y, "width": width, "height": height,
    })
    return json.dumps(result, indent=2)


if __name__ == "__main__":
    mcp.run()
