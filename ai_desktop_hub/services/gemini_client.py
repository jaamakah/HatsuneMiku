
"""Small, dependency-free client for the Gemini Developer API."""

from __future__ import annotations

import base64
import io
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

from collections.abc import Callable, Iterable
from typing import Any


DEFAULT_TEXT_MODEL = os.environ.get(
    "AIHUB_GEMINI_TEXT_MODEL", "gemini-3.5-flash-lite"
)
DEFAULT_LIVE_MODEL = os.environ.get(
    "AIHUB_GEMINI_LIVE_MODEL", "gemini-3.8-live"
)
DEFAULT_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"


class GeminiError(RuntimeError):
    """A user-displayable Gemini configuration, network, or API error."""


def _error_message(payload: bytes | str) -> str:
    """Extract a concise error from Google's JSON error shape when possible."""
    try:
        parsed = json.loads(
            payload.decode("utf-8", errors="replace")
            if isinstance(payload, bytes)
            else payload
        )
    except (TypeError, ValueError):
        return str(payload)[:700]

    error = parsed.get("error") if isinstance(parsed, dict) else None

    if isinstance(error, dict):
        message = str(error.get("message", "")).strip()
        status = str(error.get("status", "")).strip()

        if message and status:
            return f"{status}: {message}"
        if message:
            return message

    return json.dumps(parsed, ensure_ascii=False)[:700]


def _extract_text(response: dict[str, Any]) -> str:
    """Return text parts from a GenerateContent response or stream frame."""
    candidates = response.get("candidates") if isinstance(response, dict) else None

    if not isinstance(candidates, list):
        return ""

    pieces: list[str] = []

    for candidate in candidates:
        if not isinstance(candidate, dict):
            continue

        content = candidate.get("content") or {}

        for part in content.get("parts") or []:
            if isinstance(part, dict) and isinstance(part.get("text"), str):
                pieces.append(part["text"])

    return "".join(pieces)


def _image_to_gemini_part(image_data: str) -> dict[str, Any]:
    """Convert a Base64 image into Gemini inline_data."""

    if not isinstance(image_data, str) or not image_data.strip():
        raise GeminiError("Attached image data is empty.")

    try:
        raw = base64.b64decode(image_data, validate=True)
    except Exception as exc:
        raise GeminiError("Invalid Base64 image data.") from exc

    if raw.startswith(b"\x89PNG\r\n\x1a\n"):
        mime_type = "image/png"

    elif raw.startswith(b"\xff\xd8\xff"):
        mime_type = "image/jpeg"

    elif len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        mime_type = "image/webp"

    elif raw.startswith(b"BM"):
        try:
            from PIL import Image

            with Image.open(io.BytesIO(raw)) as image:
                output = io.BytesIO()
                image.convert("RGB").save(output, format="PNG")
                raw = output.getvalue()

            mime_type = "image/png"

        except Exception as exc:
            raise GeminiError("Could not convert BMP image.") from exc

    else:
        raise GeminiError("Unsupported image format.")

    return {
        "inline_data": {
            "mime_type": mime_type,
            "data": base64.b64encode(raw).decode("ascii"),
        }
    }


def _gemini_contents(
    messages: Iterable[dict[str, Any]],
) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    """Convert chat messages, including attached images, into Gemini format."""

    system_parts: list[dict[str, Any]] = []
    contents: list[dict[str, Any]] = []

    for message in messages:
        if not isinstance(message, dict):
            continue

        text = str(message.get("content", "") or "").strip()
        images = message.get("images") or []

        if isinstance(images, str):
            images = [images]

        if not isinstance(images, (list, tuple)):
            images = []

        role = str(message.get("role", "user") or "user").lower()

        if role == "system":
            if text:
                system_parts.append({"text": text})
            continue

        gemini_role = (
            "model"
            if role in {"assistant", "model"}
            else "user"
        )

        parts: list[dict[str, Any]] = []

        if text:
            parts.append({"text": text})

        if gemini_role == "user":
            for image_data in images:
                parts.append(_image_to_gemini_part(image_data))

        if not parts:
            continue

        if contents and contents[-1].get("role") == gemini_role:
            contents[-1]["parts"].extend(parts)
        else:
            contents.append({
                "role": gemini_role,
                "parts": parts,
            })

    system_instruction = (
        {"parts": system_parts}
        if system_parts
        else None
    )

    return system_instruction, contents


