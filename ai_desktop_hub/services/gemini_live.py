"""Gemini Live audio session for the Windows desktop companion.

This module uses the documented Gemini Live WebSocket protocol directly so the
app does not need a paid relay server.  Audio starts only when the UI creates a
worker.  Tool calls are surfaced to the UI but are deliberately *never*
executed here: the existing Windows action broker keeps the confirmation rules.
"""

from __future__ import annotations

import base64
import json
import queue
import ssl
import threading
import time
import urllib.parse
from dataclasses import dataclass, field
from typing import Any

import certifi

from PySide6.QtCore import QThread, Signal

from ai_desktop_hub.services.gemini_client import DEFAULT_LIVE_MODEL, GeminiError


LIVE_SOCKET_URL = (
    "wss://generativelanguage.googleapis.com/ws/"
    "google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent"
)
INPUT_SAMPLE_RATE = 16_000
OUTPUT_SAMPLE_RATE = 24_000


def _bounded_put(target: queue.Queue, value: Any) -> bool:
    """Queue an outbound item without allowing unbounded memory growth."""
    try:
        target.put_nowait(value)
        return True
    except queue.Full:
        pass
    try:
        target.get_nowait()
    except queue.Empty:
        return False
    try:
        target.put_nowait(value)
        return True
    except queue.Full:
        return False


@dataclass(frozen=True)
class AgentToolPolicy:
    """Names the only actions Gemini may request; execution stays in the UI.

    The policy distinguishes a narrow, non-destructive set suitable for an
    agent from actions that always need a visible confirmation.  It is a
    validation aid rather than an execution engine.
    """

    automatic: frozenset[str] = frozenset(
        {
            "open_app",
            "open_url",
            "open_windows_settings",
            "set_volume",
            "get_system_stats",
        }
    )
    confirm: frozenset[str] = frozenset(
        {
            "delete_file",
            "move_file",
            "rename_file",
            "write_file",
            "shutdown_pc",
            "restart_pc",
            "sleep_pc",
            "read_sensitive_file",
        }
    )

    def decision(self, name: str) -> str:
        if name in {"list_windows", "activate_window", "desktop_click", "desktop_type_text", "desktop_scroll", "desktop_press_key", "desktop_hotkey"}:
            return "allow"
        if name in self.automatic:
            return "allow"
        if name in self.confirm:
            return "confirm"
        return "deny"

    def declarations(self, enable_computer_use: bool = False) -> list[dict[str, Any]]:
        """Return only the tools enabled for this user-approved session."""
        declarations = [
            {
                "functionDeclarations": [
                    {
                        "name": "open_app",
                        "description": "Open one installed Windows application by its user-provided name.",
                        "parameters": {
                            "type": "OBJECT",
                            "properties": {"name": {"type": "STRING"}},
                            "required": ["name"],
                        },
                    },
                    {
                        "name": "open_url",
                        "description": "Open a user-provided website in the default browser.",
                        "parameters": {
                            "type": "OBJECT",
                            "properties": {"url": {"type": "STRING"}},
                            "required": ["url"],
                        },
                    },
                    {
                        "name": "open_windows_settings",
                        "description": "Open a named non-sensitive Windows Settings page.",
                        "parameters": {
                            "type": "OBJECT",
                            "properties": {"page": {"type": "STRING"}},
                            "required": ["page"],
                        },
                    },
                    {
                        "name": "set_volume",
                        "description": "Set the main output volume from 0 through 100.",
                        "parameters": {
                            "type": "OBJECT",
                            "properties": {"percent": {"type": "INTEGER", "minimum": 0, "maximum": 100}},
                            "required": ["percent"],
                        },
                    },
                    {
                        "name": "get_system_stats",
                        "description": "Read non-sensitive CPU, RAM, disk, and GPU status.",
                        "parameters": {"type": "OBJECT", "properties": {}},
                    },
                ]
            }
        ]
        if enable_computer_use:
            declarations[0]["functionDeclarations"].extend([
                {"name": "list_windows", "description": "List visible desktop window titles so the user can choose a target window.", "parameters": {"type": "OBJECT", "properties": {}}},
                {"name": "activate_window", "description": "Bring an already-open window to the foreground using part of its title.", "parameters": {"type": "OBJECT", "properties": {"title_contains": {"type": "STRING"}}, "required": ["title_contains"]}},
                {"name": "desktop_click", "description": "Click the CENTER of a visible UI element identified in the most recently shared screen frame. The shared frame is sent at its captured native pixel dimensions (not a thumbnail). Derive x and y as exact pixel coordinates from that latest frame only; do not use browser CSS coordinates, guessed offsets, or screen-size estimates. Aim well inside the button, away from its border. Always provide a concise target_description. Never guess coordinates or click sensitive controls such as Send, Submit, Purchase, Pay, Delete, or Confirm without the user's explicit confirmation.", "parameters": {"type": "OBJECT", "properties": {"x": {"type": "INTEGER", "minimum": 0}, "y": {"type": "INTEGER", "minimum": 0}, "button": {"type": "STRING", "enum": ["left", "right", "middle"]}, "target_description": {"type": "STRING"}}, "required": ["x", "y", "target_description"]}},
                {"name": "desktop_type_text", "description": "Type literal text only into a field that the user explicitly asked you to fill and that is visibly focused. This never submits or sends it.", "parameters": {"type": "OBJECT", "properties": {"text": {"type": "STRING"}}, "required": ["text"]}},
                {"name": "desktop_scroll", "description": "Scroll the currently focused desktop window by a small amount.", "parameters": {"type": "OBJECT", "properties": {"amount": {"type": "INTEGER", "minimum": -8, "maximum": 8}}, "required": ["amount"]}},
                {"name": "desktop_hotkey", "description": "Use a safe keyboard shortcut such as CTRL+L or CTRL+F. Enter and Delete are not permitted through this shortcut.", "parameters": {"type": "OBJECT", "properties": {"keys": {"type": "ARRAY", "items": {"type": "STRING", "enum": ["ctrl", "shift", "alt", "tab", "escape", "home", "end", "left", "right", "up", "down", "f5"]}}}, "required": ["keys"]}},
                {"name": "desktop_press_key", "description": "Press a safe navigation key. Enter and Delete always require separate user confirmation.", "parameters": {"type": "OBJECT", "properties": {"key": {"type": "STRING", "enum": ["tab", "escape", "backspace", "home", "end", "pageup", "pagedown", "up", "down", "left", "right", "space", "f5", "f6", "f7", "f8", "f9", "f10", "f11", "f12", "enter", "delete"]}}, "required": ["key"]}},
            ])
        return declarations


