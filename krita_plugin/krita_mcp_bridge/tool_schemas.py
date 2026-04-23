"""
Single source of truth for the Krita MCP tool catalog.

Consumed by both:
  - mcp_server/krita_mcp_server.py  (external MCP stdio server for Claude Code/Desktop)
  - krita_plugin/krita_mcp_bridge/embedded_client.py  (in-Krita chat docker)

Each entry describes one tool the LLM can call. "command" is the JSON command
the TCP bridge dispatches; "arg_map" renames tool-side snake_case keys to the
TCP-side keys (usually camelCase) expected by CommandHandler. Tools whose
command name and arg names already match the tool name have no overrides.

The TCP bridge tolerates missing optional keys (CommandHandler uses .get()
with sensible defaults), so callers can simply forward whatever arguments the
LLM supplied — no need to send defaults.
"""


TOOL_DEFS = [
    # ----- Documents -----
    {
        "name": "ping",
        "description": "Check connection to Krita and get version info.",
        "input_schema": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "get_active_document_info",
        "description": "Get information about the currently active document in Krita (name, dimensions, color mode, etc.).",
        "input_schema": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "create_document",
        "description": "Create a new document in Krita.",
        "input_schema": {
            "type": "object",
            "properties": {
                "width": {"type": "integer", "description": "Width in pixels", "default": 1920},
                "height": {"type": "integer", "description": "Height in pixels", "default": 1080},
                "name": {"type": "string", "description": "Document name", "default": "Untitled"},
                "color_model": {"type": "string", "description": "Color model (RGBA, CMYKA, etc.)", "default": "RGBA"},
                "color_depth": {"type": "string", "description": "Bit depth (U8, U16, F16, F32)", "default": "U8"},
                "dpi": {"type": "number", "description": "Resolution in dots per inch", "default": 300.0},
            },
            "required": [],
        },
        "arg_map": {"color_model": "colorModel", "color_depth": "colorDepth"},
    },
    {
        "name": "open_document",
        "description": "Open an existing document in Krita.",
        "input_schema": {
            "type": "object",
            "properties": {"path": {"type": "string", "description": "Absolute file path to the document"}},
            "required": ["path"],
        },
    },
    {
        "name": "save_document",
        "description": "Save the active document. If path is provided, saves to that location (Save As).",
        "input_schema": {
            "type": "object",
            "properties": {"path": {"type": "string", "description": "Optional file path for Save As"}},
            "required": [],
        },
    },
    {
        "name": "export_document",
        "description": "Export the active document to a file (PNG, JPEG, etc. based on extension).",
        "input_schema": {
            "type": "object",
            "properties": {"path": {"type": "string", "description": "Absolute file path for the export (e.g. /path/to/image.png)"}},
            "required": ["path"],
        },
    },
    {
        "name": "close_document",
        "description": "Close the active document.",
        "input_schema": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "resize_document",
        "description": "Resize the active document canvas.",
        "input_schema": {
            "type": "object",
            "properties": {
                "width": {"type": "integer", "description": "New width in pixels"},
                "height": {"type": "integer", "description": "New height in pixels"},
            },
            "required": ["width", "height"],
        },
    },
    {
        "name": "resize_canvas",
        "description": "Resize the document canvas with offset control.",
        "input_schema": {
            "type": "object",
            "properties": {
                "width": {"type": "integer", "description": "New canvas width"},
                "height": {"type": "integer", "description": "New canvas height"},
                "x_offset": {"type": "integer", "description": "Horizontal offset for existing content", "default": 0},
                "y_offset": {"type": "integer", "description": "Vertical offset for existing content", "default": 0},
            },
            "required": ["width", "height"],
        },
        "arg_map": {"x_offset": "xOffset", "y_offset": "yOffset"},
    },
    {
        "name": "crop_document",
        "description": "Crop the entire document to a specified rectangle.",
        "input_schema": {
            "type": "object",
            "properties": {
                "x": {"type": "integer", "description": "Left coordinate"},
                "y": {"type": "integer", "description": "Top coordinate"},
                "width": {"type": "integer", "description": "Width of crop area"},
                "height": {"type": "integer", "description": "Height of crop area"},
            },
            "required": ["x", "y", "width", "height"],
        },
    },
    {
        "name": "list_documents",
        "description": "List all open documents in Krita.",
        "input_schema": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "set_active_document",
        "description": "Switch to a different open document by name or file path.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Document name"},
                "file_name": {"type": "string", "description": "Document file path"},
            },
            "required": [],
        },
        "arg_map": {"file_name": "fileName"},
    },

    # ----- Layers -----
    {
        "name": "list_layers",
        "description": "List all layers in the active document with their properties.",
        "input_schema": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "add_layer",
        "description": "Add a new layer to the active document.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Layer name", "default": "New Layer"},
                "layer_type": {"type": "string", "description": "Type of layer (paintlayer, grouplayer, filterlayer, filllayer)", "default": "paintlayer"},
            },
            "required": [],
        },
        "arg_map": {"layer_type": "type"},
    },
    {
        "name": "remove_layer",
        "description": "Remove a layer by name from the active document.",
        "input_schema": {
            "type": "object",
            "properties": {"name": {"type": "string", "description": "Name of the layer to remove"}},
            "required": ["name"],
        },
    },
    {
        "name": "set_active_layer",
        "description": "Set the active (selected) layer by name.",
        "input_schema": {
            "type": "object",
            "properties": {"name": {"type": "string", "description": "Name of the layer to activate"}},
            "required": ["name"],
        },
    },
    {
        "name": "get_active_layer_info",
        "description": "Get detailed info about the currently active layer (name, type, visibility, opacity, blend mode, bounds, children).",
        "input_schema": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "set_layer_visibility",
        "description": "Show or hide a layer.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Layer name"},
                "visible": {"type": "boolean", "description": "Whether the layer should be visible"},
            },
            "required": ["name", "visible"],
        },
    },
    {
        "name": "set_layer_opacity",
        "description": "Set a layer's opacity.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Layer name"},
                "opacity": {"type": "integer", "description": "Opacity value (0-255)"},
            },
            "required": ["name", "opacity"],
        },
    },
    {
        "name": "duplicate_layer",
        "description": "Duplicate a layer by name. The copy is auto-named '<name> Copy' so both layers remain addressable. Pass 'new_name' to override.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Name of the layer to duplicate"},
                "new_name": {"type": "string", "description": "Optional explicit name for the copy (default: '<name> Copy')"},
            },
            "required": ["name"],
        },
        "arg_map": {"new_name": "new_name"},
    },
    {
        "name": "rename_layer",
        "description": "Rename a layer.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Current layer name"},
                "new_name": {"type": "string", "description": "New name for the layer"},
            },
            "required": ["name", "new_name"],
        },
        "arg_map": {"new_name": "newName"},
    },
    {
        "name": "reorder_layer",
        "description": "Move a layer to a different position in the stack.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Layer name"},
                "index": {"type": "integer", "description": "New stack index (0 = bottom)"},
            },
            "required": ["name", "index"],
        },
    },
    {
        "name": "merge_layer_down",
        "description": "Merge a layer with the one below it.",
        "input_schema": {
            "type": "object",
            "properties": {"name": {"type": "string", "description": "Name of the layer to merge down"}},
            "required": ["name"],
        },
        "command": "merge_down",
    },
    {
        "name": "merge_visible",
        "description": "Merge all visible layers into one.",
        "input_schema": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "flatten_image",
        "description": "Flatten all layers in the active document into one.",
        "input_schema": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "set_layer_blend_mode",
        "description": 'Set a layer\'s blending mode (e.g. "normal", "multiply", "screen", "overlay", "darken", "lighten", "dodge", "burn", "hard_light", "soft_light", "difference").',
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Layer name"},
                "blend_mode": {"type": "string", "description": 'Blending mode (e.g. "normal", "multiply", "screen")'},
            },
            "required": ["name", "blend_mode"],
        },
        "arg_map": {"blend_mode": "blendMode"},
    },
    {
        "name": "list_blend_modes",
        "description": "List all available layer blending modes.",
        "input_schema": {
            "type": "object",
            "properties": {"filter": {"type": "string", "description": "Optional substring to filter mode names", "default": ""}},
            "required": [],
        },
    },
    {
        "name": "set_layer_locked",
        "description": "Lock or unlock a layer.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Layer name"},
                "locked": {"type": "boolean", "description": "Whether the layer should be locked"},
            },
            "required": ["name", "locked"],
        },
    },
    {
        "name": "import_layer",
        "description": "Import an image file as a new layer in the active document.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Absolute file path to the image"},
                "name": {"type": "string", "description": "Name for the new layer", "default": "Imported Layer"},
            },
            "required": ["path"],
        },
    },

    # ----- Groups -----
    {
        "name": "create_group",
        "description": "Create a new group layer.",
        "input_schema": {
            "type": "object",
            "properties": {"name": {"type": "string", "description": "Name for the group", "default": "Group"}},
            "required": [],
        },
    },
    {
        "name": "move_to_group",
        "description": "Move a layer into a group layer.",
        "input_schema": {
            "type": "object",
            "properties": {
                "layer": {"type": "string", "description": "Name of the layer to move"},
                "group": {"type": "string", "description": "Name of the group to move it into"},
            },
            "required": ["layer", "group"],
        },
    },

    # ----- Masks -----
    {
        "name": "create_transparency_mask",
        "description": "Create a transparency mask on a layer. The mask starts fully opaque (white).",
        "input_schema": {
            "type": "object",
            "properties": {
                "layer": {"type": "string", "description": "Name of the layer to add the mask to"},
                "name": {"type": "string", "description": "Name for the mask", "default": "Transparency Mask"},
            },
            "required": ["layer"],
        },
    },
    {
        "name": "create_filter_mask",
        "description": "Create a filter mask on a layer for non-destructive filtering.",
        "input_schema": {
            "type": "object",
            "properties": {
                "layer": {"type": "string", "description": "Name of the layer to add the mask to"},
                "filter": {"type": "string", "description": "Filter name (use list_filters to see available filters)"},
                "name": {"type": "string", "description": "Name for the mask", "default": "Filter Mask"},
                "params": {"type": "object", "description": "Optional filter parameters"},
            },
            "required": ["layer", "filter"],
        },
    },
    {
        "name": "set_mask_data",
        "description": "Set pixel data on a mask. Values are grayscale: 0 = hidden, 255 = visible.",
        "input_schema": {
            "type": "object",
            "properties": {
                "mask": {"type": "string", "description": "Name of the mask"},
                "x": {"type": "integer", "description": "Left coordinate"},
                "y": {"type": "integer", "description": "Top coordinate"},
                "width": {"type": "integer", "description": "Width of region"},
                "height": {"type": "integer", "description": "Height of region"},
                "data": {"type": "array", "items": {"type": "integer"}, "description": "Flat list of grayscale values (length must be width * height)"},
            },
            "required": ["mask", "x", "y", "width", "height", "data"],
        },
    },
    {
        "name": "fill_mask",
        "description": "Fill an entire mask with a single value.",
        "input_schema": {
            "type": "object",
            "properties": {
                "mask": {"type": "string", "description": "Name of the mask"},
                "value": {"type": "integer", "description": "Grayscale value (0 = fully hidden, 255 = fully visible)", "default": 255},
            },
            "required": ["mask"],
        },
    },
    {
        "name": "toggle_mask",
        "description": "Enable or disable a mask without removing it.",
        "input_schema": {
            "type": "object",
            "properties": {
                "mask": {"type": "string", "description": "Name of the mask"},
                "enabled": {"type": "boolean", "description": "Whether the mask should be active"},
            },
            "required": ["mask", "enabled"],
        },
    },
    {
        "name": "remove_mask",
        "description": "Remove a mask by name.",
        "input_schema": {
            "type": "object",
            "properties": {"mask": {"type": "string", "description": "Name of the mask to remove"}},
            "required": ["mask"],
        },
    },

    # ----- Selections -----
    {
        "name": "select_rect",
        "description": "Create a rectangular selection.",
        "input_schema": {
            "type": "object",
            "properties": {
                "x": {"type": "integer", "description": "Left coordinate", "default": 0},
                "y": {"type": "integer", "description": "Top coordinate", "default": 0},
                "width": {"type": "integer", "description": "Width of selection (omit for full document width)"},
                "height": {"type": "integer", "description": "Height of selection (omit for full document height)"},
            },
            "required": [],
        },
    },
    {
        "name": "select_ellipse",
        "description": "Create an elliptical selection.",
        "input_schema": {
            "type": "object",
            "properties": {
                "x": {"type": "integer", "description": "Left coordinate of bounding box", "default": 0},
                "y": {"type": "integer", "description": "Top coordinate of bounding box", "default": 0},
                "width": {"type": "integer", "description": "Width of bounding box (omit for full document width)"},
                "height": {"type": "integer", "description": "Height of bounding box (omit for full document height)"},
            },
            "required": [],
        },
    },
    {
        "name": "select_all",
        "description": "Select the entire canvas.",
        "input_schema": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "deselect",
        "description": "Clear the current selection.",
        "input_schema": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "invert_selection",
        "description": "Invert the current selection.",
        "input_schema": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "get_selection_bounds",
        "description": "Get the bounding box of the current selection.",
        "input_schema": {"type": "object", "properties": {}, "required": []},
    },

    # ----- Filters -----
    {
        "name": "list_filters",
        "description": "List available filters in Krita, optionally filtered by name.",
        "input_schema": {
            "type": "object",
            "properties": {"filter": {"type": "string", "description": "Optional substring to filter filter names", "default": ""}},
            "required": [],
        },
    },
    {
        "name": "apply_filter",
        "description": "Apply a filter to the active layer.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Filter name (use list_filters to see available filters)"},
                "params": {"type": "object", "description": "Optional dict of filter parameters (use get_filter_config to see available params)"},
            },
            "required": ["name"],
        },
    },
    {
        "name": "get_filter_config",
        "description": "Get the configurable parameters for a filter.",
        "input_schema": {
            "type": "object",
            "properties": {"name": {"type": "string", "description": "Filter name"}},
            "required": ["name"],
        },
    },

    # ----- Transform -----
    {
        "name": "scale_layer",
        "description": "Scale a layer to new dimensions.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Layer name"},
                "width": {"type": "integer", "description": "New width in pixels"},
                "height": {"type": "integer", "description": "New height in pixels"},
            },
            "required": ["name", "width", "height"],
        },
    },
    {
        "name": "rotate_layer",
        "description": "Rotate a layer by a given angle.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Layer name"},
                "angle": {"type": "number", "description": "Rotation angle in degrees (positive = clockwise)"},
            },
            "required": ["name", "angle"],
        },
    },
    {
        "name": "mirror_layer",
        "description": "Mirror (flip) a layer.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Layer name"},
                "axis": {"type": "string", "description": '"horizontal" or "vertical"', "default": "horizontal"},
            },
            "required": ["name"],
        },
    },
    {
        "name": "crop_layer",
        "description": "Crop a layer to a rectangular region.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Layer name"},
                "x": {"type": "integer", "description": "Left coordinate"},
                "y": {"type": "integer", "description": "Top coordinate"},
                "width": {"type": "integer", "description": "Width of crop area"},
                "height": {"type": "integer", "description": "Height of crop area"},
            },
            "required": ["name", "x", "y", "width", "height"],
        },
    },

    # ----- Drawing / color -----
    {
        "name": "set_foreground_color",
        "description": "Set the foreground (painting) color.",
        "input_schema": {
            "type": "object",
            "properties": {
                "r": {"type": "integer", "description": "Red (0-255)"},
                "g": {"type": "integer", "description": "Green (0-255)"},
                "b": {"type": "integer", "description": "Blue (0-255)"},
                "a": {"type": "integer", "description": "Alpha (0-255)", "default": 255},
            },
            "required": ["r", "g", "b"],
        },
    },
    {
        "name": "set_background_color",
        "description": "Set the background color.",
        "input_schema": {
            "type": "object",
            "properties": {
                "r": {"type": "integer", "description": "Red (0-255)"},
                "g": {"type": "integer", "description": "Green (0-255)"},
                "b": {"type": "integer", "description": "Blue (0-255)"},
                "a": {"type": "integer", "description": "Alpha (0-255)", "default": 255},
            },
            "required": ["r", "g", "b"],
        },
    },
    {
        "name": "sample_color",
        "description": "Read the RGBA color at a specific pixel coordinate on the active layer.",
        "input_schema": {
            "type": "object",
            "properties": {
                "x": {"type": "integer", "description": "X coordinate"},
                "y": {"type": "integer", "description": "Y coordinate"},
            },
            "required": ["x", "y"],
        },
    },
    {
        "name": "set_brush_preset",
        "description": "Set the active brush preset by name.",
        "input_schema": {
            "type": "object",
            "properties": {"name": {"type": "string", "description": "Exact name of the brush preset"}},
            "required": ["name"],
        },
    },
    {
        "name": "list_brush_presets",
        "description": "List available brush presets, optionally filtered by name.",
        "input_schema": {
            "type": "object",
            "properties": {
                "filter": {"type": "string", "description": "Optional substring filter", "default": ""},
                "limit": {"type": "integer", "description": "Maximum number of presets to return", "default": 50},
            },
            "required": [],
        },
    },
    {
        "name": "set_brush_size",
        "description": "Set the current brush size in pixels.",
        "input_schema": {
            "type": "object",
            "properties": {"size": {"type": "number", "description": "Brush diameter in pixels"}},
            "required": ["size"],
        },
    },
    {
        "name": "fill_layer",
        "description": "Fill the entire active layer with a solid color.",
        "input_schema": {
            "type": "object",
            "properties": {
                "r": {"type": "integer", "description": "Red (0-255)"},
                "g": {"type": "integer", "description": "Green (0-255)"},
                "b": {"type": "integer", "description": "Blue (0-255)"},
                "a": {"type": "integer", "description": "Alpha (0-255)", "default": 255},
            },
            "required": ["r", "g", "b"],
        },
    },
    {
        "name": "fill_selection",
        "description": "Fill the current selection (or entire layer if no selection) with a color.",
        "input_schema": {
            "type": "object",
            "properties": {
                "r": {"type": "integer", "description": "Red (0-255)", "default": 0},
                "g": {"type": "integer", "description": "Green (0-255)", "default": 0},
                "b": {"type": "integer", "description": "Blue (0-255)", "default": 0},
                "a": {"type": "integer", "description": "Alpha (0-255)", "default": 255},
            },
            "required": [],
        },
    },
    {
        "name": "set_pixel_data",
        "description": "Set raw pixel data for a rectangular region on the active layer. Pixels should be a flat list of RGBA values: [r,g,b,a, r,g,b,a, ...].",
        "input_schema": {
            "type": "object",
            "properties": {
                "x": {"type": "integer", "description": "Left coordinate of the region"},
                "y": {"type": "integer", "description": "Top coordinate of the region"},
                "width": {"type": "integer", "description": "Width of the region in pixels"},
                "height": {"type": "integer", "description": "Height of the region in pixels"},
                "pixels": {"type": "array", "items": {"type": "integer"}, "description": "Flat list of RGBA byte values (length must be width * height * 4)"},
            },
            "required": ["x", "y", "width", "height", "pixels"],
        },
    },
    {
        "name": "get_pixel_data",
        "description": "Read pixel data (RGBA) from a rectangular region of the active layer. Max 65536 pixels per call.",
        "input_schema": {
            "type": "object",
            "properties": {
                "x": {"type": "integer", "description": "Left coordinate"},
                "y": {"type": "integer", "description": "Top coordinate"},
                "width": {"type": "integer", "description": "Width of region"},
                "height": {"type": "integer", "description": "Height of region"},
            },
            "required": ["x", "y", "width", "height"],
        },
        # Result is a flat RGBA integer array that, at max size, exceeds the
        # LLM context window on one call. Kept for external MCP clients (raw
        # API access) but hidden from the in-Krita chat docker.
        "llm_visible": False,
    },
    {
        "name": "paint_stroke",
        "description": "Paint a brush stroke on the active layer using the current brush and color. Each point is [x, y] or [x, y, pressure].",
        "input_schema": {
            "type": "object",
            "properties": {
                "points": {
                    "type": "array",
                    "items": {"type": "array", "items": {"type": "number"}},
                    "description": "List of points, each as [x, y] or [x, y, pressure] where pressure is 0.0-1.0",
                },
            },
            "required": ["points"],
        },
    },
    {
        "name": "paint_rectangle",
        "description": "Draw a rectangle on the active layer using direct pixel data.",
        "input_schema": {
            "type": "object",
            "properties": {
                "x": {"type": "integer", "description": "Left coordinate"},
                "y": {"type": "integer", "description": "Top coordinate"},
                "width": {"type": "integer", "description": "Rectangle width"},
                "height": {"type": "integer", "description": "Rectangle height"},
                "r": {"type": "integer", "description": "Red (0-255)", "default": 0},
                "g": {"type": "integer", "description": "Green (0-255)", "default": 0},
                "b": {"type": "integer", "description": "Blue (0-255)", "default": 0},
                "a": {"type": "integer", "description": "Alpha (0-255)", "default": 255},
                "fill": {"type": "boolean", "description": "If True, fill the rectangle; if False, draw only the outline", "default": True},
                "thickness": {"type": "integer", "description": "Outline thickness in pixels (only used when fill=False)", "default": 1},
            },
            "required": ["x", "y", "width", "height"],
        },
    },

    # ----- Edit -----
    {
        "name": "copy",
        "description": "Copy the current selection on the active layer to the internal clipboard.",
        "input_schema": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "cut",
        "description": "Cut the current selection (copy + clear) on the active layer.",
        "input_schema": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "paste_as_layer",
        "description": "Paste clipboard content as a new layer.",
        "input_schema": {
            "type": "object",
            "properties": {"name": {"type": "string", "description": "Name for the new layer", "default": "Pasted Layer"}},
            "required": [],
        },
    },
    {
        "name": "clear",
        "description": "Clear (delete) the content within the current selection on the active layer, making it transparent. If no selection exists, clears the entire layer.",
        "input_schema": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "undo",
        "description": "Undo the last action in Krita.",
        "input_schema": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "redo",
        "description": "Redo the last undone action in Krita.",
        "input_schema": {"type": "object", "properties": {}, "required": []},
    },

    # ----- Batch helpers -----
    {
        "name": "draw_gradient",
        "description": "Fill a region with a gradient between two colors. Computed server-side in one call.",
        "input_schema": {
            "type": "object",
            "properties": {
                "r1": {"type": "integer", "description": "Start color red (0-255)"},
                "g1": {"type": "integer", "description": "Start color green (0-255)"},
                "b1": {"type": "integer", "description": "Start color blue (0-255)"},
                "r2": {"type": "integer", "description": "End color red (0-255)"},
                "g2": {"type": "integer", "description": "End color green (0-255)"},
                "b2": {"type": "integer", "description": "End color blue (0-255)"},
                "x": {"type": "integer", "description": "Region left", "default": 0},
                "y": {"type": "integer", "description": "Region top", "default": 0},
                "width": {"type": "integer", "description": "Region width (0 = full layer)", "default": 0},
                "height": {"type": "integer", "description": "Region height (0 = full layer)", "default": 0},
                "a1": {"type": "integer", "description": "Start color alpha (0-255)", "default": 255},
                "a2": {"type": "integer", "description": "End color alpha (0-255)", "default": 255},
                "mode": {"type": "string", "description": "'linear' or 'radial'", "default": "linear"},
                "angle": {"type": "number", "description": "Angle in degrees for linear gradient (0 = left→right, 90 = top→bottom)", "default": 0.0},
            },
            "required": ["r1", "g1", "b1", "r2", "g2", "b2"],
        },
    },
    {
        "name": "draw_ellipse_filled",
        "description": "Draw a filled ellipse or circle on the active layer. Computed server-side in one call (no anti-aliasing; for smooth circles use select_ellipse + fill_selection instead).",
        "input_schema": {
            "type": "object",
            "properties": {
                "x": {"type": "integer", "description": "Top-left corner x of the bounding box"},
                "y": {"type": "integer", "description": "Top-left corner y of the bounding box"},
                "width": {"type": "integer", "description": "Bounding box width"},
                "height": {"type": "integer", "description": "Bounding box height"},
                "r": {"type": "integer", "description": "Red (0-255)", "default": 0},
                "g": {"type": "integer", "description": "Green (0-255)", "default": 0},
                "b": {"type": "integer", "description": "Blue (0-255)", "default": 0},
                "a": {"type": "integer", "description": "Alpha (0-255)", "default": 255},
            },
            "required": ["x", "y", "width", "height"],
        },
    },
    {
        "name": "draw_polygon_filled",
        "description": "Draw a filled polygon on the active layer using scan-line fill. Computed server-side in one call (no anti-aliasing; edges may appear jagged for diagonal lines).",
        "input_schema": {
            "type": "object",
            "properties": {
                "points": {
                    "type": "array",
                    "items": {"type": "array", "items": {"type": "integer"}},
                    "description": "List of [x, y] coordinate pairs (minimum 3)",
                },
                "r": {"type": "integer", "description": "Red (0-255)", "default": 0},
                "g": {"type": "integer", "description": "Green (0-255)", "default": 0},
                "b": {"type": "integer", "description": "Blue (0-255)", "default": 0},
                "a": {"type": "integer", "description": "Alpha (0-255)", "default": 255},
            },
            "required": ["points"],
        },
    },
    {
        "name": "flood_fill",
        "description": "Bucket-fill a connected region of similar color at a seed point. Computed server-side in one call.",
        "input_schema": {
            "type": "object",
            "properties": {
                "x": {"type": "integer", "description": "Seed point x"},
                "y": {"type": "integer", "description": "Seed point y"},
                "r": {"type": "integer", "description": "Red (0-255)", "default": 0},
                "g": {"type": "integer", "description": "Green (0-255)", "default": 0},
                "b": {"type": "integer", "description": "Blue (0-255)", "default": 0},
                "a": {"type": "integer", "description": "Alpha (0-255)", "default": 255},
                "tolerance": {"type": "integer", "description": "How similar colors need to be to flood (0 = exact, 255 = everything)", "default": 15},
            },
            "required": ["x", "y"],
        },
    },
    {
        "name": "adjust_colors",
        "description": "Adjust brightness, contrast, and hue of a region in one call. Computed server-side.",
        "input_schema": {
            "type": "object",
            "properties": {
                "brightness": {"type": "integer", "description": "Additive brightness offset (-255 to 255)", "default": 0},
                "contrast": {"type": "integer", "description": "Contrast adjustment (-255 to 255)", "default": 0},
                "hue_shift": {"type": "number", "description": "Hue rotation in degrees (0-360)", "default": 0.0},
                "x": {"type": "integer", "description": "Region left", "default": 0},
                "y": {"type": "integer", "description": "Region top", "default": 0},
                "width": {"type": "integer", "description": "Region width (0 = full layer)", "default": 0},
                "height": {"type": "integer", "description": "Region height (0 = full layer)", "default": 0},
            },
            "required": [],
        },
    },

    # ----- Compound / convenience -----
    {
        "name": "clear_rect",
        "description": "Clear (make transparent) a rectangular region on the active layer in one call. Use this instead of select_rect → clear → deselect (3 calls → 1).",
        "input_schema": {
            "type": "object",
            "properties": {
                "x": {"type": "integer", "description": "Top-left x"},
                "y": {"type": "integer", "description": "Top-left y"},
                "width": {"type": "integer", "description": "Region width"},
                "height": {"type": "integer", "description": "Region height"},
            },
            "required": ["x", "y", "width", "height"],
        },
    },
    {
        "name": "add_filled_layer",
        "description": "Create a new layer and fill it with a solid color in one call. Use this instead of add_layer → set_active_layer → fill_layer (3 calls → 1).",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Layer name"},
                "r": {"type": "integer", "description": "Red (0-255)"},
                "g": {"type": "integer", "description": "Green (0-255)"},
                "b": {"type": "integer", "description": "Blue (0-255)"},
                "a": {"type": "integer", "description": "Alpha (0-255)", "default": 255},
            },
            "required": ["name", "r", "g", "b"],
        },
    },
    {
        "name": "apply_filter_to_layer",
        "description": "Apply a filter to a named layer without needing to set it active first. Use this instead of set_active_layer → apply_filter (2 calls → 1).",
        "input_schema": {
            "type": "object",
            "properties": {
                "layer": {"type": "string", "description": "Name of the layer to apply the filter to"},
                "filter": {"type": "string", "description": "Filter name (use list_filters to see available filters)"},
                "params": {"type": "object", "description": "Optional filter parameters dict"},
            },
            "required": ["layer", "filter"],
        },
    },
    {
        "name": "paint_stroke_colored",
        "description": "Set color, brush size, preset, and paint a stroke all in one call. Use this instead of set_foreground_color → set_brush_preset → set_brush_size → paint_stroke (4 calls → 1).",
        "input_schema": {
            "type": "object",
            "properties": {
                "points": {
                    "type": "array",
                    "items": {"type": "array", "items": {"type": "number"}},
                    "description": "List of [x, y] or [x, y, pressure] coordinates",
                },
                "r": {"type": "integer", "description": "Red (0-255)", "default": 0},
                "g": {"type": "integer", "description": "Green (0-255)", "default": 0},
                "b": {"type": "integer", "description": "Blue (0-255)", "default": 0},
                "a": {"type": "integer", "description": "Alpha (0-255)", "default": 255},
                "size": {"type": "number", "description": "Optional brush size in pixels"},
                "preset": {"type": "string", "description": "Optional brush preset name"},
            },
            "required": ["points"],
        },
    },
    {
        "name": "export_flat",
        "description": "Flatten the document and export to a file in one call. Use this instead of flatten_image → export_document (2 calls → 1).",
        "input_schema": {
            "type": "object",
            "properties": {"path": {"type": "string", "description": "Absolute file path for the export (e.g. C:/images/output.png)"}},
            "required": ["path"],
        },
    },
    {
        "name": "scale_document",
        "description": "Scale the document by a multiplier rather than absolute pixel dimensions. Use this instead of get_active_document_info → compute → resize_document (3 calls → 1).",
        "input_schema": {
            "type": "object",
            "properties": {"factor": {"type": "number", "description": "Scale multiplier (e.g. 0.5 = half size, 2.0 = double size)"}},
            "required": ["factor"],
        },
    },
    {
        "name": "add_filter_layer",
        "description": "Create a filter layer (non-destructive, affects all layers below it) bound to a configured filter. Unlike add_layer(type='filterlayer'), this actually binds the filter + params so the layer renders correctly.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Layer name", "default": "Filter Layer"},
                "filter": {"type": "string", "description": "Filter ID (use list_filters to discover)"},
                "params": {"type": "object", "description": "Optional filter parameters (use get_filter_config to discover keys)"},
            },
            "required": ["filter"],
        },
    },
    {
        "name": "copy_alpha_as_mask",
        "description": (
            "Clip one layer to the silhouette of another: reads the alpha "
            "channel of source_layer and writes it as a transparency mask "
            "attached to target_layer. Everything runs server-side so no "
            "pixel data crosses the LLM. "
            "IMPORTANT: source_layer must be the UNMODIFIED original. If "
            "you applied destructive filters (e.g. Height-to-Normal) to a "
            "layer, its alpha no longer represents the original silhouette "
            "— most height-/normal-map filters fill alpha=255 everywhere, "
            "producing an empty or noisy mask. The correct pipeline for "
            "'apply filters to a copy but keep the original shape' is: "
            "duplicate_layer → apply filters to the duplicate → "
            "copy_alpha_as_mask(source=original, target=duplicate)."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "source_layer": {"type": "string", "description": "Layer whose alpha channel defines the silhouette (must be unmodified)"},
                "target_layer": {"type": "string", "description": "Layer that will receive the transparency mask"},
                "mask_name": {"type": "string", "description": "Name for the new mask", "default": "Alpha Cut"},
            },
            "required": ["source_layer", "target_layer"],
        },
    },

    # ----- Debug -----
    {
        "name": "list_actions",
        "description": "List all available Krita action names. Use this to discover action names for debugging.",
        "input_schema": {
            "type": "object",
            "properties": {"filter": {"type": "string", "description": 'Optional substring to filter action names (e.g. "clear", "fill", "edit")', "default": ""}},
            "required": [],
        },
    },
]


TOOLS_BY_NAME = {t["name"]: t for t in TOOL_DEFS}


def tool_command_and_args(tool_name, arguments):
    """Translate an LLM tool call into the TCP bridge's (command, args) tuple.

    arguments: dict of arguments as supplied by the LLM (keyed by the tool's
    schema parameter names). Missing keys are simply not forwarded — the
    CommandHandler fills in defaults via .get().
    """
    t = TOOLS_BY_NAME[tool_name]
    cmd = t.get("command", tool_name)
    arg_map = t.get("arg_map", {})
    tcp_args = {arg_map.get(k, k): v for k, v in (arguments or {}).items()}
    return cmd, tcp_args
