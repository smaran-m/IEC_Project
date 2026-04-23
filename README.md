# IEC Project
## Graphics Editing MCP
This is a project for CS 6365 Spring 2026, Intro to Enterprise Computing.

The goal of this project is to create an MCP server for graphics editing software like Krita and Aseprite in order to allow people to describe changes in natural language, and have them executed by an LLM via an MCP server.

In the folder scripts/aseprite there is a lua script that can be loaded into Aseprite to make batch edits to multiple similar cels at once, serving as a demonstration for scripting one of these softwares.

## Krita MCP Bridge

### Two ways to use it

1. **In-Krita chat (no terminal, no Claude Code).** Drop a zip into Krita, open the **MCP Chat** docker, paste an Anthropic API key, type what you want. Claude drives Krita directly from inside the application.
2. **External Claude Code / Claude Desktop.** The same plugin also runs a TCP server on `localhost:52152`; point the existing `mcp_server/krita_mcp_server.py` at it as an MCP stdio server. Both paths run off the same 80 tool definitions in [krita_plugin/krita_mcp_bridge/tool_schemas.py](krita_plugin/krita_mcp_bridge/tool_schemas.py).

### Architecture

```
┌─ In-Krita chat ──────────────────┐
│ ChatDocker (UI thread)           │
│   ↕ Qt signals                   │
│ ChatWorker (QThread)             │
│   │ urllib → api.anthropic.com   │
│   │ socket → 127.0.0.1:52152 ────┼──┐
└──────────────────────────────────┘  │
                                      ▼
                              ┌─ Krita plugin ─────┐
                              │ TcpBridgeServer    │
                              │ ↓ main thread       │
                              │ CommandHandler     │
                              │ ↓                   │
                              │ Krita Python API   │
                              └────────────────────┘
                                      ▲
┌─ External MCP client ────────────┐  │
│ Claude Code / Claude Desktop     │  │
│   ↕ stdio                        │  │
│ mcp_server/krita_mcp_server.py ──┼──┘
└──────────────────────────────────┘
```

Both entry points end up at the same TCP bridge and the same `CommandHandler`.

---

## Simple install (non-technical users)

Works on Windows, macOS, and Linux. Requires Krita 5.x and Python 3 (only used once, to build the zip — no `pip install` needed).

1. Build the plugin zip from the repo root:
   ```bash
   python build_plugin_zip.py       # Windows
   python3 build_plugin_zip.py      # macOS / Linux
   ```
   This writes `krita_mcp_bridge.zip` (~28 KB, pure Python, zero external dependencies).
