# Instructions
## Project Overview

This is a **Krita MCP Server** — a Model Context Protocol integration that lets LLMs control Krita (a digital painting application) through natural language. The project also contains an Aseprite Lua script demo.

## Repository Structure

```
IEC_Project/
├── krita_plugin/                        # Krita Python plugin (runs inside Krita)
│   ├── krita_mcp_bridge.desktop         # Plugin registration manifest
│   └── krita_mcp_bridge/
│       ├── __init__.py
│       └── krita_mcp_bridge.py          # TCP server + command handlers
├── mcp_server/                          # Standalone MCP server process
│   ├── krita_mcp_server.py              # MCP tool definitions (connects to Krita plugin via TCP)
│   └── requirements.txt                 # Python dependencies (mcp>=1.0.0)
├── script/
│   └── aseprite/
│       └── batch_edit.lua               # Aseprite batch editing script (standalone demo)
├── install_krita_plugin.py              # Copies plugin files into Krita's resources
├── README.md
└── INSTRUCTIONS.md                      # This file
```

## Architecture

The system uses a **two-process architecture**:

1. **Krita Plugin** (`krita_plugin/krita_mcp_bridge/krita_mcp_bridge.py`)
   - Runs inside Krita's Python environment
   - Starts a TCP server on `localhost:52152` (newline-delimited JSON protocol)
   - Receives commands, executes them using the Krita Python API on the main thread
   - Key classes: `KritaMCPBridge` (Extension), `TcpBridgeServer` (QTcpServer), `CommandHandler`

2. **MCP Server** (`mcp_server/krita_mcp_server.py`)
   - Standalone Python process using the `mcp` SDK (FastMCP)
   - Runs on stdio transport (launched by the MCP client)
   - Exposes tools that send JSON commands to the Krita plugin over TCP
   - Function `send_command(command, args)` handles all TCP communication

**Data flow:** MCP Client → (stdio) → MCP Server → (TCP localhost:52152) → Krita Plugin → Krita API

## Prerequisites

- **Python 3.10+**
- **Krita** (5.0+ with Python plugin support)
- **pip** for installing Python packages

## How to Build / Install

There is no build step. The project is pure Python.

### Install the Krita plugin

```bash
python install_krita_plugin.py
```

This copies files to Krita's `pykrita/` resource directory (typically `%APPDATA%/krita/pykrita/` on Windows).

After running the installer:
1. Open Krita
2. Settings > Configure Krita > Python Plugin Manager
3. Enable "MCP Bridge"
4. Restart Krita

### Install MCP server dependencies

```bash
pip install -r mcp_server/requirements.txt
```

## How to Run

### Start the Krita bridge

In Krita: **Tools > Scripts > MCP Bridge: Start/Stop**

This toggles the TCP server on/off. When running, the Krita console will show:
```
[MCP Bridge] Listening on localhost:52152
```

### Configure and start the MCP server

The MCP server is launched automatically by the MCP client. You need to register it once.

**Claude Code (recommended — works in both CLI and VS Code extension):**

```bash
claude mcp add krita -- python <absolute-path-to>/mcp_server/krita_mcp_server.py
```

Or add manually to `.claude/settings.json` in the project root:

```json
{
  "mcpServers": {
    "krita": {
      "command": "python",
      "args": ["<absolute-path-to>/mcp_server/krita_mcp_server.py"]
    }
  }
}
```

After adding, restart Claude Code (reload the VS Code window with `Ctrl+Shift+P` → "Developer: Reload Window", or restart the CLI). Verify the server is connected by typing `/mcp` in chat.

**Claude Desktop:**

Add to your `claude_desktop_config.json` (found in `%APPDATA%/Claude/` on Windows):

```json
{
  "mcpServers": {
    "krita": {
      "command": "python",
      "args": ["<absolute-path-to>/mcp_server/krita_mcp_server.py"]
    }
  }
}
```