@dataclass
class GeminiLiveConfig:
    api_key: str
    model: str = DEFAULT_LIVE_MODEL
    system_prompt: str = ""
    voice_name: str = "Aoede"
    enable_microphone: bool = True
    enable_computer_use: bool = False
    enable_speaker: bool = True
    enable_transcripts: bool = True
    tools: list[dict[str, Any]] = field(default_factory=list)


class GeminiLiveWorker(QThread):
    """One continuous Gemini Live session with 16 kHz mic and 24 kHz playback.

    Start this worker only after an intentional user action such as "Start voice
    call".  Incoming audio is PCM S16LE mono and is played immediately.  For a
    server-side barge-in event, queued output is discarded and an ``interrupted``
    signal lets the UI update the avatar state.
    """

    connected = Signal()
    status = Signal(str)
    state = Signal(str)
    text = Signal(str)
    input_transcript = Signal(str)
    output_transcript = Signal(str)
    audio_chunk = Signal(bytes)
    interrupted = Signal()
    turn_complete = Signal()
    tool_call = Signal(object)
    error = Signal(str)
    video_frame_sent = Signal()

    def __init__(self, config: GeminiLiveConfig, parent=None):
        super().__init__(parent)
        self.config = config
        self.policy = AgentToolPolicy()
        self._stop_requested = threading.Event()
        self._outbound: queue.Queue[dict[str, Any]] = queue.Queue(maxsize=160)
        # Screen sharing is a live preview, not a recording queue. Keep only the
        # newest captured frame so a slow network can never make Miku inspect an
        # old page after the user has already navigated elsewhere.
        self._latest_video_frame: dict[str, Any] | None = None
        self._video_frame_lock = threading.Lock()
        self._playback: queue.Queue[bytes] = queue.Queue(maxsize=200)
        self._playback_remainder = b""
        self._socket = None
        self._input_stream = None
        self._output_stream = None
        self._socket_lock = threading.RLock()

    @property
    def running(self) -> bool:
        return self.isRunning() and not self._stop_requested.is_set()

    def stop(self) -> None:
        """Request a clean shutdown; safe to call from the GUI thread."""
        self._stop_requested.set()
        with self._socket_lock:
            socket = self._socket
        if socket is not None:
            try:
                socket.close()
            except Exception:
                pass

    def send_text(self, text: str) -> None:
        value = str(text or "").strip()
        if not value:
            return
        _bounded_put(
            self._outbound,
            {
                "clientContent": {
                    "turns": [{"role": "user", "parts": [{"text": value}]}],
                    "turnComplete": True,
                }
            },
        )

    def send_audio(self, pcm_s16le: bytes) -> None:
        """Queue one 16 kHz mono PCM packet for callers with custom capture."""
        if not pcm_s16le:
            return
        _bounded_put(
            self._outbound,
            {
                "realtimeInput": {
                    "audio": {
                        "mimeType": f"audio/pcm;rate={INPUT_SAMPLE_RATE}",
                        "data": base64.b64encode(bytes(pcm_s16le)).decode("ascii"),
                    }
                }
            },
        )

    def send_video_frame(self, image_bytes: bytes, mime_type: str = "image/jpeg") -> bool:
        """Replace the pending frame with the newest user-authorized screen image."""
        if not image_bytes or self._stop_requested.is_set():
            return False
        encoded = base64.b64encode(bytes(image_bytes)).decode("ascii")
        frame = {"realtimeInput": {"video": {"mimeType": mime_type, "data": encoded}}}
        with self._video_frame_lock:
            if self._stop_requested.is_set():
                return False
            # Latest-frame-wins: do not build a backlog of stale screenshots.
            self._latest_video_frame = frame
        return True

    def cancel_pending_video_frames(self) -> None:
        """Discard the latest unsent screen frame immediately when sharing stops."""
        with self._video_frame_lock:
            self._latest_video_frame = None

    def send_tool_response(self, call_id: str, name: str, response: dict[str, Any]) -> None:
        """Return a UI-validated result.  This never executes an OS command."""
        if not call_id or not name:
            return
        _bounded_put(
            self._outbound,
            {
                "toolResponse": {
                    "functionResponses": [
                        {"id": str(call_id), "name": str(name), "response": dict(response or {})}
                    ]
                }
            },
        )

    def _socket_url(self) -> str:
        key = (self.config.api_key or "").strip()
        if not key:
            raise GeminiError("Gemini Live needs an API key. Add one in Settings before starting voice mode.")
        return LIVE_SOCKET_URL + "?" + urllib.parse.urlencode({"key": key})

    def _setup_message(self) -> dict[str, Any]:
        model = (self.config.model or DEFAULT_LIVE_MODEL).strip().removeprefix("models/")
        if not model:
            raise GeminiError("Choose a Gemini Live model first.")
        generation: dict[str, Any] = {
            "responseModalities": ["AUDIO"],
            "speechConfig": {
                "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": self.config.voice_name or "Aoede"}}
            },
        }
        setup: dict[str, Any] = {"model": f"models/{model}", "generationConfig": generation}
        if self.config.system_prompt.strip():
            setup["systemInstruction"] = {"parts": [{"text": self.config.system_prompt.strip()}]}
        if self.config.enable_transcripts:
            # Empty objects request server transcription under the raw Live protocol.
            setup["inputAudioTranscription"] = {}
            setup["outputAudioTranscription"] = {}
        tool_list = self.config.tools or self.policy.declarations(self.config.enable_computer_use)
        if tool_list:
            setup["tools"] = tool_list
        return {"setup": setup}

    def _on_input_audio(self, indata, _frames, _time_info, status) -> None:
        if status:
            self.status.emit(f"Microphone: {status}")
        if not self._stop_requested.is_set():
            self.send_audio(bytes(indata))

    def _on_output_audio(self, outdata, frames, _time_info, status) -> None:
        if status:
            self.status.emit(f"Speaker: {status}")
        required = frames * 2  # mono int16
        buffer = self._playback_remainder
        while len(buffer) < required:
            try:
                buffer += self._playback.get_nowait()
            except queue.Empty:
                break
        chunk, self._playback_remainder = buffer[:required], buffer[required:]
        if len(chunk) < required:
            chunk += b"\x00" * (required - len(chunk))
        outdata[:] = chunk

    def _open_audio_streams(self) -> None:
        if not (self.config.enable_microphone or self.config.enable_speaker):
            return
        try:
            import sounddevice as sd
        except Exception as exc:
            self.status.emit(f"Live session connected, but sounddevice is unavailable: {exc}")
            return
        try:
            if self.config.enable_speaker:
                self._output_stream = sd.RawOutputStream(
                    samplerate=OUTPUT_SAMPLE_RATE,
                    channels=1,
                    dtype="int16",
                    blocksize=960,
                    callback=self._on_output_audio,
                )
                self._output_stream.start()
            if self.config.enable_microphone:
                self._input_stream = sd.RawInputStream(
                    samplerate=INPUT_SAMPLE_RATE,
                    channels=1,
                    dtype="int16",
                    blocksize=320,
                    callback=self._on_input_audio,
                )
                self._input_stream.start()
        except Exception as exc:
            self._close_audio_streams()
            self.status.emit(f"Gemini Live is connected, but audio device setup failed: {exc}")

    def _close_audio_streams(self) -> None:
        for attr in ("_input_stream", "_output_stream"):
            stream = getattr(self, attr, None)
            if stream is not None:
                try:
                    stream.stop()
                except Exception:
                    pass
                try:
                    stream.close()
                except Exception:
                    pass
                setattr(self, attr, None)

    def _clear_playback(self) -> None:
        self._playback_remainder = b""
        while True:
            try:
                self._playback.get_nowait()
            except queue.Empty:
                return

    def _send_pending(self) -> None:
        with self._socket_lock:
            socket = self._socket
        if socket is None:
            return
        # A small batch per loop preserves audio latency while preventing text/tool
        # requests from starving behind a noisy microphone callback.
        for _ in range(8):
            try:
                frame = self._outbound.get_nowait()
            except queue.Empty:
                break
            socket.send(json.dumps(frame, ensure_ascii=False))

        # Send at most the most recent screen frame per worker loop. The socket
        # receive loop continues at its short timeout, so new frames are picked
        # up promptly without blocking audio, transcripts, or tool responses.
        with self._video_frame_lock:
            video_frame = self._latest_video_frame
            self._latest_video_frame = None
        if video_frame is not None and not self._stop_requested.is_set():
            socket.send(json.dumps(video_frame, ensure_ascii=False))
            self.video_frame_sent.emit()

    @staticmethod
    def _as_text(value: Any) -> str:
        if isinstance(value, str):
            return value
        if isinstance(value, dict):
            return str(value.get("text", "") or "")
        return ""

    def _handle_server_frame(self, frame: dict[str, Any]) -> bool:
        """Handle a server frame and return whether setup is complete."""
        if frame.get("setupComplete") is not None:
            return True
        server = frame.get("serverContent") or {}
        if server:
            if server.get("interrupted"):
                self._clear_playback()
                self.interrupted.emit()
                self.state.emit("listening")
            input_text = self._as_text(server.get("inputTranscription"))
            if input_text:
                self.input_transcript.emit(input_text)
            output_text = self._as_text(server.get("outputTranscription"))
            if output_text:
                self.output_transcript.emit(output_text)
                self.state.emit("speaking")
            model_turn = server.get("modelTurn") or {}
            for part in model_turn.get("parts") or []:
                if not isinstance(part, dict):
                    continue
                text = part.get("text")
                if isinstance(text, str) and text:
                    self.text.emit(text)
                inline = part.get("inlineData") or part.get("inline_data") or {}
                encoded = inline.get("data") if isinstance(inline, dict) else None
                mime = str(inline.get("mimeType", "")) if isinstance(inline, dict) else ""
                if encoded and "audio/pcm" in mime:
                    try:
                        pcm = base64.b64decode(encoded)
                    except Exception:
                        pcm = b""
                    if pcm:
                        _bounded_put(self._playback, pcm)
                        self.audio_chunk.emit(pcm)
                        self.state.emit("speaking")
            if server.get("turnComplete"):
                self.turn_complete.emit()
                self.state.emit("listening")
        calls = (frame.get("toolCall") or {}).get("functionCalls") or []
        for call in calls:
            if not isinstance(call, dict):
                continue
            name = str(call.get("name", ""))
            payload = {
                "id": str(call.get("id", "")),
                "name": name,
                "args": call.get("args") or {},
                "decision": self.policy.decision(name),
            }
            self.tool_call.emit(payload)
        return False

    def _await_setup(self, socket) -> None:
        deadline = time.monotonic() + 15
        while not self._stop_requested.is_set() and time.monotonic() < deadline:
            try:
                raw = socket.recv()
            except Exception as exc:
                # websocket-client uses a distinct timeout class, but avoiding an
                # import here keeps a useful error if its internals change.
                if exc.__class__.__name__.lower().endswith("timeoutexception"):
                    continue
                raise
            if not raw:
                continue
            if isinstance(raw, bytes):
                raw = raw.decode("utf-8", errors="replace")
            try:
                if self._handle_server_frame(json.loads(raw)):
                    return
            except json.JSONDecodeError:
                continue
        if not self._stop_requested.is_set():
            raise GeminiError("Gemini Live did not complete setup. Check the selected Live model and API key.")

    def run(self) -> None:
        socket = None
        try:
            try:
                import websocket
            except ImportError as exc:
                raise GeminiError(
                    "Live voice needs the websocket-client package. Install the application's updated dependencies first."
                ) from exc
            self.status.emit("Connecting to Gemini Live…")
            last_connect_error = None
            for attempt, delay in enumerate((0, 1.0, 2.0), start=1):
                if self._stop_requested.is_set():
                    return
                if delay:
                    self.status.emit(
                        f"Gemini Live is temporarily unavailable. Retrying ({attempt}/3)…"
                    )
                    if self._stop_requested.wait(delay):
                        return
                try:
                    socket = websocket.create_connection(
                        self._socket_url(),
                        timeout=12,
                        sslopt={
                            "cert_reqs": ssl.CERT_REQUIRED,
                            "ca_certs": certifi.where(),
                        },
                    )
                    last_connect_error = None
                    break
                except Exception as connect_exc:
                    last_connect_error = connect_exc
                    status_code = getattr(connect_exc, "status_code", None)
                    message = str(connect_exc).lower()
                    transient = (
                        status_code in {500, 502, 503, 504}
                        or any(token in message for token in (
                            "http 500", "http 502", "http 503", "http 504",
                            "503 service unavailable", "temporarily unavailable",
                            "high demand", "timed out", "timeout",
                        ))
                    )
                    if not transient or attempt >= 3:
                        raise
            if socket is None:
                raise GeminiError(
                    f"Gemini Live could not connect after 3 attempts: {last_connect_error}"
                )
            socket.settimeout(0.08)
            with self._socket_lock:
                self._socket = socket
            socket.send(json.dumps(self._setup_message(), ensure_ascii=False))
            self._await_setup(socket)
            if self._stop_requested.is_set():
                return
            self._open_audio_streams()
            self.connected.emit()
            self.state.emit("listening")
            self.status.emit("Gemini Live is listening. Speak naturally; you can interrupt its reply.")
            while not self._stop_requested.is_set():
                self._send_pending()
                try:
                    raw = socket.recv()
                except Exception as exc:
                    if exc.__class__.__name__.lower().endswith("timeoutexception"):
                        continue
                    if self._stop_requested.is_set():
                        break
                    raise
                if not raw:
                    continue
                if isinstance(raw, bytes):
                    raw = raw.decode("utf-8", errors="replace")
                try:
                    self._handle_server_frame(json.loads(raw))
                except json.JSONDecodeError:
                    continue
        except GeminiError as exc:
            if not self._stop_requested.is_set():
                self.error.emit(str(exc))
        except Exception as exc:
            if not self._stop_requested.is_set():
                self.error.emit(f"Gemini Live connection ended: {exc}")
        finally:
            self._close_audio_streams()
            self._clear_playback()
            self.cancel_pending_video_frames()
            with self._socket_lock:
                self._socket = None
            if socket is not None:
                try:
                    socket.close()
                except Exception:
                    pass
            self.state.emit("greeting")
