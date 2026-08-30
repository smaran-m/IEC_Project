# Development guide

This guide describes how to build, test, and extend Krita MCP Bridge.

## Repository layout

```text
krita-mcp-bridge/
|-- krita_plugin/
|   |-- krita_mcp_bridge.desktop
|   `-- krita_mcp_bridge/
|       |-- __init__.py
|       |-- chat_docker.py
|       |-- embedded_client.py
|       |-- krita_mcp_bridge.py
|       `-- tool_schemas.py
|-- mcp_server/
|   |-- krita_mcp_server.py
|   `-- requirements.txt
|-- tests/
|-- build_plugin_zip.py
|-- install_krita_plugin.py
`-- README.md
```

The plugin runs inside Krita. The external MCP server runs as a separate process and communicates with the plugin over TCP.

## Run the checks

Run the standard-library test suite from the repository root:

```bash
python -m unittest discover -s tests -v
```

The tests validate the shared tool catalog, command handlers, and plugin archive layout. They do not require Krita.

Compile the Python sources to detect syntax errors:

```bash
python -m compileall -q build_plugin_zip.py install_krita_plugin.py krita_plugin mcp_server tests
```

## Build the plugin archive

Run:

```bash
python build_plugin_zip.py
```

The command creates `krita_mcp_bridge.zip` in the repository root. The archive is a generated file and is excluded from Git.

To install the current source tree directly, run:

```bash
python install_krita_plugin.py
```

Restart Krita after installing or updating the plugin.

## Run the external MCP server

Install its dependency:

```bash
python -m pip install -r mcp_server/requirements.txt
```

Run the server through an MCP client. The server uses standard input and output for MCP messages. It connects to the Krita plugin at `127.0.0.1:52152`.

## TCP protocol

The bridge uses newline-delimited JSON over TCP. It accepts one command per connection.

Request:

```json
{"command":"get_active_document_info","args":{}}
```

Successful response:

```json
{"result":{"name":"example.kra","width":1920,"height":1080}}
```

Error response:

```json
{"result":{"error":"No active document"}}
```

The bridge binds to `127.0.0.1`. Do not change it to a public interface without adding authentication and transport security.

## Add a tool

1. Add a `cmd_<command>` method to `CommandHandler` in `krita_plugin/krita_mcp_bridge/krita_mcp_bridge.py`.
2. Add the public tool definition to `TOOL_DEFS` in `krita_plugin/krita_mcp_bridge/tool_schemas.py`.
3. Set `command` when the public tool name differs from the handler name.
4. Set `arg_map` when public argument names differ from TCP argument names.
5. Set `llm_visible` to `False` if the embedded model should not receive the tool definition.
6. Run the tests.
7. Test the command in Krita.

The external MCP server and embedded client both load `TOOL_DEFS`. Do not duplicate tool schemas in either client.

## Follow Krita threading requirements

Krita document and node operations must run on the Qt main thread. `TcpBridgeServer` receives requests and emits a queued signal. `CommandHandler` executes the requested operation on the main thread and returns the result.

Do not call the Krita document API directly from `ChatWorker` or a socket callback.

## Handle command results

Return JSON-compatible dictionaries from command handlers.

Use this shape for errors:

```python
return {"error": "Description of the failure"}
```

Do not raise exceptions for expected conditions such as a missing active document or layer. The dispatcher converts unexpected exceptions to error responses and writes a traceback to the Krita console.

## Prepare a release

1. Run the tests and syntax checks.
2. Build `krita_mcp_bridge.zip`.
3. Install the archive in a clean Krita profile.
4. Test the embedded chat and one external MCP client.
5. Create a version tag.
6. Attach the generated archive to the release.

Do not commit the generated ZIP file.