**Manual testing (no MCP client needed):**

```bash
python mcp_server/krita_mcp_server.py
```

## How to Test

### Test the TCP bridge directly

With the Krita plugin running, you can test via a simple TCP client:

```bash
echo '{"command":"ping","args":{}}' | nc localhost 52152
```

Expected response: `{"result": {"pong": true, "version": "..."}}`

### Test basic commands

```bash
# Get document info
echo '{"command":"get_active_document_info","args":{}}' | nc localhost 52152

# Create a document
echo '{"command":"create_document","args":{"width":800,"height":600,"name":"Test"}}' | nc localhost 52152

# List layers
echo '{"command":"list_layers","args":{}}' | nc localhost 52152

# Add a layer
echo '{"command":"add_layer","args":{"name":"My Layer","type":"paintlayer"}}' | nc localhost 52152
```

On Windows without `nc`, use Python:
```python
import socket, json
s = socket.socket()
s.connect(("127.0.0.1", 52152))
s.sendall(json.dumps({"command": "ping", "args": {}}).encode() + b"\n")
print(s.recv(4096).decode())
s.close()
```

### Test via Claude Code

With the MCP server registered and Krita bridge running, you can test by chatting naturally:

- "Ping Krita to check the connection"
- "Create a new 800x600 document called Test"
- "List the layers in the current document"
- "Fill the active layer with blue"

Use `/mcp` in Claude Code chat to check server status at any time.

## TCP Protocol

The Krita plugin uses **newline-delimited JSON** over TCP on port **52152**.

### Request format
```json
{"command": "<command_name>", "args": {<arguments>}, "id": "<optional_request_id>"}
```

### Response format
```json
{"result": {<result_data>}, "id": "<echoed_request_id>"}
```

Error responses include an `"error"` key in the result:
```json
{"result": {"error": "No active document"}}
```

## Available Commands / MCP Tools (80 total)

### Document operations (11)
| Command | Args | Description |
|---------|------|-------------|
| `ping` | — | Connection check, returns Krita version |
| `get_active_document_info` | — | Get active document metadata |
| `create_document` | `width`, `height`, `name`, `colorModel`, `colorDepth`, `dpi` | Create new document |
| `open_document` | `path` | Open a file |
| `save_document` | `path` (optional) | Save or Save As |
| `export_document` | `path` | Export to PNG/JPEG/etc |
| `close_document` | — | Close active document |
| `resize_document` | `width`, `height` | Resize image dimensions |
| `resize_canvas` | `width`, `height`, `xOffset`, `yOffset` | Resize canvas with offset control |
| `crop_document` | `x`, `y`, `width`, `height` | Crop document to rectangle |
| `list_documents` | — | List all open documents |
| `set_active_document` | `name` or `fileName` | Switch active document |

### Layer operations (17)
| Command | Args | Description |
|---------|------|-------------|
| `list_layers` | — | List all layers with properties |
| `add_layer` | `name`, `type` | Add layer (types: `paintlayer`, `grouplayer`, `filterlayer`, `filllayer`) |
| `remove_layer` | `name` | Remove layer by name |
| `set_active_layer` | `name` | Set selected layer |
| `get_active_layer_info` | — | Get detailed info about the active layer |
| `set_layer_visibility` | `name`, `visible` | Show/hide layer |
| `set_layer_opacity` | `name`, `opacity` (0-255) | Set layer opacity |
| `duplicate_layer` | `name` | Duplicate a layer |
| `rename_layer` | `name`, `newName` | Rename a layer |
| `reorder_layer` | `name`, `index` | Move layer in stack (0 = bottom) |
| `merge_down` | `name` | Merge layer with the one below it |
| `merge_visible` | — | Merge all visible layers |
| `flatten_image` | — | Flatten all layers into one |
| `set_layer_blend_mode` | `name`, `blendMode` | Set blending mode |
| `list_blend_modes` | `filter` (optional) | List all available blend modes |
| `set_layer_locked` | `name`, `locked` | Lock or unlock a layer |
| `import_layer` | `path`, `name` | Import an image file as a new layer |

