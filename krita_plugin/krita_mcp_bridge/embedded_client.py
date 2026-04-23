"""
Embedded chat worker for the in-Krita MCP docker.

Runs on a QThread. Calls Anthropic's /v1/messages over HTTPS (urllib, stdlib)
and dispatches tool_use blocks to the plugin's own TCP bridge on
localhost:52152 — the same bridge external MCP clients use, so there is one
execution path for both.

No third-party dependencies. No binary wheels. No subprocess.
"""

import json
import os
import platform
import socket
import ssl
import traceback
import urllib.error
import urllib.request

from PyQt5.QtCore import QObject, pyqtSignal, pyqtSlot

from .tool_schemas import TOOL_DEFS, tool_command_and_args


def _build_ssl_context():
    """Return an SSL context that can verify api.anthropic.com on Krita's
    bundled Python. Krita on macOS ships a CPython without a linked CA
    trust store, so ssl.create_default_context() fails on HTTPS with
    CERTIFICATE_VERIFY_FAILED. Point the context at the OS-provided cert
    bundle for each platform.

    - macOS: LibreSSL/system bundle at /etc/ssl/cert.pem (shipped by Apple
      since macOS 10.13).
    - Linux: distro bundle at one of the usual paths.
    - Windows: ssl.create_default_context() already uses the Windows cert
      store, nothing extra needed.
    """
    ctx = ssl.create_default_context()
    system = platform.system()
    if system == "Darwin":
        candidates = ["/etc/ssl/cert.pem", "/System/Library/OpenSSL/cert.pem"]
    elif system == "Linux":
        candidates = [
            "/etc/ssl/certs/ca-certificates.crt",
            "/etc/ssl/certs/ca-bundle.crt",
            "/etc/pki/tls/certs/ca-bundle.crt",
        ]
    else:
        candidates = []
    for path in candidates:
        if os.path.isfile(path):
            try:
                ctx.load_verify_locations(cafile=path)
            except Exception:
                continue
            break
    return ctx


_SSL_CONTEXT = _build_ssl_context()


ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"
ANTHROPIC_VERSION = "2023-06-01"
DEFAULT_MODEL = "claude-sonnet-4-5"
DEFAULT_MAX_TOKENS = 4096
MAX_TOOL_ROUNDS = 25
BRIDGE_HOST = "127.0.0.1"
BRIDGE_PORT = 52152
TOOL_RESULT_PREVIEW_CHARS = 400

SYSTEM_PROMPT = (
    "You drive Krita through MCP tools. Execute the user's request directly "
    "with tool calls. Do not narrate your plan, announce what you're about "
    "to do, or summarize what you just did. Call tools silently and only "
    "speak when the user needs a decision, a question answered, or the task "
    "is finished — and keep those replies to one or two short sentences."
)


def _anthropic_tools():
    """Convert the shared tool catalog into Anthropic's tool-use schema shape.

    The last tool carries cache_control={"type": "ephemeral"} so the full
    tool catalog becomes a cache breakpoint. Subsequent requests in the same
    5-minute window pay ~10% of the input-token cost for these tokens and
    count against Anthropic's cache-read rate limit rather than the much
    tighter input-token rate limit. Critical for tool-heavy agent loops —
    82 tools is ~20k tokens shipped every round-trip without caching.
    """
    tools = [
        {
            "name": t["name"],
            "description": t["description"],
            "input_schema": t["input_schema"],
        }
        for t in TOOL_DEFS
        if t.get("llm_visible", True)
    ]
    if tools:
        tools[-1]["cache_control"] = {"type": "ephemeral"}
    return tools


def _send_to_bridge(command, args, timeout=30.0):
    """Send one newline-delimited JSON command to the local TCP bridge."""
    try:
        with socket.create_connection((BRIDGE_HOST, BRIDGE_PORT), timeout=timeout) as s:
            s.sendall((json.dumps({"command": command, "args": args}) + "\n").encode("utf-8"))
            # Read until newline
            buf = bytearray()
            while True:
                chunk = s.recv(65536)
                if not chunk:
                    break
                buf.extend(chunk)
                if b"\n" in buf:
                    break
            line, _, _ = bytes(buf).partition(b"\n")
            if not line:
                return {"error": "Empty response from Krita bridge"}
            response = json.loads(line.decode("utf-8"))
            return response.get("result", response)
    except ConnectionRefusedError:
        return {"error": "Cannot reach Krita bridge on port 52152. Is the plugin loaded?"}
    except socket.timeout:
        return {"error": f"Bridge request timed out after {timeout}s"}
    except Exception as e:
        return {"error": f"Bridge call failed: {e}"}


