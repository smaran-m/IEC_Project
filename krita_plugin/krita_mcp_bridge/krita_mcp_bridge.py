"""
Krita MCP Bridge Plugin

A Krita plugin that runs a TCP server, accepting JSON commands from an
external MCP server. Commands are executed on the main thread via signals
to safely interact with the Krita API.
"""

import json
import traceback

from krita import Extension, Krita
from PyQt5.QtCore import QObject, QThread, pyqtSignal, pyqtSlot, QByteArray
from PyQt5.QtNetwork import QTcpServer, QHostAddress
from PyQt5.QtWidgets import QMessageBox


DEFAULT_PORT = 52152


class CommandHandler(QObject):
    """Handles executing commands on the main (UI) thread."""

    def execute(self, command, args):
        """Dispatch a command to the appropriate handler. Returns a result dict."""
        handler = getattr(self, f"cmd_{command}", None)
        if handler is None:
            return {"error": f"Unknown command: {command}"}
        try:
            return handler(args)
        except Exception as e:
            traceback.print_exc()
            return {"error": str(e)}

    # Document commands

    def cmd_get_active_document_info(self, args):
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        return {
            "name": doc.name(),
            "fileName": doc.fileName(),
            "width": doc.width(),
            "height": doc.height(),
            "colorDepth": doc.colorDepth(),
            "colorModel": doc.colorModel(),
            "resolution": doc.resolution(),
        }

    def cmd_create_document(self, args):
        app = Krita.instance()
        width = args.get("width", 1920)
        height = args.get("height", 1080)
        name = args.get("name", "Untitled")
        color_model = args.get("colorModel", "RGBA")
        color_depth = args.get("colorDepth", "U8")
        color_profile = args.get("colorProfile", "")
        dpi = args.get("dpi", 300.0)

        doc = app.createDocument(width, height, name, color_model, color_depth, color_profile, dpi)
        if doc is None:
            return {"error": "Failed to create document"}
        app.activeWindow().addView(doc)
        return {"name": doc.name(), "width": doc.width(), "height": doc.height()}

    def cmd_open_document(self, args):
        path = args.get("path")
        if not path:
            return {"error": "Missing 'path' argument"}
        app = Krita.instance()
        doc = app.openDocument(path)
        if doc is None:
            return {"error": f"Failed to open document: {path}"}
        app.activeWindow().addView(doc)
        return {"name": doc.name(), "fileName": doc.fileName(), "width": doc.width(), "height": doc.height()}

    def cmd_save_document(self, args):
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        path = args.get("path")
        if path:
            result = doc.saveAs(path)
        else:
            result = doc.save()
        return {"success": result}

    def cmd_export_document(self, args):
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        path = args.get("path")
        if not path:
            return {"error": "Missing 'path' argument"}
        result = doc.exportImage(path, {})
        return {"success": result, "path": path}

    def cmd_resize_document(self, args):
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        width = args.get("width", doc.width())
        height = args.get("height", doc.height())
        doc.resizeImage(0, 0, width, height)
        doc.refreshProjection()
        return {"width": doc.width(), "height": doc.height()}

    def cmd_close_document(self, args):
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        doc.close()
        return {"success": True}

    # Layer commands

    def cmd_list_layers(self, args):
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        root = doc.rootNode()
        return {"layers": self._describe_nodes(root.childNodes())}

    def _describe_nodes(self, nodes):
        result = []
        for node in nodes:
            info = {
                "name": node.name(),
                "type": node.type(),
                "visible": node.visible(),
                "opacity": node.opacity(),
                "locked": node.locked(),
                "bounds": {
                    "x": node.bounds().x(),
                    "y": node.bounds().y(),
                    "width": node.bounds().width(),
                    "height": node.bounds().height(),
                },
            }
            children = node.childNodes()
            if children:
                info["children"] = self._describe_nodes(children)
            result.append(info)
        return result

    def cmd_add_layer(self, args):
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        name = args.get("name", "New Layer")
        layer_type = args.get("type", "paintlayer")
        layer = doc.createNode(name, layer_type)
        root = doc.rootNode()
        root.addChildNode(layer, None)
        doc.refreshProjection()
        return {"name": layer.name(), "type": layer.type()}

    def cmd_remove_layer(self, args):
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        name = args.get("name")
        if not name:
            return {"error": "Missing 'name' argument"}
        node = self._find_node(doc.rootNode(), name)
        if node is None:
            return {"error": f"Layer not found: {name}"}
        node.remove()
        doc.refreshProjection()
        return {"removed": name}

    def cmd_set_active_layer(self, args):
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        name = args.get("name")
        if not name:
            return {"error": "Missing 'name' argument"}
        node = self._find_node(doc.rootNode(), name)
        if node is None:
            return {"error": f"Layer not found: {name}"}
        doc.setActiveNode(node)
        return {"activeLayer": node.name()}

    def cmd_set_layer_visibility(self, args):
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        name = args.get("name")
        visible = args.get("visible", True)
        if not name:
            return {"error": "Missing 'name' argument"}
        node = self._find_node(doc.rootNode(), name)
        if node is None:
            return {"error": f"Layer not found: {name}"}
        node.setVisible(visible)
        doc.refreshProjection()
        return {"name": node.name(), "visible": node.visible()}

    def cmd_set_layer_opacity(self, args):
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        name = args.get("name")
        opacity = args.get("opacity")
        if not name:
            return {"error": "Missing 'name' argument"}
        if opacity is None:
            return {"error": "Missing 'opacity' argument"}
        node = self._find_node(doc.rootNode(), name)
        if node is None:
            return {"error": f"Layer not found: {name}"}
        node.setOpacity(int(opacity))
        doc.refreshProjection()
        return {"name": node.name(), "opacity": node.opacity()}

    def cmd_duplicate_layer(self, args):
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        name = args.get("name")
        if not name:
            return {"error": "Missing 'name' argument"}
        node = self._find_node(doc.rootNode(), name)
        if node is None:
            return {"error": f"Layer not found: {name}"}
        clone = node.duplicate()
        parent = node.parentNode()
        parent.addChildNode(clone, node)
        doc.refreshProjection()
        return {"name": clone.name(), "type": clone.type()}

    def _find_node(self, root, name):
        for child in root.childNodes():
            if child.name() == name:
                return child
            found = self._find_node(child, name)
            if found:
                return found
        return None

    # Annotation / Drawing commands

    def cmd_set_foreground_color(self, args):
        app = Krita.instance()
        view = app.activeWindow().activeView()
        if view is None:
            return {"error": "No active view"}
        from krita import ManagedColor
        doc = app.activeDocument()
        color = ManagedColor(doc.colorModel(), doc.colorDepth(), doc.colorProfile())
        r = args.get("r", 0) / 255.0
        g = args.get("g", 0) / 255.0
        b = args.get("b", 0) / 255.0
        a = args.get("a", 255) / 255.0
        color.setComponents([b, g, r, a])
        view.setForeGroundColor(color)
        return {"r": args.get("r", 0), "g": args.get("g", 0), "b": args.get("b", 0), "a": args.get("a", 255)}

    def cmd_set_brush_preset(self, args):
        app = Krita.instance()
        preset_name = args.get("name")
        if not preset_name:
            return {"error": "Missing 'name' argument"}
        presets = app.resources("preset")
        if preset_name not in presets:
            available = list(presets.keys())[:20]
            return {"error": f"Preset not found: {preset_name}", "available_sample": available}
        view = app.activeWindow().activeView()
        view.setCurrentBrushPreset(presets[preset_name])
        return {"preset": preset_name}

    def cmd_list_brush_presets(self, args):
        app = Krita.instance()
        presets = app.resources("preset")
        names = sorted(presets.keys())
        filter_str = args.get("filter", "").lower()
        if filter_str:
            names = [n for n in names if filter_str in n.lower()]
        limit = args.get("limit", 50)
        return {"presets": names[:limit], "total": len(names)}

    def cmd_set_brush_size(self, args):
        app = Krita.instance()
        view = app.activeWindow().activeView()
        if view is None:
            return {"error": "No active view"}
        size = args.get("size")
        if size is None:
            return {"error": "Missing 'size' argument"}
        view.setBrushSize(float(size))
        return {"size": view.brushSize()}

    def cmd_fill_layer(self, args):
        """Fill the entire active layer with the current foreground color using pixel data."""
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        node = doc.activeNode()
        if node is None:
            return {"error": "No active layer"}
        r = args.get("r", 0)
        g = args.get("g", 0)
        b = args.get("b", 0)
        a = args.get("a", 255)
        w = doc.width()
        h = doc.height()
        pixel = bytes([b, g, r, a])
        data = pixel * (w * h)
        node.setPixelData(QByteArray(data), 0, 0, w, h)
        doc.refreshProjection()
        return {"filled": True, "color": {"r": r, "g": g, "b": b, "a": a}}

    def cmd_set_pixel_data(self, args):
        """Set pixel data for a rectangular region on the active layer.
        Expects 'x', 'y', 'width', 'height', and 'pixels' (flat list of [r,g,b,a,...])."""
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        node = doc.activeNode()
        if node is None:
            return {"error": "No active layer"}
        x = args.get("x", 0)
        y = args.get("y", 0)
        w = args.get("width", 1)
        h = args.get("height", 1)
        pixels = args.get("pixels", [])
        expected = w * h * 4
        if len(pixels) != expected:
            return {"error": f"Expected {expected} values (RGBA), got {len(pixels)}"}
        #  Convert from RGBA input to BGRA for Krita
        bgra = bytearray(len(pixels))
        for i in range(0, len(pixels), 4):
            bgra[i] = pixels[i + 2]      #  B
            bgra[i + 1] = pixels[i + 1]  #  G
            bgra[i + 2] = pixels[i]      #  R
            bgra[i + 3] = pixels[i + 3]  #  A
        node.setPixelData(QByteArray(bytes(bgra)), x, y, w, h)
        doc.refreshProjection()
        return {"success": True, "region": {"x": x, "y": y, "width": w, "height": h}}

    # Misc command

    def cmd_ping(self, args):
        return {"pong": True, "version": Krita.instance().version()}

    def cmd_list_documents(self, args):
        app = Krita.instance()
        docs = app.documents()
        return {"documents": [{"name": d.name(), "fileName": d.fileName(), "width": d.width(), "height": d.height()} for d in docs]}

    def cmd_set_active_document(self, args):
        app = Krita.instance()
        name = args.get("name")
        filename = args.get("fileName")
        if not name and not filename:
            return {"error": "Provide 'name' or 'fileName'"}
        for doc in app.documents():
            if (name and doc.name() == name) or (filename and doc.fileName() == filename):
                app.activeWindow().addView(doc)
                return {"activeDocument": doc.name()}
        return {"error": "Document not found"}