### Group operations (2)
| Command | Args | Description |
|---------|------|-------------|
| `create_group` | `name` | Create a group layer |
| `move_to_group` | `layer`, `group` | Move a layer into a group |

### Mask operations (6)
| Command | Args | Description |
|---------|------|-------------|
| `create_transparency_mask` | `layer`, `name` | Create a transparency mask (starts fully opaque) |
| `create_filter_mask` | `layer`, `filter`, `name`, `params` | Create a non-destructive filter mask |
| `set_mask_data` | `mask`, `x`, `y`, `width`, `height`, `data` | Set grayscale mask data (0=hidden, 255=visible) |
| `fill_mask` | `mask`, `value` | Fill entire mask with a value (0-255) |
| `toggle_mask` | `mask`, `enabled` | Enable or disable a mask |
| `remove_mask` | `mask` | Remove a mask |

### Selection operations (6)
| Command | Args | Description |
|---------|------|-------------|
| `select_rect` | `x`, `y`, `width`, `height` | Create rectangular selection |
| `select_ellipse` | `x`, `y`, `width`, `height` | Create elliptical selection |
| `select_all` | — | Select entire canvas |
| `deselect` | — | Clear selection |
| `invert_selection` | — | Invert current selection |
| `get_selection_bounds` | — | Get bounding box of current selection |

### Filter operations (3)
| Command | Args | Description |
|---------|------|-------------|
| `list_filters` | `filter` (optional) | List available Krita filters |
| `apply_filter` | `name`, `params` (optional dict) | Apply a filter to the active layer |
| `get_filter_config` | `name` | Get configurable parameters for a filter |

### Transform operations (4)
| Command | Args | Description |
|---------|------|-------------|
| `scale_layer` | `name`, `width`, `height` | Scale layer to new dimensions |
| `rotate_layer` | `name`, `angle` | Rotate layer (degrees, positive = clockwise) |
| `mirror_layer` | `name`, `axis` | Mirror layer ("horizontal" or "vertical") |
| `crop_layer` | `name`, `x`, `y`, `width`, `height` | Crop layer to rectangle |

### Drawing / color operations (12)
| Command | Args | Description |
|---------|------|-------------|
| `set_foreground_color` | `r`, `g`, `b`, `a` (0-255) | Set paint color |
| `set_background_color` | `r`, `g`, `b`, `a` (0-255) | Set background color |
| `sample_color` | `x`, `y` | Read RGBA color at a pixel coordinate |
| `set_brush_preset` | `name` | Set brush by exact preset name |
| `list_brush_presets` | `filter`, `limit` | List available brush presets |
| `set_brush_size` | `size` | Set brush diameter in pixels |
| `fill_layer` | `r`, `g`, `b`, `a` (0-255) | Fill active layer with solid color |
| `fill_selection` | `r`, `g`, `b`, `a` (0-255) | Fill current selection with a color |
| `set_pixel_data` | `x`, `y`, `width`, `height`, `pixels` | Set raw RGBA pixel data on active layer |
| `get_pixel_data` | `x`, `y`, `width`, `height` | Read RGBA pixel data from active layer (max 65536 px) |
| `paint_stroke` | `points` (list of [x,y] or [x,y,pressure]) | Paint a brush stroke on the active layer |
| `paint_rectangle` | `x`, `y`, `width`, `height`, `r`, `g`, `b`, `a`, `fill`, `thickness` | Draw filled or outlined rectangle via `node.paintRectangle()` |