def _post_anthropic(api_key, payload, timeout=120.0):
    """POST to Anthropic /v1/messages. Returns parsed JSON or raises."""
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        ANTHROPIC_URL,
        data=data,
        method="POST",
        headers={
            "x-api-key": api_key,
            "anthropic-version": ANTHROPIC_VERSION,
            "content-type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=_SSL_CONTEXT) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace") if e.fp else ""
        request_id = ""
        try:
            request_id = e.headers.get("request-id") or e.headers.get("x-request-id") or ""
        except Exception:
            pass
        parsed_type = ""
        parsed_msg = ""
        try:
            parsed = json.loads(body)
            err = parsed.get("error", {}) if isinstance(parsed, dict) else {}
            parsed_type = err.get("type", "")
            parsed_msg = err.get("message", "")
        except Exception:
            pass
        detail = parsed_msg or body or str(e)
        pieces = [f"Anthropic HTTP {e.code}"]
        if parsed_type:
            pieces.append(parsed_type)
        pieces.append(detail)
        if request_id:
            pieces.append(f"request-id={request_id}")
        raise RuntimeError(": ".join(pieces[:3]) + (f" [{pieces[3]}]" if len(pieces) > 3 else ""))
    except urllib.error.URLError as e:
        raise RuntimeError(f"Network error contacting Anthropic: {e.reason}")


class ChatWorker(QObject):
    """Runs the prompt→tool-use loop on a worker thread.

    Signals emitted back to the UI thread:
        user_line(str)          — the prompt text (echoed so docker can log it)
        assistant_text(str)     — final assistant reply text
        tool_call(str, str)     — (tool_name, arguments_json_compact)
        tool_result(str, str)   — (tool_name, result_preview)
        status(str)             — one-line status update
        error(str)              — fatal error in this turn
        turn_finished()         — always fires once at end (success or failure)
    """

    user_line = pyqtSignal(str)
    assistant_text = pyqtSignal(str)
    tool_call = pyqtSignal(str, str)
    tool_result = pyqtSignal(str, str)
    status = pyqtSignal(str)
    error = pyqtSignal(str)
    turn_finished = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._messages = []  # running conversation history
        self._model = DEFAULT_MODEL

    @pyqtSlot(str)
    def reset_history(self, _=""):
        self._messages = []

    @pyqtSlot(str, str, str)
    def send_prompt(self, api_key, user_text, model):
        """Run one full turn: send prompt, resolve any tool_use rounds, emit final text."""
        if not api_key:
            self.error.emit("Anthropic API key is not set.")
            self.turn_finished.emit()
            return
        if not user_text.strip():
            self.turn_finished.emit()
            return
        self._model = model or DEFAULT_MODEL

        self.user_line.emit(user_text)
        # Snapshot so we can roll back to the pre-turn state on any failure.
        # Otherwise an error mid tool-use loop leaves the history ending in
        # tool_results with no assistant reply, which blocks the next turn
        # (Anthropic requires alternating roles).
        snapshot = list(self._messages)
        self._messages.append({"role": "user", "content": user_text})

        tools = _anthropic_tools()
        try:
            for round_idx in range(MAX_TOOL_ROUNDS):
                self.status.emit(f"Thinking (round {round_idx + 1})…")
                payload = {
                    "model": self._model,
                    "max_tokens": DEFAULT_MAX_TOKENS,
                    "system": SYSTEM_PROMPT,
                    "tools": tools,
                    "messages": self._messages,
                }
                response = _post_anthropic(api_key, payload)

                stop_reason = response.get("stop_reason")
                content_blocks = response.get("content", [])

                # Record the assistant turn verbatim so tool_use ids are preserved.
                self._messages.append({"role": "assistant", "content": content_blocks})

                # Surface any assistant text.
                for block in content_blocks:
                    if block.get("type") == "text":
                        text = block.get("text", "").strip()
                        if text:
                            self.assistant_text.emit(text)

                if stop_reason != "tool_use":
                    break

                # Execute every tool_use block on the local bridge.
                tool_results = []
                for block in content_blocks:
                    if block.get("type") != "tool_use":
                        continue
                    tool_name = block.get("name", "")
                    tool_input = block.get("input", {}) or {}
                    tool_use_id = block.get("id", "")

                    self.tool_call.emit(tool_name, json.dumps(tool_input, separators=(",", ":")))

                    try:
                        command, tcp_args = tool_command_and_args(tool_name, tool_input)
                        result = _send_to_bridge(command, tcp_args)
                    except KeyError:
                        result = {"error": f"Unknown tool: {tool_name}"}
                    except Exception as e:
                        result = {"error": f"Dispatch failed: {e}"}

                    result_json = json.dumps(result)
                    preview = result_json if len(result_json) <= TOOL_RESULT_PREVIEW_CHARS else result_json[:TOOL_RESULT_PREVIEW_CHARS] + "…"
                    self.tool_result.emit(tool_name, preview)

                    is_error = isinstance(result, dict) and "error" in result
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": tool_use_id,
                        "content": result_json,
                        **({"is_error": True} if is_error else {}),
                    })

                if not tool_results:
                    break

                self._messages.append({"role": "user", "content": tool_results})
            else:
                self.error.emit(f"Hit max tool rounds ({MAX_TOOL_ROUNDS}) without end_turn.")
        except RuntimeError as e:
            self._messages = snapshot
            self.error.emit(str(e))
        except Exception as e:
            self._messages = snapshot
            traceback.print_exc()
            self.error.emit(f"Unexpected error: {e}")
        finally:
            self.status.emit("Idle")
            self.turn_finished.emit()
