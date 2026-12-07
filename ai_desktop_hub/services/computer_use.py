
"""
Rias Computer Use
Windows desktop interaction layer.

Capabilities:
- Capture the screen
- List and activate windows
- Mouse click, double click, move, drag and scroll
- Keyboard input and shortcuts
- Return screenshots as PNG bytes or Base64

Safety:
- No shell or terminal command execution
- Destructive shortcuts require explicit confirmation
- PyAutoGUI fail-safe remains enabled
"""

from __future__ import annotations

import base64
import io
import time
from dataclasses import dataclass
from typing import Any, Optional

import pyautogui
import pygetwindow as gw


# Keep the emergency mouse-corner stop enabled.
pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.15


class ComputerUseError(Exception):
    """Raised when a desktop operation cannot be completed."""


@dataclass
class WindowInfo:
    title: str
    left: int
    top: int
    width: int
    height: int
    is_active: bool


class ComputerUse:
    """
    Desktop interaction controller for Rias.

    Create:
        computer = ComputerUse()

    Screenshot:
        image = computer.capture_screen()

    Mouse:
        computer.click(500, 300)

    Keyboard:
        computer.type_text("Hello")

    Windows:
        computer.activate_window("Notepad")
    """

    BLOCKED_SHORTCUTS = {
        ("alt", "f4"),
        ("ctrl", "alt", "delete"),
        ("ctrl", "shift", "delete"),
        ("win", "r"),
    }

    def __init__(
        self,
        screenshot_max_width: int = 1600,
        screenshot_max_height: int = 1000,
    ):
        self.screenshot_max_width = screenshot_max_width
        self.screenshot_max_height = screenshot_max_height

        self.screen_width, self.screen_height = pyautogui.size()

    # ---------------------------------------------------------
    # SCREEN VISION
    # ---------------------------------------------------------

    def capture_screen(self, image_format: str | None = None, *, resize: bool = True):
        """
        Capture the current desktop.

        With no image_format, return a PIL Image for backwards compatibility.
        When image_format is supplied (for example "PNG"), return a dictionary
        containing MIME type, dimensions, and Base64-encoded image data.
        """
        try:
            image = pyautogui.screenshot()
            # Preserve the exact captured pixel grid for visual desktop control.
            # Resizing can introduce coordinate drift when the model estimates
            # a target location from a reduced image.
            if resize:
                image.thumbnail(
                    (
                        self.screenshot_max_width,
                        self.screenshot_max_height,
                    )
                )

            # Keep the original PIL.Image return behavior for existing callers.
            if image_format is None:
                return image

            normalized_format = str(image_format).strip().upper()
            mime_types = {
                "PNG": "image/png",
                "JPEG": "image/jpeg",
                "JPG": "image/jpeg",
                "WEBP": "image/webp",
            }
            if normalized_format not in mime_types:
                raise ValueError(
                    "Unsupported screenshot format. Use PNG, JPEG, or WEBP."
                )

            output = io.BytesIO()
            save_format = "JPEG" if normalized_format == "JPG" else normalized_format

            # JPEG does not support transparency.
            if save_format == "JPEG" and image.mode not in ("RGB", "L"):
                image = image.convert("RGB")

            image.save(output, format=save_format)
            image_bytes = output.getvalue()

            return {
                "mime_type": mime_types[normalized_format],
                "width": image.width,
                "height": image.height,
                "data_base64": base64.b64encode(image_bytes).decode("ascii"),
            }

        except ComputerUseError:
            raise
        except Exception as exc:
            raise ComputerUseError(
                f"Screen capture failed: {exc}"
            ) from exc

    def capture_screen_bytes(self) -> bytes:
        """Capture the screen and return PNG bytes."""
        image = self.capture_screen()

        output = io.BytesIO()
        image.save(output, format="PNG")

        return output.getvalue()

    def capture_screen_base64(self) -> str:
        """Capture the screen and return Base64 PNG data."""
        image_bytes = self.capture_screen_bytes()

        return base64.b64encode(
            image_bytes
        ).decode("utf-8")

    def get_screen_size(self) -> dict[str, int]:
        width, height = pyautogui.size()

        return {
            "width": width,
            "height": height,
        }

    def screen_size(self) -> dict[str, int]:
        """Compatibility alias used by ScreenVision."""
        return self.get_screen_size()

    def get_mouse_position(self) -> dict[str, int]:
        position = pyautogui.position()

        return {
            "x": position.x,
            "y": position.y,
        }

    # ---------------------------------------------------------
    # WINDOWS
    # ---------------------------------------------------------

    def get_windows(self) -> list[dict[str, Any]]:
        """Return visible windows with their positions."""
        results = []

        try:
            active = gw.getActiveWindow()
            active_title = active.title if active else None

            for window in gw.getAllWindows():
                title = window.title.strip()

                if not title:
                    continue

                if window.width <= 0 or window.height <= 0:
                    continue

                results.append(
                    {
                        "title": title,
                        "left": window.left,
                        "top": window.top,
                        "width": window.width,
                        "height": window.height,
                        "is_active": title == active_title,
                    }
                )

            return results

        except Exception as exc:
            raise ComputerUseError(
                f"Could not list windows: {exc}"
            ) from exc

    def list_windows(self) -> list[dict[str, Any]]:
        """Compatibility API used by Gemini Live desktop tools."""
        return self.get_windows()

    def get_active_window(self) -> Optional[dict[str, Any]]:
        """Return information about the active window."""
        try:
            window = gw.getActiveWindow()

            if window is None:
                return None

            return {
                "title": window.title,
                "left": window.left,
                "top": window.top,
                "width": window.width,
                "height": window.height,
            }

        except Exception as exc:
            raise ComputerUseError(
                f"Could not get active window: {exc}"
            ) from exc

    def activate_window(
        self,
        title: str,
        wait_after: float = 0.5,
    ) -> bool:
        """
        Activate a window using part of its title.

        Example:
            activate_window("Notepad")
        """
        if not title or not title.strip():
            raise ValueError("Window title cannot be empty")

        try:
            matches = gw.getWindowsWithTitle(title)

            if not matches:
                return False

            window = matches[0]

            if window.isMinimized:
                window.restore()

            window.activate()
            time.sleep(max(0, wait_after))

            active = gw.getActiveWindow()

            return bool(
                active and active.title == window.title
            )

        except Exception as exc:
            raise ComputerUseError(
                f"Could not activate window: {exc}"
            ) from exc

    # ---------------------------------------------------------
    # MOUSE
    # ---------------------------------------------------------

    def _validate_coordinates(self, x: int, y: int):
        if not isinstance(x, int) or not isinstance(y, int):
            raise ValueError("Coordinates must be integers")

        if not (0 <= x < self.screen_width):
            raise ValueError("X coordinate is outside the screen")

        if not (0 <= y < self.screen_height):
            raise ValueError("Y coordinate is outside the screen")

    def click(
        self,
        x: int,
        y: int,
        button: str = "left",
        clicks: int = 1,
        interval: float = 0.1,
    ) -> dict[str, Any]:
        """Click a screen position."""
        self._validate_coordinates(x, y)

        if button not in ("left", "right", "middle"):
            raise ValueError("Unsupported mouse button")

        if clicks < 1 or clicks > 3:
            raise ValueError("Clicks must be between 1 and 3")

        try:
            pyautogui.click(
                x=x,
                y=y,
                button=button,
                clicks=clicks,
                interval=interval,
            )

            return {
                "success": True,
                "action": "click",
                "x": x,
                "y": y,
                "button": button,
                "clicks": clicks,
            }

        except Exception as exc:
            raise ComputerUseError(
                f"Click failed: {exc}"
            ) from exc

    def double_click(self, x: int, y: int):
        return self.click(x, y, clicks=2)

    def move_mouse(
        self,
        x: int,
        y: int,
        duration: float = 0.2,
    ):
        self._validate_coordinates(x, y)

        pyautogui.moveTo(
            x,
            y,
            duration=max(0, duration),
        )

        return {
            "success": True,
            "action": "move_mouse",
            "x": x,
            "y": y,
        }

    def scroll(
        self,
        amount: int,
        x: Optional[int] = None,
        y: Optional[int] = None,
    ):
        """Scroll vertically. Positive means up."""
        if x is not None and y is not None:
            self._validate_coordinates(x, y)
            pyautogui.moveTo(x, y)

        pyautogui.scroll(amount)

        return {
            "success": True,
            "action": "scroll",
            "amount": amount,
        }

    def drag(
        self,
        start_x: int,
        start_y: int,
        end_x: int,
        end_y: int,
        duration: float = 0.5,
    ):
        self._validate_coordinates(start_x, start_y)
        self._validate_coordinates(end_x, end_y)

        pyautogui.moveTo(start_x, start_y)
        pyautogui.dragTo(
            end_x,
            end_y,
            duration=max(0.1, duration),
            button="left",
        )

        return {
            "success": True,
            "action": "drag",
            "start": [start_x, start_y],
            "end": [end_x, end_y],
        }

    # ---------------------------------------------------------
    # KEYBOARD
    # ---------------------------------------------------------

    def type_text(
        self,
        text: str,
        interval: float = 0.02,
    ):
        """Type text into the currently focused control."""
        if not isinstance(text, str):
            raise ValueError("Text must be a string")

        if len(text) > 10000:
            raise ValueError("Text is too long")

        try:
            pyautogui.write(
                text,
                interval=max(0, interval),
            )

            return {
                "success": True,
                "action": "type_text",
                "characters": len(text),
            }

        except Exception as exc:
            raise ComputerUseError(
                f"Typing failed: {exc}"
            ) from exc

    def press(self, key: str):
        """Press one keyboard key."""
        if not isinstance(key, str) or not key.strip():
            raise ValueError("Key cannot be empty")

        pyautogui.press(key)

        return {
            "success": True,
            "action": "press",
            "key": key,
        }

    def press_key(self, key: str, confirmed: bool = False) -> dict[str, Any]:
        """Press one allow-listed key; Enter/Delete require explicit confirmation."""
        normalized = str(key or "").strip().lower()
        allowed = {
            "tab", "escape", "backspace", "home", "end", "pageup", "pagedown",
            "up", "down", "left", "right", "space", "f5", "f6", "f7", "f8",
            "f9", "f10", "f11", "f12", "enter", "delete",
        }
        if normalized not in allowed:
            raise ValueError("This key is not in the desktop-control allow-list.")
        if normalized in {"enter", "delete"} and not confirmed:
            raise ComputerUseError(f"Pressing {normalized.upper()} requires explicit confirmation.")
        try:
            pyautogui.press(normalized)
            return {"success": True, "action": "press_key", "key": normalized}
        except Exception as exc:
            raise ComputerUseError(f"Key press failed: {exc}") from exc

    def hotkey(
        self,
        *keys: str,
        confirmed: bool = False,
    ):
        """
        Execute a keyboard shortcut.

        Certain disruptive shortcuts are blocked unless
        confirmed=True is explicitly supplied.
        """
        normalized = tuple(
            key.lower().strip()
            for key in keys
        )

        if not normalized:
            raise ValueError("At least one key is required")

        if normalized in self.BLOCKED_SHORTCUTS and not confirmed:
            raise ComputerUseError(
                "This shortcut requires explicit confirmation."
            )

        pyautogui.hotkey(*normalized)

        return {
            "success": True,
            "action": "hotkey",
            "keys": list(normalized),
        }

    # ---------------------------------------------------------
    # WAIT AND STATUS
    # ---------------------------------------------------------

    def wait(self, seconds: float = 1.0):
        if seconds < 0 or seconds > 30:
            raise ValueError("Wait must be between 0 and 30 seconds")

        time.sleep(seconds)

        return {
            "success": True,
            "waited": seconds,
        }

    def get_status(self) -> dict[str, Any]:
        """Return current desktop status."""
        return {
            "available": True,
            "screen": self.get_screen_size(),
            "mouse": self.get_mouse_position(),
            "active_window": self.get_active_window(),
            "fail_safe": pyautogui.FAILSAFE,
        }