2. In Krita, make sure the bundled **Python Plugin Importer** is enabled: Settings > Configure Krita > Python Plugin Manager > tick **Python Plugin Importer**. Restart Krita if you just enabled it. (It ships enabled by default in Krita 5.2+.)
3. **Tools > Scripts > Import Python Plugin from File…** → pick `krita_mcp_bridge.zip` → accept the prompt to enable.
4. Restart Krita.
5. Open a document (File > New, any size — the Dockers submenu is greyed out when no document is open).
6. **Settings > Dockers > MCP Chat** to show the chat panel.
7. Paste an Anthropic API key, click **Save** (stored in Krita's settings and persisted across restarts).
8. Type a prompt and hit **Enter** to send. Shift+Enter inserts a newline.

### macOS-specific notes

- **Installing Krita:** download the DMG from [krita.org](https://krita.org/en/download/) or `brew install --cask krita`. First launch may require right-click → Open to bypass Gatekeeper for unsigned builds.
- **Resource paths (for reference, not needed for the zip install):** Krita on macOS stores its Python plugins in `~/Library/Application Support/krita/pykrita/` and settings in `~/Library/Preferences/kritarc`.
- **Shortcut conflict:** Krita's default shortcut for "Add Shape Layer" on macOS is Cmd+Shift+Enter, which the docker's prompt field doesn't intercept — Enter alone sends, Shift+Enter inserts a newline, and Cmd/Ctrl modifiers fall through to Krita.
- **First run opens a TCP socket** on `127.0.0.1:52152`. macOS may prompt about accepting incoming connections — allow it. The socket is local-only; nothing is exposed to the network.

That's it. No `pip`, no `python install_krita_plugin.py`, no Claude Code config file, no second terminal.

The TCP bridge auto-starts when Krita loads the plugin, so you don't need to toggle **Tools > Scripts > MCP Bridge: Start/Stop** yourself. The menu item is still there for debugging — click it to stop/start the server manually.

---

## Advanced install (Claude Code / Claude Desktop)

If you already use Claude Code or Claude Desktop and want the same 80 tools surfaced there, keep using the external MCP server.

### 1. Install the Krita plugin

Either use the zip flow above, **or** the legacy copy-into-pykrita installer:
```bash
python install_krita_plugin.py
```
Then in Krita: Settings > Configure Krita > Python Plugin Manager > enable **MCP Bridge** > restart. The bridge auto-starts once enabled.

### 2. Install MCP server dependencies

```bash
pip install -r mcp_server/requirements.txt
```

### 3. Configure your MCP client

**Claude Code:**
```bash
claude mcp add krita -- python path/to/mcp_server/krita_mcp_server.py
```

Or add manually to `.claude/settings.json`:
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

Restart Claude Code (or reload the VS Code window). Verify with `/mcp`.

**Claude Desktop:**

Add the same block to `claude_desktop_config.json` (found in `%APPDATA%/Claude/` on Windows or `~/Library/Application Support/Claude/` on macOS).

---

## Available Tools (80 total)

All tools below are exposed identically by both the in-Krita docker and the external MCP server. Source of truth: [krita_plugin/krita_mcp_bridge/tool_schemas.py](krita_plugin/krita_mcp_bridge/tool_schemas.py).

| Category | Tools |
|----------|-------|
| Documents (12) | `ping`, `get_active_document_info`, `create_document`, `open_document`, `save_document`, `export_document`, `close_document`, `resize_document`, `resize_canvas`, `crop_document`, `list_documents`, `set_active_document` |
| Layers (17) | `list_layers`, `add_layer`, `remove_layer`, `set_active_layer`, `get_active_layer_info`, `set_layer_visibility`, `set_layer_opacity`, `duplicate_layer`, `rename_layer`, `reorder_layer`, `merge_layer_down`, `merge_visible`, `flatten_image`, `set_layer_blend_mode`, `list_blend_modes`, `set_layer_locked`, `import_layer` |
| Groups (2) | `create_group`, `move_to_group` |
| Masks (6) | `create_transparency_mask`, `create_filter_mask`, `set_mask_data`, `fill_mask`, `toggle_mask`, `remove_mask` |
| Selections (6) | `select_rect`, `select_ellipse`, `select_all`, `deselect`, `invert_selection`, `get_selection_bounds` |
| Filters (3) | `list_filters`, `apply_filter`, `get_filter_config` |
| Transform (4) | `scale_layer`, `rotate_layer`, `mirror_layer`, `crop_layer` |
| Drawing (12) | `set_foreground_color`, `set_background_color`, `set_brush_preset`, `list_brush_presets`, `set_brush_size`, `fill_layer`, `fill_selection`, `set_pixel_data`, `get_pixel_data`, `paint_stroke`, `paint_rectangle`, `sample_color` |
| Edit (6) | `copy`, `cut`, `paste_as_layer`, `clear`, `undo`, `redo` |
| Batch helpers (5) | `draw_gradient`, `draw_ellipse_filled`, `draw_polygon_filled`, `flood_fill`, `adjust_colors` |
| Compound (6) | `clear_rect`, `add_filled_layer`, `apply_filter_to_layer`, `paint_stroke_colored`, `export_flat`, `scale_document` |
| Debug (1) | `list_actions` |
