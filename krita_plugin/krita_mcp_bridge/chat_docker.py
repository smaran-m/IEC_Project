"""
Krita DockWidget for the in-plugin MCP chat.

UI thread: widgets, user input, rendering.
Worker thread (QThread): Anthropic HTTP + TCP dispatch to the bridge.

The worker is a ChatWorker living on a QThread; this docker only exchanges
signals with it, so the UI stays responsive while tool-use rounds resolve.
"""

import html
import json

from krita import DockWidget, Krita
from PyQt5.QtCore import QEvent, Qt, QThread, pyqtSignal
from PyQt5.QtGui import QTextCursor
from PyQt5.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from .embedded_client import DEFAULT_MODEL, ChatWorker


SETTINGS_GROUP = "MCPBridge"
API_KEY_SETTING = "anthropic_api_key"
MODEL_SETTING = "anthropic_model"


class ChatDocker(DockWidget):
    """Side panel for prompting Claude against the local Krita bridge."""

    request_send = pyqtSignal(str, str, str)  # api_key, prompt, model
    request_reset = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("MCP Chat")

        self._build_ui()
        self._load_settings()
        self._start_worker()

    # ---- UI construction ----

    def _build_ui(self):
        root = QWidget(self)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(4)

        # API key row
        key_row = QHBoxLayout()
        key_row.addWidget(QLabel("API key:"))
        self.key_edit = QLineEdit()
        self.key_edit.setEchoMode(QLineEdit.Password)
        self.key_edit.setPlaceholderText("sk-ant-...")
        key_row.addWidget(self.key_edit, 1)
        self.save_btn = QPushButton("Save")
        self.save_btn.clicked.connect(self._on_save_settings)
        key_row.addWidget(self.save_btn)
        layout.addLayout(key_row)

        # Model row
        model_row = QHBoxLayout()
        model_row.addWidget(QLabel("Model:"))
        self.model_edit = QLineEdit()
        self.model_edit.setPlaceholderText(DEFAULT_MODEL)
        model_row.addWidget(self.model_edit, 1)
        self.reset_btn = QPushButton("Reset chat")
        self.reset_btn.clicked.connect(self._on_reset_history)
        model_row.addWidget(self.reset_btn)
        layout.addLayout(model_row)

        # Conversation log
        self.log = QTextBrowser()
        self.log.setOpenExternalLinks(False)
        layout.addWidget(self.log, 1)

        # Prompt input
        self.prompt_edit = QPlainTextEdit()
        self.prompt_edit.setPlaceholderText("Describe the edit you want Claude to make… (Enter to send, Shift+Enter for newline)")
        self.prompt_edit.installEventFilter(self)
        layout.addWidget(self.prompt_edit)

        # Send row
        send_row = QHBoxLayout()
        self.status_label = QLabel("Idle")
        self.status_label.setStyleSheet("color: gray;")
        send_row.addWidget(self.status_label, 1)
        self.send_btn = QPushButton("Send")
        self.send_btn.clicked.connect(self._on_send)
        send_row.addWidget(self.send_btn)
        layout.addLayout(send_row)

        self.setWidget(root)

    # ---- Worker wiring ----

    def _start_worker(self):
        self.thread = QThread(self)
        self.worker = ChatWorker()
        self.worker.moveToThread(self.thread)
        self.thread.start()

        # UI → worker (queued by default across threads)
        self.request_send.connect(self.worker.send_prompt)
        self.request_reset.connect(self.worker.reset_history)

        # Worker → UI
        self.worker.user_line.connect(self._on_user_line)
        self.worker.assistant_text.connect(self._on_assistant_text)
        self.worker.tool_call.connect(self._on_tool_call)
        self.worker.tool_result.connect(self._on_tool_result)
        self.worker.status.connect(self._on_status)
        self.worker.error.connect(self._on_error)
        self.worker.turn_finished.connect(self._on_turn_finished)

    # ---- Settings persistence ----

    def _load_settings(self):
        app = Krita.instance()
        self.key_edit.setText(app.readSetting(SETTINGS_GROUP, API_KEY_SETTING, ""))
        self.model_edit.setText(app.readSetting(SETTINGS_GROUP, MODEL_SETTING, DEFAULT_MODEL))

    def _on_save_settings(self):
        app = Krita.instance()
        app.writeSetting(SETTINGS_GROUP, API_KEY_SETTING, self.key_edit.text().strip())
        app.writeSetting(SETTINGS_GROUP, MODEL_SETTING, self.model_edit.text().strip() or DEFAULT_MODEL)
        self._append_system("Settings saved.")

    # ---- Event handling ----

    def eventFilter(self, obj, event):
        # Enter sends; Shift+Enter inserts a newline. Ctrl+Enter is left alone
        # so Krita's own shortcuts still fire.
        if obj is self.prompt_edit and event.type() == QEvent.KeyPress:
            if event.key() in (Qt.Key_Return, Qt.Key_Enter):
                mods = event.modifiers()
                if mods & Qt.ShiftModifier:
                    return False
                if mods & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier):
                    return False
                self._on_send()
                return True
        return super().eventFilter(obj, event)

    def _on_send(self):
        api_key = self.key_edit.text().strip()
        model = self.model_edit.text().strip() or DEFAULT_MODEL
        prompt = self.prompt_edit.toPlainText().strip()
        if not api_key:
            self._append_system("Enter your Anthropic API key and click Save.")
            return
        if not prompt:
            return
        self.prompt_edit.clear()
        self._set_busy(True)
        self.request_send.emit(api_key, prompt, model)

    def _on_reset_history(self):
        self.request_reset.emit("")
        self.log.clear()
        self._append_system("Conversation reset.")

    # ---- Worker signal handlers (UI thread) ----

    def _on_user_line(self, text):
        self._append_block("you", text, color="#4b8bbe")

    def _on_assistant_text(self, text):
        self._append_block("claude", text, color="#e67e22")

    def _on_tool_call(self, name, args_json):
        self._append_block(f"→ {name}", args_json, color="#9aa0a6", mono=True, tiny=True)

    def _on_tool_result(self, name, preview):
        self._append_block(f"← {name}", preview, color="#9aa0a6", mono=True, tiny=True)

    def _on_status(self, text):
        self.status_label.setText(text)

    def _on_error(self, text):
        self._append_block("error", text, color="#c0392b")

    def _on_turn_finished(self):
        self._set_busy(False)

    # ---- Log helpers ----

    def _append_block(self, role, text, color="#000", mono=False, tiny=False):
        safe = html.escape(text).replace("\n", "<br>")
        style = f"color:{color};"
        if mono:
            style += "font-family:monospace;"
        if tiny:
            style += "font-size:x-small;"
        elif mono:
            style += "font-size:smaller;"
        self.log.append(f'<div style="{style}"><b>{html.escape(role)}:</b> {safe}</div>')
        self.log.moveCursor(QTextCursor.End)

    def _append_system(self, text):
        self._append_block("system", text, color="#7f8c8d")

    def _set_busy(self, busy):
        self.send_btn.setEnabled(not busy)
        self.prompt_edit.setReadOnly(busy)
        if busy:
            self.status_label.setText("Working…")
        else:
            self.status_label.setText("Idle")

    # ---- Krita DockWidget required override ----

    def canvasChanged(self, canvas):
        pass