### Edit operations (6)
| Command | Args | Description |
|---------|------|-------------|
| `copy` | — | Copy current selection to internal clipboard |
| `cut` | — | Cut current selection (copy + clear) |
| `paste_as_layer` | `name` | Paste clipboard as a new layer |
| `clear` | — | Delete content in selection (or whole layer) |
| `undo` | — | Undo last action |
| `redo` | — | Redo last undone action |

### Batch helpers (5)
These compute results entirely server-side to avoid the LLM issuing one MCP call per pixel.

| Command | Args | Description |
|---------|------|-------------|
| `draw_gradient` | `r1/g1/b1/a1`, `r2/g2/b2/a2`, `x`, `y`, `width`, `height`, `mode`, `angle` | Fill region with linear or radial gradient |
| `draw_ellipse_filled` | `x`, `y`, `width`, `height`, `r`, `g`, `b`, `a` | Draw filled ellipse via `node.paintEllipse()` |
| `draw_polygon_filled` | `points` (list of [x,y]), `r`, `g`, `b`, `a` | Draw filled polygon via `node.paintPolygon()` |
| `flood_fill` | `x`, `y`, `r`, `g`, `b`, `a`, `tolerance` | Bucket-fill connected region from seed point |
| `adjust_colors` | `brightness`, `contrast`, `hue_shift`, `x`, `y`, `width`, `height` | Adjust brightness/contrast/hue on a region |

### Compound operations (6)
These fold multiple common MCP round-trips into a single call.

| Command | Replaces | Args |
|---------|----------|------|
| `clear_rect` | `select_rect` → `clear` → `deselect` (3→1) | `x`, `y`, `width`, `height` |
| `add_filled_layer` | `add_layer` → `set_active_layer` → `fill_layer` (3→1) | `name`, `r`, `g`, `b`, `a` |
| `apply_filter_to_layer` | `set_active_layer` → `apply_filter` (2→1) | `layer`, `filter`, `params` |
| `paint_stroke_colored` | `set_foreground_color` → `set_brush_preset` → `set_brush_size` → `paint_stroke` (4→1) | `points`, `r`, `g`, `b`, `a`, `size`, `preset` |
| `export_flat` | `flatten_image` → `export_document` (2→1) | `path` |
| `scale_document` | `get_active_document_info` → compute → `resize_document` (3→1) | `factor` |

### Debug (2)
| Command | Args | Description |
|---------|------|-------------|
| `ping` | — | Connection check, returns Krita version |
| `list_actions` | `filter` | List all Krita action names (for debugging) |

## Key Development Notes

### Adding new commands

1. Add a `cmd_<name>` method to the `CommandHandler` class in `krita_plugin/krita_mcp_bridge/krita_mcp_bridge.py`
2. Add a corresponding `@mcp.tool()` function in `mcp_server/krita_mcp_server.py` that calls `send_command("<name>", {...})`
3. The command name in the MCP tool's `send_command` call must match the `cmd_` suffix exactly

### Krita API constraints

- All Krita API calls **must** run on the main (UI) thread — the `CommandHandler` runs on the main thread by design
- Pixel data in Krita uses **BGRA** byte order internally; the `set_pixel_data` command accepts **RGBA** and converts automatically
- `doc.refreshProjection()` must be called after modifying pixel data or layer properties for changes to appear
- Layer `opacity` is an integer 0–255
- The Krita Python module is `krita` (available only inside Krita's embedded Python)

### Port configuration

The TCP port `52152` is hardcoded as `DEFAULT_PORT` in both the plugin and MCP server. If you need to change it, update it in both files.

### Error handling

- If Krita is not running or the bridge is not started, the MCP server returns a descriptive error from `send_command()`
- Each TCP request opens a new connection, sends one command, reads one response, and closes — no persistent connections
- The plugin handles multiple concurrent TCP clients

## Aseprite Script

The `script/aseprite/batch_edit.lua` file is a standalone Lua script for Aseprite (not part of the MCP system). It provides a UI dialog for batch-editing unique cels across animation frames. Load it in Aseprite via File > Scripts.
