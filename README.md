# Krita MCP Bridge

Krita MCP Bridge lets an AI assistant inspect and edit Krita documents through structured tools. It provides an embedded chat panel for direct use in Krita and a Model Context Protocol (MCP) server for external clients.

## Features

- Edit documents, layers, masks, selections, filters, and pixel data.
- Use an embedded Anthropic client without installing Python packages.
- Connect external MCP clients over standard input and output.
- Run all Krita API operations on the Qt main thread.
- Build a Krita-importable plugin archive with one command.
- Share one tool catalog between the embedded client and MCP server.

The tool catalog currently defines 82 tools. The embedded client exposes 81 tools because it excludes the raw `get_pixel_data` response from the model context. See [`tool_schemas.py`](krita_plugin/krita_mcp_bridge/tool_schemas.py) for the current definitions.

## Architecture

```mermaid
flowchart LR
    A[Embedded chat] -->|HTTPS| B[Anthropic API]
    A -->|TCP on 127.0.0.1:52152| C[Krita plugin]
    D[MCP client] -->|stdio| E[MCP server]
    E -->|TCP on 127.0.0.1:52152| C
    C -->|Qt main thread| F[Krita Python API]
```

The embedded client and external MCP server use the same TCP bridge, command handler, and tool definitions.

## Requirements

- Krita 5.x with Python plugin support
- Python 3.10 or later for build and external MCP server commands
- An Anthropic API key for the embedded chat

The embedded chat has no third-party Python dependencies. The external MCP server requires the MCP Python SDK.

## Install the embedded chat

1. Build the plugin archive from the repository root:

   ```bash
   python build_plugin_zip.py
   ```

   On systems where Python 3 uses a separate command, run `python3 build_plugin_zip.py`.

2. In Krita, open **Settings > Configure Krita > Python Plugin Manager** and enable **Python Plugin Importer**.
3. Restart Krita if you enabled the importer.
4. Open **Tools > Scripts > Import Python Plugin from File**.
5. Select `krita_mcp_bridge.zip` and enable the imported plugin.
6. Restart Krita.
7. Open a document, then open **Settings > Dockers > MCP Chat**.
8. Enter an Anthropic API key and select **Save**.

The plugin starts the local TCP bridge when Krita loads it. Use **Tools > Scripts > MCP Bridge: Start/Stop** to restart the bridge during development.

> [!IMPORTANT]
> The Save button stores the API key in Krita settings. See [Security](SECURITY.md) before using this option on a shared computer.

## Connect an external MCP client

1. Install the MCP server dependency:

   ```bash
   python -m pip install -r mcp_server/requirements.txt
   ```

2. Install and enable the Krita plugin as described above.
3. Configure the MCP client to run `mcp_server/krita_mcp_server.py` with Python.

Example configuration:

```json
{
  "mcpServers": {
    "krita": {
      "command": "python",
      "args": ["/absolute/path/to/mcp_server/krita_mcp_server.py"]
    }
  }
}
```

Keep Krita open while using the MCP server. The server returns a connection error if the plugin is not running.

## Develop the plugin

See [Development guide](docs/development.md) for the repository layout, test commands, TCP protocol, and process for adding tools.

## Platform notes

### macOS

Krita stores Python plugins in `~/Library/Application Support/krita/pykrita/` and settings in `~/Library/Preferences/kritarc`.

macOS might request permission when Krita first opens the local TCP socket. The bridge listens only on `127.0.0.1`.

### Windows

Krita normally stores Python plugins in `%APPDATA%\krita\pykrita\`.

### Linux

Krita normally stores Python plugins in `~/.local/share/krita/pykrita/`.

## Project status

The project is under active development. Back up important documents before using automated editing commands.

This project was originally developed for CS 6365, Introduction to Enterprise Computing, in Spring 2026.