class GeminiClient:
    """Gemini text client used for typed chat and safe turn-based fallback."""

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str = DEFAULT_BASE_URL,
        default_model: str = DEFAULT_TEXT_MODEL,
    ):
        self.base_url = base_url.rstrip("/")
        self.default_model = (
            default_model or DEFAULT_TEXT_MODEL
        ).removeprefix("models/")

        self._api_key = (
            api_key
            or os.environ.get("AIHUB_GEMINI_API_KEY")
            or os.environ.get("GEMINI_API_KEY")
            or ""
        ).strip()

        self._last_availability_check = 0.0
        self._availability: bool | None = None

    @property
    def api_key_configured(self) -> bool:
        return bool(self._api_key)

    def api_key_for_live_session(self) -> str:
        """Return the configured key only to the in-process Live worker."""
        return self._require_key()

    def set_api_key(self, api_key: str | None) -> None:
        """Replace the in-memory key; persistence belongs to the settings layer."""
        self._api_key = (api_key or "").strip()
        self._availability = None
        self._last_availability_check = 0.0

    def _require_key(self) -> str:
        if not self._api_key:
            raise GeminiError(
                "Gemini API key is not configured. Add a free Gemini "
                "Developer API key in Settings; the app will not send "
                "any chat or microphone audio until you do."
            )

        return self._api_key

    def _url(
        self,
        path: str,
        query: dict[str, str] | None = None,
    ) -> str:
        query = query or {}
        suffix = (
            "?" + urllib.parse.urlencode(query)
            if query
            else ""
        )

        return self.base_url + "/" + path.lstrip("/") + suffix

    def _request(
        self,
        path: str,
        *,
        payload: dict[str, Any] | None = None,
        timeout: int = 75,
        query: dict[str, str] | None = None,
    ):
        key = self._require_key()

        data = (
            json.dumps(payload, ensure_ascii=False).encode("utf-8")
            if payload is not None
            else None
        )

        request = urllib.request.Request(
            self._url(path, query),
            data=data,
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json, text/event-stream",
                "x-goog-api-key": key,
            },
            method="POST" if payload is not None else "GET",
        )

        # Gemini may briefly return 503 during model overload. Retry only
        # transient server failures, with a short bounded backoff.
        for attempt, delay in enumerate((0.0, 1.0, 2.0), start=1):
            if delay:
                time.sleep(delay)
            try:
                return urllib.request.urlopen(request, timeout=timeout)
            except urllib.error.HTTPError as exc:
                detail = _error_message(exc.read())

                if exc.code in {500, 502, 503, 504} and attempt < 3:
                    continue

                if exc.code in {401, 403}:
                    raise GeminiError(
                        f"Gemini rejected this API key ({detail}). "
                        "Check the key and its API access."
                    ) from exc

                if exc.code == 429:
                    raise GeminiError(
                        "Gemini free-tier quota is currently exhausted. "
                        f"Try again later. ({detail})"
                    ) from exc

                if exc.code in {500, 502, 503, 504}:
                    raise GeminiError(
                        f"Gemini is temporarily unavailable (HTTP {exc.code}) "
                        "after 3 attempts. Wait briefly and try again. "
                        f"({detail})"
                    ) from exc

                raise GeminiError(
                    f"Gemini returned HTTP {exc.code}: {detail}"
                ) from exc

            except urllib.error.URLError as exc:
                raise GeminiError(
                    "Could not reach Gemini. Check your internet connection. "
                    f"Details: {exc.reason}"
                ) from exc

            except TimeoutError as exc:
                raise GeminiError(
                    "Gemini took too long to respond. "
                    "Try again or use a shorter request."
                ) from exc

    def is_available(self) -> bool:
        """Validate the configured key, caching the result briefly."""

        if not self.api_key_configured:
            return False

        now = time.monotonic()

        if (
            self._availability is not None
            and now - self._last_availability_check < 30
        ):
            return self._availability

        try:
            self.list_models(timeout=8)
            self._availability = True

        except GeminiError:
            self._availability = False

        self._last_availability_check = now

        return bool(self._availability)

    def list_models(self, timeout: int = 12) -> list[str]:
        """List models available to the key."""

        try:
            with self._request("models", timeout=timeout) as response:
                body = json.loads(response.read().decode("utf-8"))

        except GeminiError:
            raise

        except Exception as exc:
            raise GeminiError(
                f"Could not read Gemini's model list: {exc}"
            ) from exc

        models: list[str] = []

        for model in body.get("models", []) if isinstance(body, dict) else []:
            if not isinstance(model, dict):
                continue

            methods = {
                str(item)
                for item in model.get("supportedGenerationMethods", [])
            }

            name = str(model.get("name", "")).removeprefix("models/")

            if name and (
                not methods or "generateContent" in methods
            ):
                models.append(name)

        return models

    def _payload(
        self,
        messages: list[dict[str, Any]],
        *,
        fast_voice: bool,
    ) -> dict[str, Any]:

        system_instruction, contents = _gemini_contents(messages)

        if not contents:
            raise GeminiError(
                "There is no user message to send to Gemini."
            )

        generation_config: dict[str, Any] = {
            "temperature": 0.55 if fast_voice else 0.7,
            "topP": 0.9,
            "maxOutputTokens": 260 if fast_voice else 1024,
        }

        payload: dict[str, Any] = {
            "contents": contents,
            "generationConfig": generation_config,
        }

        if system_instruction:
            payload["systemInstruction"] = system_instruction

        return payload

    @staticmethod
    def _model_name(
        model: str | None,
        default: str,
    ) -> str:

        chosen = (
            model or default or DEFAULT_TEXT_MODEL
        ).strip().removeprefix("models/")

        if not chosen:
            raise GeminiError("Choose a Gemini model first.")

        return chosen

    def _stream_response(
        self,
        response,
        on_token: Callable[[str], None] | None,
    ) -> str:
        """Parse the small SSE subset produced by streamGenerateContent."""

        output = ""
        event_lines: list[str] = []

        def consume_event(lines: list[str]) -> None:
            nonlocal output

            data_lines = [
                line[5:].strip()
                for line in lines
                if line.startswith("data:")
            ]

            if not data_lines:
                return

            raw = "\n".join(data_lines)

            if raw in {"[DONE]", ""}:
                return

            try:
                frame = json.loads(raw)
            except ValueError:
                return

            text = _extract_text(frame)

            if not text:
                return

            delta = (
                text[len(output):]
                if text.startswith(output)
                else text
            )

            if delta:
                output += delta

                if on_token:
                    on_token(delta)

        for raw_line in response:
            line = raw_line.decode(
                "utf-8", errors="replace"
            ).rstrip("\r\n")

            if not line:
                consume_event(event_lines)
                event_lines = []
            else:
                event_lines.append(line)

        consume_event(event_lines)

        return output.strip()

    def chat(
        self,
        model: str | None,
        messages: list[dict[str, Any]],
        timeout: int = 120,
        on_token: Callable[[str], None] | None = None,
        fast_voice: bool = False,
    ) -> str:
        """Generate a response, streaming text to on_token when supplied."""

        selected_model = self._model_name(
            model,
            self.default_model,
        )

        payload = self._payload(
            messages,
            fast_voice=fast_voice,
        )

        try:
            if callable(on_token):
                with self._request(
                    f"models/{urllib.parse.quote(selected_model, safe='.-_')}:streamGenerateContent",
                    payload=payload,
                    timeout=min(
                        timeout,
                        75 if fast_voice else timeout,
                    ),
                    query={"alt": "sse"},
                ) as response:

                    answer = self._stream_response(
                        response,
                        on_token,
                    )

            else:
                with self._request(
                    f"models/{urllib.parse.quote(selected_model, safe='.-_')}:generateContent",
                    payload=payload,
                    timeout=min(
                        timeout,
                        75 if fast_voice else timeout,
                    ),
                ) as response:

                    answer = _extract_text(
                        json.loads(
                            response.read().decode("utf-8")
                        )
                    ).strip()

        except GeminiError:
            raise

        except Exception as exc:
            raise GeminiError(
                f"Gemini response could not be processed: {exc}"
            ) from exc

        if not answer:
            raise GeminiError(
                "Gemini returned no text. The request may have been "
                "blocked by safety settings or the model may be unavailable."
            )

        self._availability = True
        self._last_availability_check = time.monotonic()

        return answer
