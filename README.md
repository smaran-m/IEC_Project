# IEC Project
## Graphics Editing MCP
This is a project for CS 6365 Spring 2026, Intro to Enterprise Computing.

The goal of this project is to create an MCP server for graphics editing software like Krita and Aseprite in order to allow people to describe changes in natural language, and have them executed by an LLM via an MCP server.

In the folder scripts/aseprite there is a lua script that can be loaded into Aseprite to make batch edits to multiple similar cels at once, serving as a demonstration for scripting one of these softwares.

## Krita MCP Server

### Architecture

The Krita MCP integration has two components:

1. **Krita Plugin** (`krita_plugin/`) - A Python plugin that runs inside Krita and starts a TCP server on `localhost:52152`. It receives JSON commands and executes them using the Krita Python API.
2. **MCP Server** (`mcp_server/`) - A standalone Python MCP server that Claude (or any MCP client) connects to. It forwards tool calls to the Krita plugin over TCP.

### Setup

#### 1. Install the Krita plugin

```bash
python install_krita_plugin.py
```

Then in Krita:
- Settings > Configure Krita > Python Plugin Manager
- Enable **MCP Bridge**
- Restart Krita
- Tools > Scripts > **MCP Bridge: Start/Stop**

#### 2. Install MCP server dependencies

```bash
pip install -r mcp_server/requirements.txt
```

#### 3. Configure your MCP client

**Claude Code (CLI or VS Code extension):**

```bash
claude mcp add krita -- python path/to/mcp_server/krita_mcp_server.py
```

Or add manually to `.claude/settings.json` in the project root:

```json
{
  "mcpServers": {
    "krita": {
      "command": "python",
      "args": ["path/to/mcp_server/krita_mcp_server.py"]
    }
  }
}
```

After adding, restart Claude Code (reload the VS Code window or restart the CLI). Verify with `/mcp` in chat.

**Claude Desktop:**

Add to `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "krita": {
      "command": "python",
      "args": ["path/to/mcp_server/krita_mcp_server.py"]
    }
  }
}
```

### Available Tools (80 total)

| Category | Tools |
|----------|-------|
| Documents (11) | `create_document`, `open_document`, `save_document`, `export_document`, `close_document`, `resize_document`, `resize_canvas`, `crop_document`, `get_active_document_info`, `list_documents`, `set_active_document` |
| Layers (17) | `list_layers`, `add_layer`, `remove_layer`, `set_active_layer`, `get_active_layer_info`, `set_layer_visibility`, `set_layer_opacity`, `duplicate_layer`, `rename_layer`, `reorder_layer`, `merge_down`, `merge_visible`, `flatten_image`, `set_layer_blend_mode`, `list_blend_modes`, `set_layer_locked`, `import_layer` |
| Groups (2) | `create_group`, `move_to_group` |
| Masks (6) | `create_transparency_mask`, `create_filter_mask`, `set_mask_data`, `fill_mask`, `toggle_mask`, `remove_mask` |
| Selections (6) | `select_rect`, `select_ellipse`, `select_all`, `deselect`, `invert_selection`, `get_selection_bounds` |
| Filters (3) | `list_filters`, `apply_filter`, `get_filter_config` |
| Transform (4) | `scale_layer`, `rotate_layer`, `mirror_layer`, `crop_layer` |
| Drawing (12) | `set_foreground_color`, `set_background_color`, `set_brush_preset`, `list_brush_presets`, `set_brush_size`, `fill_layer`, `fill_selection`, `set_pixel_data`, `get_pixel_data`, `paint_stroke`, `paint_rectangle`, `sample_color` |
| Edit (6) | `copy`, `cut`, `paste_as_layer`, `clear`, `undo`, `redo` |
| Batch helpers (5) | `draw_gradient`, `draw_ellipse_filled`, `draw_polygon_filled`, `flood_fill`, `adjust_colors` |
| Compound (6) | `clear_rect`, `add_filled_layer`, `apply_filter_to_layer`, `paint_stroke_colored`, `export_flat`, `scale_document` |
| Debug (2) | `ping`, `list_actions` |