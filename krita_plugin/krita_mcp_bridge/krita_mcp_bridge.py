"""
Krita MCP Bridge Plugin

A Krita plugin that runs a TCP server, accepting JSON commands from an
external MCP server. Commands are executed on the main thread via signals
to safely interact with the Krita API.
"""

import json
import traceback

from krita import Extension, Krita
from PyQt5.QtCore import QObject, QThread, pyqtSignal, pyqtSlot, QByteArray, QPointF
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
        # Krita's node.duplicate() preserves the name, which breaks any
        # later lookup by name. Give the clone a unique suffix so callers
        # can refer to the original and the copy unambiguously.
        new_name = args.get("new_name") or f"{name} Copy"
        i = 2
        while self._find_node(doc.rootNode(), new_name) is not None:
            new_name = f"{name} Copy {i}"
            i += 1
        clone.setName(new_name)
        parent = node.parentNode()
        parent.addChildNode(clone, node)
        doc.refreshProjection()
        return {"name": clone.name(), "original": name, "type": clone.type()}

    def cmd_rename_layer(self, args):
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        name = args.get("name")
        new_name = args.get("newName")
        if not name or not new_name:
            return {"error": "Missing 'name' or 'newName' argument"}
        node = self._find_node(doc.rootNode(), name)
        if node is None:
            return {"error": f"Layer not found: {name}"}
        node.setName(new_name)
        return {"oldName": name, "newName": node.name()}

    def cmd_reorder_layer(self, args):
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        name = args.get("name")
        index = args.get("index")
        if not name:
            return {"error": "Missing 'name' argument"}
        if index is None:
            return {"error": "Missing 'index' argument"}
        node = self._find_node(doc.rootNode(), name)
        if node is None:
            return {"error": f"Layer not found: {name}"}
        parent = node.parentNode()
        siblings = parent.childNodes()
        index = max(0, min(int(index), len(siblings) - 1))
        parent.removeChildNode(node)
        if index == 0:
            parent.addChildNode(node, None)
        else:
            current_children = parent.childNodes()
            ref_index = min(index - 1, len(current_children) - 1)
            parent.addChildNode(node, current_children[ref_index])
        doc.refreshProjection()
        return {"name": node.name(), "index": index}

    def cmd_merge_down(self, args):
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        name = args.get("name")
        if not name:
            return {"error": "Missing 'name' argument"}
        node = self._find_node(doc.rootNode(), name)
        if node is None:
            return {"error": f"Layer not found: {name}"}
        merged = node.mergeDown()
        doc.refreshProjection()
        if merged:
            return {"mergedLayer": merged.name()}
        return {"error": "Merge failed — no layer below or incompatible types"}

    def cmd_flatten_image(self, args):
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        # Krita's API is doc.flatten(), not flattenImage() — Document.h in
        # Krita 5.2.9 exposes only flatten(). Flattens every layer in the
        # image regardless of visibility.
        doc.flatten()
        doc.refreshProjection()
        return {"success": True}

    def cmd_set_layer_blend_mode(self, args):
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        name = args.get("name")
        blend_mode = args.get("blendMode")
        if not name:
            return {"error": "Missing 'name' argument"}
        if not blend_mode:
            return {"error": "Missing 'blendMode' argument"}
        node = self._find_node(doc.rootNode(), name)
        if node is None:
            return {"error": f"Layer not found: {name}"}
        node.setBlendingMode(blend_mode)
        doc.refreshProjection()
        return {"name": node.name(), "blendMode": node.blendingMode()}

    def cmd_set_layer_locked(self, args):
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        name = args.get("name")
        locked = args.get("locked", True)
        if not name:
            return {"error": "Missing 'name' argument"}
        node = self._find_node(doc.rootNode(), name)
        if node is None:
            return {"error": f"Layer not found: {name}"}
        node.setLocked(locked)
        return {"name": node.name(), "locked": node.locked()}

    def _find_node(self, root, name):
        for child in root.childNodes():
            if child.name() == name:
                return child
            found = self._find_node(child, name)
            if found:
                return found
        return None

    # ── Selection commands ─────────────────────────────────────────────

    def cmd_select_rect(self, args):
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        from krita import Selection
        x = args.get("x", 0)
        y = args.get("y", 0)
        w = args.get("width", doc.width())
        h = args.get("height", doc.height())
        sel = Selection()
        sel.select(x, y, w, h, 255)
        doc.setSelection(sel)
        doc.refreshProjection()
        return {"selection": "rect", "x": x, "y": y, "width": w, "height": h}

    def cmd_select_ellipse(self, args):
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        from krita import Selection
        x = args.get("x", 0)
        y = args.get("y", 0)
        w = args.get("width", doc.width())
        h = args.get("height", doc.height())
        sel = Selection()
        sel.select(x, y, w, h, 255)
        # Intersect with an elliptical mask using pixel data
        import math
        cx = w / 2.0
        cy = h / 2.0
        mask = bytearray(w * h)
        for py in range(h):
            for px in range(w):
                dx = (px - cx + 0.5) / cx
                dy = (py - cy + 0.5) / cy
                if dx * dx + dy * dy <= 1.0:
                    mask[py * w + px] = 255
        sel.setPixelData(QByteArray(bytes(mask)), x, y, w, h)
        doc.setSelection(sel)
        doc.refreshProjection()
        return {"selection": "ellipse", "x": x, "y": y, "width": w, "height": h}

    def cmd_select_all(self, args):
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        from krita import Selection
        sel = Selection()
        sel.select(0, 0, doc.width(), doc.height(), 255)
        doc.setSelection(sel)
        return {"selection": "all", "width": doc.width(), "height": doc.height()}

    def cmd_deselect(self, args):
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        doc.setSelection(None)
        doc.refreshProjection()
        return {"selection": None}

    def cmd_invert_selection(self, args):
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        sel = doc.selection()
        if sel is None:
            return {"error": "No active selection"}
        sel.invert()
        doc.setSelection(sel)
        doc.refreshProjection()
        return {"inverted": True}

    def cmd_get_selection_bounds(self, args):
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        sel = doc.selection()
        if sel is None:
            return {"hasSelection": False}
        return {
            "hasSelection": True,
            "x": sel.x(), "y": sel.y(),
            "width": sel.width(), "height": sel.height(),
        }

    # ── Filter commands ────────────────────────────────────────────────

    def cmd_list_filters(self, args):
        app = Krita.instance()
        filters = app.filters()
        filter_str = args.get("filter", "").lower()
        if filter_str:
            filters = [f for f in filters if filter_str in f.lower()]
        return {"filters": filters, "total": len(filters)}

    def cmd_apply_filter(self, args):
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        filter_name = args.get("name")
        if not filter_name:
            return {"error": "Missing 'name' argument"}
        app = Krita.instance()
        f = app.filter(filter_name)
        if f is None:
            return {"error": f"Filter not found: {filter_name}"}
        config = f.configuration()
        params = args.get("params", {})
        if config and params:
            for key, value in params.items():
                config.setProperty(key, value)
            f.setConfiguration(config)
        node = doc.activeNode()
        if node is None:
            return {"error": "No active layer"}
        sel = doc.selection()
        f.apply(node, 0, 0, doc.width(), doc.height())
        doc.refreshProjection()
        return {"filter": filter_name, "applied": True}

    def cmd_get_filter_config(self, args):
        filter_name = args.get("name")
        if not filter_name:
            return {"error": "Missing 'name' argument"}
        app = Krita.instance()
        f = app.filter(filter_name)
        if f is None:
            return {"error": f"Filter not found: {filter_name}"}
        config = f.configuration()
        if config is None:
            return {"filter": filter_name, "properties": {}}
        props = {}
        for prop_name in config.properties():
            props[prop_name] = str(config.property(prop_name))
        return {"filter": filter_name, "properties": props}

    # ── Transform commands ─────────────────────────────────────────────

    def cmd_scale_layer(self, args):
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        name = args.get("name")
        width = args.get("width")
        height = args.get("height")
        if not name:
            return {"error": "Missing 'name' argument"}
        if width is None or height is None:
            return {"error": "Missing 'width' or 'height' argument"}
        node = self._find_node(doc.rootNode(), name)
        if node is None:
            return {"error": f"Layer not found: {name}"}
        node.scaleNode(QPointF(0, 0), int(width), int(height), "Bilinear")
        doc.refreshProjection()
        bounds = node.bounds()
        return {"name": node.name(), "width": bounds.width(), "height": bounds.height()}

    def cmd_rotate_layer(self, args):
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        name = args.get("name")
        angle = args.get("angle")
        if not name:
            return {"error": "Missing 'name' argument"}
        if angle is None:
            return {"error": "Missing 'angle' argument (degrees)"}
        node = self._find_node(doc.rootNode(), name)
        if node is None:
            return {"error": f"Layer not found: {name}"}
        import math
        radians = math.radians(float(angle))
        node.rotateNode(radians)
        doc.refreshProjection()
        return {"name": node.name(), "angle": angle}

    def cmd_mirror_layer(self, args):
        """Mirror a layer horizontally or vertically."""
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        name = args.get("name")
        axis = args.get("axis", "horizontal")
        if not name:
            return {"error": "Missing 'name' argument"}
        node = self._find_node(doc.rootNode(), name)
        if node is None:
            return {"error": f"Layer not found: {name}"}
        # Use Krita action for mirroring
        doc.setActiveNode(node)
        app = Krita.instance()
        if axis == "horizontal":
            app.action("mirrorNodeX").trigger()
        else:
            app.action("mirrorNodeY").trigger()
        doc.refreshProjection()
        return {"name": node.name(), "axis": axis}

    def cmd_crop_layer(self, args):
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        name = args.get("name")
        x = args.get("x", 0)
        y = args.get("y", 0)
        w = args.get("width")
        h = args.get("height")
        if not name:
            return {"error": "Missing 'name' argument"}
        if w is None or h is None:
            return {"error": "Missing 'width' or 'height' argument"}
        node = self._find_node(doc.rootNode(), name)
        if node is None:
            return {"error": f"Layer not found: {name}"}
        node.cropNode(x, y, w, h)
        doc.refreshProjection()
        return {"name": node.name(), "x": x, "y": y, "width": w, "height": h}

    def cmd_resize_canvas(self, args):
        """Resize the document canvas with offset control."""
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        x_offset = args.get("xOffset", 0)
        y_offset = args.get("yOffset", 0)
        width = args.get("width", doc.width())
        height = args.get("height", doc.height())
        doc.resizeImage(x_offset, y_offset, width, height)
        doc.refreshProjection()
        return {"width": doc.width(), "height": doc.height()}

    # ── Drawing commands (expanded) ────────────────────────────────────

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

    def cmd_set_background_color(self, args):
        app = Krita.instance()
        view = app.activeWindow().activeView()
        if view is None:
            return {"error": "No active view"}
        from krita import ManagedColor
        doc = app.activeDocument()
        color = ManagedColor(doc.colorModel(), doc.colorDepth(), doc.colorProfile())
        r = args.get("r", 255) / 255.0
        g = args.get("g", 255) / 255.0
        b = args.get("b", 255) / 255.0
        a = args.get("a", 255) / 255.0
        color.setComponents([b, g, r, a])
        view.setBackGroundColor(color)
        return {"r": args.get("r", 255), "g": args.get("g", 255), "b": args.get("b", 255), "a": args.get("a", 255)}

    def cmd_get_pixel_data(self, args):
        """Read pixel data from a rectangular region of the active layer. Returns RGBA."""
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
        if w * h > 65536:
            return {"error": "Region too large (max 65536 pixels). Use smaller regions."}
        raw = node.pixelData(x, y, w, h)
        data = bytes(raw)
        # Convert BGRA to RGBA
        rgba = []
        for i in range(0, len(data), 4):
            if i + 3 < len(data):
                rgba.extend([data[i + 2], data[i + 1], data[i], data[i + 3]])
        return {"x": x, "y": y, "width": w, "height": h, "pixels": rgba}

    def cmd_paint_stroke(self, args):
        """Paint a brush stroke as a series of points on the active layer.
        Points should be a list of [x, y] or [x, y, pressure] arrays."""
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        node = doc.activeNode()
        if node is None:
            return {"error": "No active layer"}
        points = args.get("points", [])
        if not points:
            return {"error": "Missing 'points' argument"}
        from krita import InfoObject
        stroke_info = InfoObject()
        stroke_info.setProperty("paintColor", Krita.instance().activeWindow().activeView().foreGroundColor().colorForCanvas(doc))
        # Build point list
        stroke_points = []
        for pt in points:
            if len(pt) >= 3:
                stroke_points.append({"x": float(pt[0]), "y": float(pt[1]), "pressure": float(pt[2])})
            elif len(pt) >= 2:
                stroke_points.append({"x": float(pt[0]), "y": float(pt[1]), "pressure": 1.0})
        # Use paintLine for pairs of points
        if len(stroke_points) >= 2:
            for i in range(len(stroke_points) - 1):
                p1 = stroke_points[i]
                p2 = stroke_points[i + 1]
                node.paintLine(
                    QPointF(p1["x"], p1["y"]),
                    QPointF(p2["x"], p2["y"]),
                    p1["pressure"],
                    p2["pressure"],
                    "default"
                )
        elif len(stroke_points) == 1:
            p = stroke_points[0]
            node.paintLine(
                QPointF(p["x"], p["y"]),
                QPointF(p["x"], p["y"]),
                p["pressure"],
                p["pressure"],
                "default"
            )
        doc.refreshProjection()
        return {"pointCount": len(stroke_points)}

    def cmd_paint_rectangle(self, args):
        """Draw a filled or outlined rectangle on the active layer."""
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        node = doc.activeNode()
        if node is None:
            return {"error": "No active layer"}
        x = args.get("x", 0)
        y = args.get("y", 0)
        w = args.get("width", 100)
        h = args.get("height", 100)
        r = args.get("r", 0)
        g = args.get("g", 0)
        b = args.get("b", 0)
        a = args.get("a", 255)
        fill = args.get("fill", True)

        from krita import ManagedColor
        color = ManagedColor(doc.colorModel(), doc.colorDepth(), doc.colorProfile())
        color.setComponents([b / 255.0, g / 255.0, r / 255.0, a / 255.0])
        Krita.instance().activeWindow().activeView().setForeGroundColor(color)

        if fill:
            pixel = bytes([b, g, r, a])
            node.setPixelData(QByteArray(pixel * (w * h)), x, y, w, h)
        else:
            node.paintRectangle(QPointF(x, y), QPointF(x + w, y + h), 0.0, False, {})
        doc.refreshProjection()
        return {"x": x, "y": y, "width": w, "height": h, "fill": fill}

    # ── Batch helpers ─────────────────────────────────────────────────

    def cmd_draw_gradient(self, args):
        """Fill a rectangular region with a linear or radial gradient between two colors.
        Avoids per-pixel MCP calls by computing the entire gradient server-side.

        Args: x, y, width, height, r1/g1/b1/a1 (start color), r2/g2/b2/a2 (end color),
              mode ('linear' or 'radial'), angle (degrees, for linear, default 0 = left→right)
        """
        import math
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        node = doc.activeNode()
        if node is None:
            return {"error": "No active layer"}

        x = args.get("x", 0)
        y = args.get("y", 0)
        w = args.get("width") or doc.width()
        h = args.get("height") or doc.height()
        r1, g1, b1, a1 = args.get("r1", 0), args.get("g1", 0), args.get("b1", 0), args.get("a1", 255)
        r2, g2, b2, a2 = args.get("r2", 255), args.get("g2", 255), args.get("b2", 255), args.get("a2", 255)
        mode = args.get("mode", "linear")
        angle = math.radians(args.get("angle", 0))

        data = bytearray(w * h * 4)
        for py in range(h):
            for px in range(w):
                if mode == "radial":
                    cx, cy = w / 2.0, h / 2.0
                    dist = math.sqrt(((px - cx) / max(cx, 1)) ** 2 + ((py - cy) / max(cy, 1)) ** 2)
                    t = max(0.0, min(1.0, dist))
                else:
                    # Project pixel onto gradient direction vector
                    dx = math.cos(angle)
                    dy = math.sin(angle)
                    # Normalise: dot product of (px/w, py/h) with direction
                    t = max(0.0, min(1.0, (px / max(w - 1, 1)) * dx + (py / max(h - 1, 1)) * dy))

                idx = (py * w + px) * 4
                data[idx]     = int(b1 + (b2 - b1) * t)  # B
                data[idx + 1] = int(g1 + (g2 - g1) * t)  # G
                data[idx + 2] = int(r1 + (r2 - r1) * t)  # R
                data[idx + 3] = int(a1 + (a2 - a1) * t)  # A

        node.setPixelData(QByteArray(bytes(data)), x, y, w, h)
        doc.refreshProjection()
        return {"gradient": mode, "x": x, "y": y, "width": w, "height": h}

    def cmd_draw_ellipse_filled(self, args):
        """Draw a filled ellipse computed server-side via pixel data (single MCP call).

        Args: x, y (top-left of bounding box), width, height, r/g/b/a (fill color)
        """
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        node = doc.activeNode()
        if node is None:
            return {"error": "No active layer"}

        x = args.get("x", 0)
        y = args.get("y", 0)
        w = args.get("width", 100)
        h = args.get("height", 100)
        ri = args.get("r", 0)
        gi = args.get("g", 0)
        bi = args.get("b", 0)
        ai = args.get("a", 255)

        existing = node.pixelData(x, y, w, h)
        data = bytearray(existing)
        cx, cy = w / 2.0, h / 2.0

        for py in range(h):
            for px in range(w):
                dx = (px - cx + 0.5) / cx
                dy = (py - cy + 0.5) / cy
                if dx * dx + dy * dy <= 1.0:
                    i = (py * w + px) * 4
                    data[i], data[i+1], data[i+2], data[i+3] = bi, gi, ri, ai

        node.setPixelData(QByteArray(bytes(data)), x, y, w, h)
        doc.refreshProjection()
        return {"ellipse": True, "x": x, "y": y, "width": w, "height": h}

    def cmd_draw_polygon_filled(self, args):
        """Draw a filled polygon computed server-side via scan-line fill (single MCP call).

        Args: points (list of [x,y] pairs), r/g/b/a (fill color)
        """
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        node = doc.activeNode()
        if node is None:
            return {"error": "No active layer"}

        points = args.get("points", [])
        if len(points) < 3:
            return {"error": "Need at least 3 points"}
        ri = args.get("r", 0)
        gi = args.get("g", 0)
        bi = args.get("b", 0)
        ai = args.get("a", 255)

        doc_w, doc_h = doc.width(), doc.height()
        min_x = max(0, int(min(p[0] for p in points)))
        max_x = min(doc_w - 1, int(max(p[0] for p in points)))
        min_y = max(0, int(min(p[1] for p in points)))
        max_y = min(doc_h - 1, int(max(p[1] for p in points)))
        w, h = max_x - min_x + 1, max_y - min_y + 1

        existing = node.pixelData(min_x, min_y, w, h)
        data = bytearray(existing)
        n = len(points)

        for py in range(h):
            scan_y = min_y + py + 0.5
            xs = []
            for k in range(n):
                x1, y1 = points[k]
                x2, y2 = points[(k + 1) % n]
                if (y1 <= scan_y < y2) or (y2 <= scan_y < y1):
                    t = (scan_y - y1) / (y2 - y1)
                    xs.append(x1 + t * (x2 - x1))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                lx = max(0, int(xs[k]) - min_x)
                rx = min(w - 1, int(xs[k + 1]) - min_x)
                for px in range(lx, rx + 1):
                    i = (py * w + px) * 4
                    data[i], data[i+1], data[i+2], data[i+3] = bi, gi, ri, ai

        node.setPixelData(QByteArray(bytes(data)), min_x, min_y, w, h)
        doc.refreshProjection()
        return {"polygon": True, "pointCount": len(points)}

    def cmd_flood_fill(self, args):
        """Bucket-fill a connected region of similar color at a seed point.
        Avoids per-pixel MCP calls by performing the entire flood fill server-side.

        Args: x, y (seed point), r/g/b/a (fill color), tolerance (0-255, default 15)
        """
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        node = doc.activeNode()
        if node is None:
            return {"error": "No active layer"}

        seed_x = args.get("x", 0)
        seed_y = args.get("y", 0)
        fill_r = args.get("r", 0)
        fill_g = args.get("g", 0)
        fill_b = args.get("b", 0)
        fill_a = args.get("a", 255)
        tolerance = args.get("tolerance", 15)

        dw, dh = doc.width(), doc.height()
        raw = node.pixelData(0, 0, dw, dh)
        if raw is None:
            return {"error": "Could not read pixel data"}
        pixels = bytearray(raw)

        def idx(px, py): return (py * dw + px) * 4
        si = idx(seed_x, seed_y)
        target_b, target_g, target_r, target_a = pixels[si], pixels[si+1], pixels[si+2], pixels[si+3]

        # Don't fill if seed is already the fill color
        if (target_b, target_g, target_r, target_a) == (fill_b, fill_g, fill_r, fill_a):
            return {"filled": 0, "message": "Seed pixel already matches fill color"}

        def matches(px, py):
            i = idx(px, py)
            return (abs(pixels[i] - target_b) <= tolerance and
                    abs(pixels[i+1] - target_g) <= tolerance and
                    abs(pixels[i+2] - target_r) <= tolerance and
                    abs(pixels[i+3] - target_a) <= tolerance)

        # Iterative BFS flood fill
        visited = set()
        queue = [(seed_x, seed_y)]
        filled = 0
        while queue:
            cx, cy = queue.pop()
            if (cx, cy) in visited or not (0 <= cx < dw and 0 <= cy < dh):
                continue
            if not matches(cx, cy):
                continue
            visited.add((cx, cy))
            i = idx(cx, cy)
            pixels[i]   = fill_b
            pixels[i+1] = fill_g
            pixels[i+2] = fill_r
            pixels[i+3] = fill_a
            filled += 1
            queue.extend([(cx+1, cy), (cx-1, cy), (cx, cy+1), (cx, cy-1)])

        node.setPixelData(QByteArray(bytes(pixels)), 0, 0, dw, dh)
        doc.refreshProjection()
        return {"filled": filled, "seedX": seed_x, "seedY": seed_y}

    def cmd_adjust_colors(self, args):
        """Apply brightness, contrast, and/or hue-shift adjustments to a region server-side.
        Avoids iterative per-pixel MCP calls by processing the entire region in one command.

        Args: x, y, width, height (optional, defaults to full layer),
              brightness (-255 to 255), contrast (-255 to 255), hue_shift (0-360)
        """
        import colorsys
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        node = doc.activeNode()
        if node is None:
            return {"error": "No active layer"}

        x = args.get("x", 0)
        y = args.get("y", 0)
        w = args.get("width") or (doc.width() - x)
        h = args.get("height") or (doc.height() - y)
        brightness = args.get("brightness", 0)
        contrast = args.get("contrast", 0)
        hue_shift = args.get("hue_shift", 0) / 360.0

        raw = node.pixelData(x, y, w, h)
        if raw is None:
            return {"error": "Could not read pixel data"}
        pixels = bytearray(raw)

        # Contrast factor
        factor = (259 * (contrast + 255)) / (255 * (259 - contrast)) if contrast != 0 else 1.0

        for i in range(0, len(pixels), 4):
            b, g, r, a = pixels[i], pixels[i+1], pixels[i+2], pixels[i+3]

            # Brightness
            r = max(0, min(255, r + brightness))
            g = max(0, min(255, g + brightness))
            b = max(0, min(255, b + brightness))

            # Contrast
            if contrast != 0:
                r = max(0, min(255, int(factor * (r - 128) + 128)))
                g = max(0, min(255, int(factor * (g - 128) + 128)))
                b = max(0, min(255, int(factor * (b - 128) + 128)))

            # Hue shift
            if hue_shift != 0:
                h_val, s, v = colorsys.rgb_to_hsv(r/255, g/255, b/255)
                h_val = (h_val + hue_shift) % 1.0
                r2, g2, b2 = colorsys.hsv_to_rgb(h_val, s, v)
                r, g, b = int(r2*255), int(g2*255), int(b2*255)

            pixels[i], pixels[i+1], pixels[i+2] = b, g, r

        node.setPixelData(QByteArray(bytes(pixels)), x, y, w, h)
        doc.refreshProjection()
        return {"adjusted": True, "region": {"x": x, "y": y, "width": w, "height": h}}

    # ── Compound / convenience commands ───────────────────────────────
    # Each folds multiple common MCP round-trips into a single call.

    def cmd_clear_rect(self, args):
        """Clear (make transparent) a rectangular region on the active layer.
        Replaces the 3-call pattern: select_rect → clear → deselect."""
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        node = doc.activeNode()
        if node is None:
            return {"error": "No active layer"}
        x = args.get("x", 0)
        y = args.get("y", 0)
        w = args.get("width")
        h = args.get("height")
        if w is None or h is None:
            return {"error": "Missing 'width' or 'height'"}
        transparent = bytes([0, 0, 0, 0]) * (w * h)
        node.setPixelData(QByteArray(transparent), x, y, w, h)
        doc.refreshProjection()
        return {"cleared": True, "region": {"x": x, "y": y, "width": w, "height": h}}

    def cmd_add_filled_layer(self, args):
        """Create a new layer and fill it with a solid color in one call.
        Replaces the 3-call pattern: add_layer → set_active_layer → fill_layer."""
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        name = args.get("name", "New Layer")
        r = args.get("r", 0)
        g = args.get("g", 0)
        b = args.get("b", 0)
        a = args.get("a", 255)
        layer = doc.createNode(name, "paintlayer")
        doc.rootNode().addChildNode(layer, None)
        w, h = doc.width(), doc.height()
        pixel = bytes([b, g, r, a])
        layer.setPixelData(QByteArray(pixel * (w * h)), 0, 0, w, h)
        doc.setActiveNode(layer)
        doc.refreshProjection()
        return {"name": layer.name(), "type": layer.type(), "color": {"r": r, "g": g, "b": b, "a": a}}

    def cmd_apply_filter_to_layer(self, args):
        """Apply a filter to a named layer without needing to set it active first.
        Replaces the 2-call pattern: set_active_layer → apply_filter."""
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        layer_name = args.get("layer")
        filter_name = args.get("filter")
        if not layer_name:
            return {"error": "Missing 'layer' argument"}
        if not filter_name:
            return {"error": "Missing 'filter' argument"}
        node = self._find_node(doc.rootNode(), layer_name)
        if node is None:
            return {"error": f"Layer not found: {layer_name}"}
        app = Krita.instance()
        f = app.filter(filter_name)
        if f is None:
            return {"error": f"Filter not found: {filter_name}"}
        config = f.configuration()
        params = args.get("params", {})
        if config and params:
            for key, value in params.items():
                config.setProperty(key, value)
            f.setConfiguration(config)
        f.apply(node, 0, 0, doc.width(), doc.height())
        doc.refreshProjection()
        return {"filter": filter_name, "layer": layer_name, "applied": True}

    def cmd_paint_stroke_colored(self, args):
        """Set color + brush size + brush preset and paint a stroke in one call.
        Replaces the 4-call pattern: set_foreground_color → set_brush_preset →
        set_brush_size → paint_stroke."""
        from krita import ManagedColor
        app = Krita.instance()
        doc = app.activeDocument()
        if doc is None:
            return {"error": "No active document"}
        node = doc.activeNode()
        if node is None:
            return {"error": "No active layer"}
        view = app.activeWindow().activeView()

        r = args.get("r", 0) / 255.0
        g = args.get("g", 0) / 255.0
        b = args.get("b", 0) / 255.0
        a = args.get("a", 255) / 255.0
        color = ManagedColor(doc.colorModel(), doc.colorDepth(), doc.colorProfile())
        color.setComponents([b, g, r, a])
        view.setForeGroundColor(color)

        size = args.get("size")
        if size is not None:
            view.setBrushSize(float(size))

        preset_name = args.get("preset")
        if preset_name:
            presets = app.resources("preset")
            if preset_name in presets:
                view.setCurrentBrushPreset(presets[preset_name])

        points = args.get("points", [])
        if not points:
            return {"error": "Missing 'points' argument"}
        stroke_points = []
        for pt in points:
            stroke_points.append({
                "x": float(pt[0]), "y": float(pt[1]),
                "pressure": float(pt[2]) if len(pt) >= 3 else 1.0
            })
        for i in range(len(stroke_points) - 1):
            p1, p2 = stroke_points[i], stroke_points[i + 1]
            node.paintLine(QPointF(p1["x"], p1["y"]), QPointF(p2["x"], p2["y"]),
                           p1["pressure"], p2["pressure"], "default")
        if len(stroke_points) == 1:
            p = stroke_points[0]
            node.paintLine(QPointF(p["x"], p["y"]), QPointF(p["x"], p["y"]),
                           p["pressure"], p["pressure"], "default")
        doc.refreshProjection()
        return {"pointCount": len(stroke_points), "color": {"r": args.get("r",0), "g": args.get("g",0), "b": args.get("b",0)}}

    def cmd_export_flat(self, args):
        """Flatten the document and export to a file in one call.
        Replaces the 2-call pattern: flatten_image → export_document."""
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        path = args.get("path")
        if not path:
            return {"error": "Missing 'path' argument"}
        doc.flattenImage()
        doc.waitForDone()
        result = doc.exportImage(path, {})
        return {"success": result, "path": path, "flattened": True}

    def cmd_scale_document(self, args):
        """Scale the document by a multiplier instead of absolute dimensions.
        Replaces the 3-call pattern: get_active_document_info → compute → resize_document."""
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        factor = args.get("factor")
        if factor is None:
            return {"error": "Missing 'factor' argument (e.g. 0.5 for half size, 2.0 for double)"}
        new_w = max(1, int(doc.width() * factor))
        new_h = max(1, int(doc.height() * factor))
        doc.scaleImage(new_w, new_h, doc.resolution(), doc.resolution(), "Bilinear")
        doc.refreshProjection()
        return {"width": doc.width(), "height": doc.height(), "factor": factor}

    def cmd_add_filter_layer(self, args):
        """Add a fully-configured filter layer at the top of the stack.

        Unlike add_layer(type="filterlayer"), this binds the filter + params
        to the layer via doc.createFilterLayer() so it actually renders.
        """
        from krita import Selection
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        name = args.get("name", "Filter Layer")
        filter_name = args.get("filter")
        if not filter_name:
            return {"error": "Missing 'filter' argument"}
        app = Krita.instance()
        f = app.filter(filter_name)
        if f is None:
            return {"error": f"Filter not found: {filter_name}"}
        params = args.get("params", {}) or {}
        config = f.configuration()
        if config and params:
            for k, v in params.items():
                config.setProperty(k, v)
            f.setConfiguration(config)
        sel = Selection()
        sel.select(0, 0, doc.width(), doc.height(), 255)
        layer = doc.createFilterLayer(name, f, sel)
        doc.rootNode().addChildNode(layer, None)
        doc.refreshProjection()
        return {"name": layer.name(), "type": layer.type(), "filter": filter_name}

    def cmd_copy_alpha_as_mask(self, args):
        """Copy the alpha channel of source_layer onto a new transparency mask
        on target_layer. Server-side: no pixels cross TCP.

        Only supports U8 documents (8-bit per channel). For higher depths,
        refuses with a clear error so callers know to convert or use a
        different approach.

        Uses projectionPixelData() so we get the *rendered* alpha of the
        source layer (honouring any masks or effects it already has),
        rather than its raw stored pixels. For imported rasters the two
        are identical, but for composed groups it matters.
        """
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        depth = doc.colorDepth()
        if depth != "U8":
            return {"error": f"copy_alpha_as_mask only supports U8 documents; this document is {depth}. Convert with Image > Convert Image Color Space."}
        source_name = args.get("source_layer")
        target_name = args.get("target_layer")
        mask_name = args.get("mask_name", "Alpha Cut")
        if not source_name:
            return {"error": "Missing 'source_layer' argument"}
        if not target_name:
            return {"error": "Missing 'target_layer' argument"}
        source = self._find_node(doc.rootNode(), source_name)
        if source is None:
            return {"error": f"Source layer not found: {source_name}"}
        target = self._find_node(doc.rootNode(), target_name)
        if target is None:
            return {"error": f"Target layer not found: {target_name}"}
        w, h = doc.width(), doc.height()
        # projectionPixelData reflects what the user actually sees for that
        # layer (after its own masks/effects), which is what "silhouette"
        # means to a human.
        raw = source.projectionPixelData(0, 0, w, h)
        if raw is None:
            return {"error": "Could not read projection pixel data from source layer"}
        data = bytes(raw)
        if len(data) != w * h * 4:
            return {"error": f"Unexpected pixel buffer size: got {len(data)} bytes, expected {w * h * 4} (U8 BGRA)"}
        alpha = data[3::4]
        # Diagnostic histogram: helps spot the "PNG with solid-color background,
        # no real alpha" failure mode where every pixel comes back opaque.
        zero_count = alpha.count(0)
        full_count = alpha.count(255)
        alpha_min = min(alpha) if alpha else 0
        alpha_max = max(alpha) if alpha else 0

        # Build a Selection populated with the alpha bytes. Two things to
        # know (both from Krita 5.2.9 libkis source):
        #   1. Node.setPixelData() silently fails on masks: a freshly-created
        #      mask has no backing KisSelection, so paintDevice() is null
        #      and pixel writes are dropped.
        #   2. doc.createNode("transparencymask") returns a *generic* Node,
        #      not a TransparencyMask, so setSelection() isn't exposed.
        #      The typed factory doc.createTransparencyMask(name) returns the
        #      proper TransparencyMask with setSelection() available.
        from krita import Selection
        sel = Selection()
        sel.setPixelData(QByteArray(alpha), 0, 0, w, h)

        mask = doc.createTransparencyMask(mask_name)
        target.addChildNode(mask, None)
        mask.setSelection(sel)
        doc.refreshProjection()

        mask_bounds = mask.bounds()
        target_bounds = target.bounds()

        return {
            "mask": mask.name(),
            "source": source_name,
            "target": target_name,
            "width": w,
            "height": h,
            "alpha_stats": {
                "min": alpha_min,
                "max": alpha_max,
                "fully_transparent_pixels": zero_count,
                "fully_opaque_pixels": full_count,
                "total_pixels": w * h,
            },
            "mask_bounds": {"x": mask_bounds.x(), "y": mask_bounds.y(), "width": mask_bounds.width(), "height": mask_bounds.height()},
            "target_bounds": {"x": target_bounds.x(), "y": target_bounds.y(), "width": target_bounds.width(), "height": target_bounds.height()},
            "warning": (
                "Source appears to have no real alpha channel (every pixel is fully opaque). "
                "The sprite sheet likely has a solid-color background instead of transparency — "
                "a copy-alpha mask will mask nothing."
            ) if zero_count == 0 else None,
        }

    # ── Mask commands ──────────────────────────────────────────────────

    def cmd_create_transparency_mask(self, args):
        """Create a transparency mask on a layer, initialized fully opaque.

        Uses the typed Document.createTransparencyMask() factory plus a
        populated Selection so the mask has a real KisSelection backing it.
        doc.createNode("transparencymask") returns a generic Node whose
        setPixelData silently drops writes because its paintDevice() is null.
        Once the mask is properly initialized here, later fill_mask /
        set_mask_data calls through Node.setPixelData do work because
        paintDevice() resolves through the now-non-null selection.
        """
        from krita import Selection
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        layer_name = args.get("layer")
        mask_name = args.get("name", "Transparency Mask")
        if not layer_name:
            return {"error": "Missing 'layer' argument"}
        node = self._find_node(doc.rootNode(), layer_name)
        if node is None:
            return {"error": f"Layer not found: {layer_name}"}
        w, h = doc.width(), doc.height()
        sel = Selection()
        sel.setPixelData(QByteArray(bytes([255]) * (w * h)), 0, 0, w, h)
        mask = doc.createTransparencyMask(mask_name)
        node.addChildNode(mask, None)
        mask.setSelection(sel)
        doc.refreshProjection()
        return {"mask": mask.name(), "layer": node.name()}

    def cmd_create_filter_mask(self, args):
        """Create a filter mask on a layer for non-destructive filtering."""
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        layer_name = args.get("layer")
        mask_name = args.get("name", "Filter Mask")
        filter_name = args.get("filter")
        if not layer_name:
            return {"error": "Missing 'layer' argument"}
        if not filter_name:
            return {"error": "Missing 'filter' argument"}
        node = self._find_node(doc.rootNode(), layer_name)
        if node is None:
            return {"error": f"Layer not found: {layer_name}"}
        app = Krita.instance()
        f = app.filter(filter_name)
        if f is None:
            return {"error": f"Filter not found: {filter_name}"}
        params = args.get("params", {})
        config = f.configuration()
        if config and params:
            for key, value in params.items():
                config.setProperty(key, value)
            f.setConfiguration(config)
        mask = doc.createNode(mask_name, "filtermask")
        sel = doc.createNode("_tmp_sel", "selectionmask")
        node.addChildNode(mask, None)
        doc.refreshProjection()
        return {"mask": mask.name(), "layer": node.name(), "filter": filter_name}

    def cmd_set_mask_data(self, args):
        """Set pixel data on a mask. Values are grayscale (0=hidden, 255=visible).
        Expects 'mask' name, 'x', 'y', 'width', 'height', 'data' (flat list of 0-255)."""
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        mask_name = args.get("mask")
        if not mask_name:
            return {"error": "Missing 'mask' argument"}
        mask = self._find_node(doc.rootNode(), mask_name)
        if mask is None:
            return {"error": f"Mask not found: {mask_name}"}
        x = args.get("x", 0)
        y = args.get("y", 0)
        w = args.get("width", 1)
        h = args.get("height", 1)
        data = args.get("data", [])
        expected = w * h
        if len(data) != expected:
            return {"error": f"Expected {expected} values, got {len(data)}"}
        mask.setPixelData(QByteArray(bytes(data)), x, y, w, h)
        doc.refreshProjection()
        return {"mask": mask_name, "region": {"x": x, "y": y, "width": w, "height": h}}

    def cmd_fill_mask(self, args):
        """Fill an entire mask with a single value (0=fully hidden, 255=fully visible)."""
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        mask_name = args.get("mask")
        value = args.get("value", 255)
        if not mask_name:
            return {"error": "Missing 'mask' argument"}
        mask = self._find_node(doc.rootNode(), mask_name)
        if mask is None:
            return {"error": f"Mask not found: {mask_name}"}
        parent = mask.parentNode()
        if parent is None:
            return {"error": "Mask has no parent layer"}
        bounds = parent.bounds()
        w = max(bounds.width(), doc.width())
        h = max(bounds.height(), doc.height())
        data = bytes([int(value)]) * (w * h)
        mask.setPixelData(QByteArray(data), 0, 0, w, h)
        doc.refreshProjection()
        return {"mask": mask_name, "value": value}

    def cmd_toggle_mask(self, args):
        """Enable or disable a mask."""
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        mask_name = args.get("mask")
        enabled = args.get("enabled", True)
        if not mask_name:
            return {"error": "Missing 'mask' argument"}
        mask = self._find_node(doc.rootNode(), mask_name)
        if mask is None:
            return {"error": f"Mask not found: {mask_name}"}
        mask.setVisible(enabled)
        doc.refreshProjection()
        return {"mask": mask_name, "enabled": mask.visible()}

    def cmd_remove_mask(self, args):
        """Remove a mask by name."""
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        mask_name = args.get("mask")
        if not mask_name:
            return {"error": "Missing 'mask' argument"}
        mask = self._find_node(doc.rootNode(), mask_name)
        if mask is None:
            return {"error": f"Mask not found: {mask_name}"}
        mask.remove()
        doc.refreshProjection()
        return {"removed": mask_name}

    # ── Copy / Paste commands ──────────────────────────────────────────

    def cmd_copy(self, args):
        """Copy the current selection to clipboard."""
        app = Krita.instance()
        doc = app.activeDocument()
        if doc is None:
            return {"error": "No active document"}
        node = doc.activeNode()
        if node is None:
            return {"error": "No active layer"}
        sel = doc.selection()
        if sel is None or sel.width() == 0:
            return {"error": "No active selection to copy"}
        x, y, w, h = sel.x(), sel.y(), sel.width(), sel.height()
        # Read pixel data from the selection region
        self._clipboard = {
            "data": node.pixelData(x, y, w, h),
            "x": x, "y": y, "width": w, "height": h,
        }
        return {"copied": True, "region": {"x": x, "y": y, "width": w, "height": h}}

    def cmd_cut(self, args):
        """Cut the current selection (copy + clear)."""
        copy_result = self.cmd_copy(args)
        if "error" in copy_result:
            return copy_result
        clear_result = self.cmd_clear(args)
        return {"cut": True, "region": copy_result.get("region")}

    def cmd_paste_as_layer(self, args):
        """Paste clipboard content as a new layer."""
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        if not hasattr(self, '_clipboard') or self._clipboard is None:
            return {"error": "Nothing in clipboard. Use copy or cut first."}
        cb = self._clipboard
        layer_name = args.get("name", "Pasted Layer")
        layer = doc.createNode(layer_name, "paintlayer")
        doc.rootNode().addChildNode(layer, None)
        layer.setPixelData(cb["data"], cb["x"], cb["y"], cb["width"], cb["height"])
        doc.refreshProjection()
        return {"layer": layer.name(), "region": {"x": cb["x"], "y": cb["y"], "width": cb["width"], "height": cb["height"]}}

    # ── Group layer commands ───────────────────────────────────────────

    def cmd_create_group(self, args):
        """Create a group layer."""
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        name = args.get("name", "Group")
        group = doc.createNode(name, "grouplayer")
        doc.rootNode().addChildNode(group, None)
        doc.refreshProjection()
        return {"name": group.name(), "type": group.type()}

    def cmd_move_to_group(self, args):
        """Move a layer into a group layer."""
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        layer_name = args.get("layer")
        group_name = args.get("group")
        if not layer_name or not group_name:
            return {"error": "Missing 'layer' or 'group' argument"}
        layer = self._find_node(doc.rootNode(), layer_name)
        group = self._find_node(doc.rootNode(), group_name)
        if layer is None:
            return {"error": f"Layer not found: {layer_name}"}
        if group is None:
            return {"error": f"Group not found: {group_name}"}
        if group.type() != "grouplayer":
            return {"error": f"'{group_name}' is not a group layer"}
        layer.parentNode().removeChildNode(layer)
        group.addChildNode(layer, None)
        doc.refreshProjection()
        return {"layer": layer.name(), "group": group.name()}

    # ── Utility commands ───────────────────────────────────────────────

    def cmd_sample_color(self, args):
        """Read the color at a specific pixel coordinate on the active layer. Returns RGBA."""
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        node = doc.activeNode()
        if node is None:
            return {"error": "No active layer"}
        x = args.get("x", 0)
        y = args.get("y", 0)
        raw = node.pixelData(x, y, 1, 1)
        data = bytes(raw)
        if len(data) >= 4:
            return {"x": x, "y": y, "r": data[2], "g": data[1], "b": data[0], "a": data[3]}
        return {"error": "Could not read pixel data"}

    def cmd_list_blend_modes(self, args):
        """List all available blending modes."""
        modes = [
            "normal", "dissolve",
            "darken", "multiply", "burn", "linear_burn", "darker_color",
            "lighten", "screen", "dodge", "linear_dodge", "lighter_color",
            "overlay", "soft_light", "hard_light", "vivid_light", "linear_light", "pin_light", "hard_mix",
            "difference", "exclusion", "subtract", "divide",
            "hue", "saturation", "color", "luminosity",
            "grain_merge", "grain_extract",
        ]
        filter_str = args.get("filter", "").lower()
        if filter_str:
            modes = [m for m in modes if filter_str in m.lower()]
        return {"blendModes": modes, "total": len(modes)}

    def cmd_crop_document(self, args):
        """Crop the document to a specified rectangle."""
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        x = args.get("x", 0)
        y = args.get("y", 0)
        w = args.get("width")
        h = args.get("height")
        if w is None or h is None:
            return {"error": "Missing 'width' or 'height' argument"}
        doc.cropImage(x, y, w, h)
        doc.refreshProjection()
        return {"width": doc.width(), "height": doc.height()}

    def cmd_get_active_layer_info(self, args):
        """Get info about the currently active layer."""
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        node = doc.activeNode()
        if node is None:
            return {"error": "No active layer"}
        bounds = node.bounds()
        info = {
            "name": node.name(),
            "type": node.type(),
            "visible": node.visible(),
            "opacity": node.opacity(),
            "locked": node.locked(),
            "blendMode": node.blendingMode(),
            "bounds": {"x": bounds.x(), "y": bounds.y(), "width": bounds.width(), "height": bounds.height()},
        }
        children = node.childNodes()
        if children:
            info["children"] = [{"name": c.name(), "type": c.type(), "visible": c.visible()} for c in children]
        return info

    def cmd_merge_visible(self, args):
        """Merge all *visible* top-level layers into one paint layer, leaving
        hidden layers alone. Implemented via repeated Node.mergeDown() since
        Krita 5.2.9's Document API has no direct merge-visible method and
        doc.flatten() ignores visibility."""
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        root = doc.rootNode()
        steps = 0
        # Each pass finds the topmost visible child and calls mergeDown,
        # which collapses it into the first visible layer underneath.
        # Repeats until <=1 visible layer remains at the top level. A safety
        # cap prevents infinite loops if mergeDown fails silently.
        MAX_PASSES = 256
        while steps < MAX_PASSES:
            visible = [c for c in root.childNodes() if c.visible()]
            if len(visible) <= 1:
                break
            # childNodes() is bottom-to-top; the last element is the topmost.
            top = visible[-1]
            merged = top.mergeDown()
            if merged is None:
                break
            steps += 1
        doc.refreshProjection()
        return {"success": True, "merges": steps}

    def cmd_import_layer(self, args):
        """Import an image file as a new layer."""
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        path = args.get("path")
        if not path:
            return {"error": "Missing 'path' argument"}
        name = args.get("name", "Imported Layer")
        # Open the file as a separate document, copy its data
        app = Krita.instance()
        src = app.openDocument(path)
        if src is None:
            return {"error": f"Failed to open: {path}"}
        src_layer = src.rootNode().childNodes()[0] if src.rootNode().childNodes() else None
        if src_layer is None:
            src.close()
            return {"error": "Source document has no layers"}
        new_layer = doc.createNode(name, "paintlayer")
        doc.rootNode().addChildNode(new_layer, None)
        # Copy pixel data
        w, h = src.width(), src.height()
        pixel_data = src_layer.pixelData(0, 0, w, h)
        new_layer.setPixelData(pixel_data, 0, 0, w, h)
        src.close()
        doc.refreshProjection()
        return {"layer": new_layer.name(), "width": w, "height": h}

    # ── Edit commands ──────────────────────────────────────────────────

    def cmd_clear(self, args):
        """Clear (delete) the content within the current selection, or the entire layer if no selection.
        Sets pixels to fully transparent."""
        doc = Krita.instance().activeDocument()
        if doc is None:
            return {"error": "No active document"}
        node = doc.activeNode()
        if node is None:
            return {"error": "No active layer"}
        sel = doc.selection()
        if sel and sel.width() > 0 and sel.height() > 0:
            x, y, w, h = sel.x(), sel.y(), sel.width(), sel.height()
        else:
            x, y, w, h = 0, 0, doc.width(), doc.height()
        transparent = bytes([0, 0, 0, 0]) * (w * h)
        node.setPixelData(QByteArray(transparent), x, y, w, h)
        doc.refreshProjection()
        return {"cleared": True, "region": {"x": x, "y": y, "width": w, "height": h}}

    def cmd_fill_selection(self, args):
        """Fill the current selection (or entire layer) with a specified color."""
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
        sel = doc.selection()
        if sel and sel.width() > 0 and sel.height() > 0:
            x, y, w, h = sel.x(), sel.y(), sel.width(), sel.height()
        else:
            x, y, w, h = 0, 0, doc.width(), doc.height()
        pixel = bytes([b, g, r, a])
        node.setPixelData(QByteArray(pixel * (w * h)), x, y, w, h)
        doc.refreshProjection()
        return {"filled": True, "color": {"r": r, "g": g, "b": b, "a": a}, "region": {"x": x, "y": y, "width": w, "height": h}}

    # ── Undo / Redo ────────────────────────────────────────────────────

    def cmd_undo(self, args):
        app = Krita.instance()
        app.action("edit_undo").trigger()
        return {"undone": True}

    def cmd_redo(self, args):
        app = Krita.instance()
        app.action("edit_redo").trigger()
        return {"redone": True}

    # ── Misc commands ──────────────────────────────────────────────────

    def cmd_ping(self, args):
        return {"pong": True, "version": Krita.instance().version()}

    def cmd_list_actions(self, args):
        """List all available Krita action names, optionally filtered."""
        app = Krita.instance()
        window = app.activeWindow()
        if window is None:
            return {"error": "No active window"}
        from PyQt5.QtWidgets import QAction
        qwin = window.qwindow()
        all_actions = [a.objectName() for a in qwin.findChildren(QAction) if a.objectName()]
        filter_str = args.get("filter", "").lower()
        if filter_str:
            all_actions = [a for a in all_actions if filter_str in a.lower()]
        all_actions.sort()
        return {"actions": all_actions, "total": len(all_actions)}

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
        self._start_server(silent=True)

    def _start_server(self, silent=False):
        if self.tcp_server is not None:
            return True
        self.handler = CommandHandler()
        self.tcp_server = TcpBridgeServer(self.handler, DEFAULT_PORT)
        if self.tcp_server.start():
            return True
        if not silent:
            print(f"[MCP Bridge] Failed to start on port {DEFAULT_PORT}")
        self.tcp_server = None
        self.handler = None
        return False

    def _stop_server(self):
        if self.tcp_server is not None:
            self.tcp_server.stop()
            self.tcp_server = None
            self.handler = None

    def createActions(self, window):
        action = window.createAction("mcp_bridge_toggle", "MCP Bridge: Start/Stop", "tools/scripts")
        action.triggered.connect(self._toggle_server)

    def _toggle_server(self):
        window = Krita.instance().activeWindow()
        qwin = window.qwindow() if window else None

        if self.tcp_server is not None:
            self._stop_server()
            print("[MCP Bridge] Server stopped by user")
            QMessageBox.information(qwin, "MCP Bridge", "MCP Bridge server stopped.")
        else:
            if self._start_server():
                QMessageBox.information(qwin, "MCP Bridge", f"MCP Bridge server started on port {DEFAULT_PORT}.")
            else:
                QMessageBox.critical(qwin, "MCP Bridge", f"Failed to start server on port {DEFAULT_PORT}.")


#  Register the extension
Krita.instance().addExtension(KritaMCPBridge(Krita.instance()))
