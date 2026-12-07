from __future__ import annotations

import json
import urllib.request
import urllib.error
from typing import Any


class ChromeCDPError(RuntimeError):
    pass


class ChromeController:
    """
    Small, constrained Chrome DevTools Protocol client.

    Chrome must be started with:
      chrome.exe --remote-debugging-port=9222 --user-data-dir="%LOCALAPPDATA%\\HatsuneMikuChrome"

    Keep the debugging endpoint bound to localhost and use a dedicated browser
    profile. This class intentionally exposes fixed operations, not arbitrary JS.
    """

    def __init__(self, host: str = "127.0.0.1", port: int = 9222, timeout: float = 4.0):
        self.base = f"http://{host}:{int(port)}"
        self.timeout = float(timeout)

    def _get_json(self, path: str) -> Any:
        request = urllib.request.Request(self.base + path, headers={"Accept": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except Exception as exc:
            raise ChromeCDPError(
                "Chrome DevTools is unavailable. Start Chrome with remote debugging enabled."
            ) from exc

    def list_tabs(self) -> list[dict]:
        return [
            tab for tab in self._get_json("/json")
            if tab.get("type") == "page" and tab.get("webSocketDebuggerUrl")
        ]

    def find_tab(self, url_contains: str = "") -> dict:
        tabs = self.list_tabs()
        needle = str(url_contains or "").casefold()
        if needle:
            tabs = [tab for tab in tabs if needle in str(tab.get("url", "")).casefold()]
        if not tabs:
            raise ChromeCDPError("No matching Chrome tab was found.")
        return tabs[0]

    def _evaluate(self, tab: dict, expression: str) -> Any:
        # websocket-client is a small dependency; no websocket URL is accepted from callers.
        try:
            import websocket
        except ImportError as exc:
            raise ChromeCDPError("Install websocket-client to enable Chrome control.") from exc
        ws_url = str(tab.get("webSocketDebuggerUrl", ""))
        if not ws_url.startswith("ws://127.0.0.1:") and not ws_url.startswith("ws://localhost:"):
            raise ChromeCDPError("Refusing a non-local Chrome debugging socket.")
        ws = websocket.create_connection(ws_url, timeout=self.timeout, suppress_origin=True)
        try:
            ws.send(json.dumps({
                "id": 1,
                "method": "Runtime.evaluate",
                "params": {
                    "expression": expression,
                    "returnByValue": True,
                    "awaitPromise": True,
                },
            }))
            while True:
                message = json.loads(ws.recv())
                if message.get("id") != 1:
                    continue
                if "error" in message:
                    raise ChromeCDPError(str(message["error"]))
                result = message.get("result", {}).get("result", {})
                if result.get("subtype") == "error":
                    raise ChromeCDPError(result.get("description", "Page evaluation failed."))
                return result.get("value")
        finally:
            ws.close()

    def page_summary(self, url_contains: str = "") -> dict:
        tab = self.find_tab(url_contains)
        data = self._evaluate(tab, """(() => ({
          title: document.title,
          url: location.href,
          ready: document.readyState,
          visibleText: (document.body?.innerText || '').slice(0, 5000)
        }))()""")
        return data if isinstance(data, dict) else {}

    def click_button_by_text(self, text: str, url_contains: str = "") -> dict:
        """Click a visible button or button-like control by exact/contained accessible text."""
        needle = json.dumps(str(text or "").strip())
        if needle == '""':
            raise ValueError("Button text is required.")
        expression = f"""(() => {{
          const needle = {needle}.toLocaleLowerCase();
          const visible = el => {{
            const r = el.getBoundingClientRect(), s = getComputedStyle(el);
            return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none';
          }};
          const candidates = [...document.querySelectorAll('button,[role="button"],input[type="button"],input[type="submit"]')];
          const el = candidates.find(node => visible(node) &&
            ((node.innerText || node.getAttribute('aria-label') || node.value || '').trim().toLocaleLowerCase() === needle));
          if (!el) return {{ok:false, reason:'button_not_found'}};
          el.click();
          return {{ok:true, label:(el.innerText || el.getAttribute('aria-label') || el.value || '').trim()}};
        }})()"""
        tab = self.find_tab(url_contains)
        result = self._evaluate(tab, expression)
        if not isinstance(result, dict) or not result.get("ok"):
            raise ChromeCDPError("The requested visible button was not found.")
        return result

    def youtube_play_pause(self, play: bool = True) -> dict:
        """Use YouTube's own player API when present, then verify the resulting state."""
        tab = self.find_tab("youtube.com")
        expression = f"""(() => {{
          const video = document.querySelector('video');
          if (!video) return {{ok:false, reason:'video_not_found'}};
          if ({'true' if play else 'false'}) video.play();
          else video.pause();
          return new Promise(resolve => setTimeout(() => resolve({{
            ok: ({'true' if play else 'false'}) ? !video.paused : video.paused,
            paused: video.paused,
            currentTime: video.currentTime,
            title: document.title
          }}), 350));
        }})()"""
        result = self._evaluate(tab, expression)
        if not isinstance(result, dict) or not result.get("ok"):
            raise ChromeCDPError("YouTube did not confirm the requested playback state.")
        return result