class TcpBridgeServer(QObject):
    """TCP server that listens for JSON commands and dispatches them."""

    command_received = pyqtSignal(object, str)  #   (socket, json_string)

    def __init__(self, handler, port=DEFAULT_PORT, parent=None):
        super().__init__(parent)
        self.handler = handler
        self.port = port
        self.server = QTcpServer(self)
        self.connections = []
        self.buffers = {}

    def start(self):
        if self.server.listen(QHostAddress.LocalHost, self.port):
            print(f"[MCP Bridge] Listening on localhost:{self.port}")
            self.server.newConnection.connect(self._on_new_connection)
            return True
        else:
            print(f"[MCP Bridge] Failed to listen on port {self.port}: {self.server.errorString()}")
            return False

    def stop(self):
        for conn in self.connections:
            conn.close()
        self.connections.clear()
        self.buffers.clear()
        self.server.close()
        print("[MCP Bridge] Server stopped")

    def _on_new_connection(self):
        while self.server.hasPendingConnections():
            socket = self.server.nextPendingConnection()
            self.connections.append(socket)
            self.buffers[socket] = b""
            socket.readyRead.connect(lambda s=socket: self._on_data_ready(s))
            socket.disconnected.connect(lambda s=socket: self._on_disconnected(s))
            print(f"[MCP Bridge] Client connected")

    def _on_data_ready(self, socket):
        data = socket.readAll().data()
        self.buffers[socket] = self.buffers.get(socket, b"") + data

        # Process complete messages (newline-delimited JSON)
        while b"\n" in self.buffers[socket]:
            line, self.buffers[socket] = self.buffers[socket].split(b"\n", 1)
            line = line.strip()
            if not line:
                continue
            try:
                request = json.loads(line.decode("utf-8"))
                command = request.get("command", "")
                args = request.get("args", {})
                request_id = request.get("id")

                result = self.handler.execute(command, args)

                response = {"result": result}
                if request_id is not None:
                    response["id"] = request_id

                response_bytes = json.dumps(response).encode("utf-8") + b"\n"
                socket.write(QByteArray(response_bytes))
                socket.flush()
            except json.JSONDecodeError as e:
                err = json.dumps({"error": f"Invalid JSON: {e}"}).encode("utf-8") + b"\n"
                socket.write(QByteArray(err))
                socket.flush()
            except Exception as e:
                traceback.print_exc()
                err = json.dumps({"error": str(e)}).encode("utf-8") + b"\n"
                socket.write(QByteArray(err))
                socket.flush()

    def _on_disconnected(self, socket):
        if socket in self.connections:
            self.connections.remove(socket)
        if socket in self.buffers:
            del self.buffers[socket]
        print(f"[MCP Bridge] Client disconnected")


class KritaMCPBridge(Extension):
    """Main Krita extension class for the MCP Bridge."""

    def __init__(self, parent):
        super().__init__(parent)
        self.tcp_server = None
        self.handler = None

    def setup(self):
        pass

    def createActions(self, window):
        action = window.createAction("mcp_bridge_toggle", "MCP Bridge: Start/Stop", "tools/scripts")
        action.triggered.connect(self._toggle_server)

    def _toggle_server(self):
        window = Krita.instance().activeWindow()
        qwin = window.qwindow() if window else None

        if self.tcp_server is not None:
            self.tcp_server.stop()
            self.tcp_server = None
            self.handler = None
            print("[MCP Bridge] Server stopped by user")
            QMessageBox.information(qwin, "MCP Bridge", "MCP Bridge server stopped.")
        else:
            self.handler = CommandHandler()
            self.tcp_server = TcpBridgeServer(self.handler, DEFAULT_PORT)
            if self.tcp_server.start():
                QMessageBox.information(qwin, "MCP Bridge", f"MCP Bridge server started on port {DEFAULT_PORT}.")
            else:
                error = self.tcp_server.server.errorString()
                QMessageBox.critical(qwin, "MCP Bridge", f"Failed to start server on port {DEFAULT_PORT}:\n{error}")
                self.tcp_server = None
                self.handler = None


#  Register the extension
Krita.instance().addExtension(KritaMCPBridge(Krita.instance()))
