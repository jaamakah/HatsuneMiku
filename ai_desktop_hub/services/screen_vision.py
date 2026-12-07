
"""
Rias Screen Vision
Captures desktop screenshots and analyzes visible interface elements.

This module:
- Captures the current screen
- Sends screenshots to Gemini for visual analysis
- Converts image coordinates to real screen coordinates
- Builds structured visual-analysis requests
- Validates elements returned by the vision model

It does not execute mouse or keyboard actions.
"""

from __future__ import annotations

import json
from typing import Any

from ai_desktop_hub.services.computer_use import ComputerUse


class ScreenVisionError(RuntimeError):
    pass


class ScreenVision:

    SUPPORTED_TYPES = {
        "button",
        "text_field",
        "search_field",
        "checkbox",
        "radio_button",
        "menu",
        "link",
        "tab",
        "icon",
        "window",
        "text",
        "other",
    }

    def __init__(self, computer: ComputerUse | None = None):
        self.computer = computer or ComputerUse()

    def capture(self) -> dict[str, Any]:
        """Capture the screen and prepare its image data."""

        screenshot = self.computer.capture_screen(
            image_format="PNG"
        )

        screen = self.computer.screen_size()

        return {
            "mime_type": screenshot["mime_type"],
            "data_base64": screenshot["data_base64"],
            "image_width": screenshot["width"],
            "image_height": screenshot["height"],
            "screen_width": screen["width"],
            "screen_height": screen["height"],
        }

    def build_analysis_request(self) -> dict[str, Any]:
        """Build a structured visual-analysis request."""

        screenshot = self.capture()

        prompt = """
You are Rias Screen Vision.

Analyze the supplied Windows desktop screenshot.

Identify visible interface elements such as:
- Buttons
- Text fields
- Search fields
- Menus
- Tabs
- Links
- Checkboxes
- Windows
- Important text

Return ONLY valid JSON using this structure:

{
  "screen_summary": "Short description of the screen",
  "active_application": "Application name if identifiable",
  "elements": [
    {
      "id": 1,
      "type": "button",
      "label": "Visible button text",
      "x": 100,
      "y": 200,
      "width": 120,
      "height": 40,
      "confidence": 0.95
    }
  ]
}

Coordinate rules:
- Use coordinates relative to the supplied screenshot.
- x and y represent the top-left corner of an element.
- width and height represent its approximate dimensions.
- Do not invent elements that are not visible.
- Use an empty elements array when nothing can be identified.
- Confidence must be between 0 and 1.
- Keep labels short and preserve their visible language.
"""

        return {
            "prompt": prompt,
            "image": {
                "mime_type": screenshot["mime_type"],
                "data_base64": screenshot["data_base64"],
            },
            "image_dimensions": {
                "width": screenshot["image_width"],
                "height": screenshot["image_height"],
            },
            "screen_dimensions": {
                "width": screenshot["screen_width"],
                "height": screenshot["screen_height"],
            },
        }

    def analyze(
        self,
        client: Any,
        model: str,
    ) -> dict[str, Any]:
        """
        Capture the desktop and analyze it using Gemini Vision.

        This method only analyzes the screen.
        It does not execute mouse or keyboard actions.
        """

        request = self.build_analysis_request()

        image_data = request["image"]["data_base64"]
        prompt = request["prompt"]

        messages = [
            {
                "role": "user",
                "content": prompt,
                "images": [image_data],
            }
        ]

        try:
            response = client.chat(model, messages)
            if not isinstance(response, str):
                raise ScreenVisionError("Gemini returned an unexpected response format")
            try:
                return self.validate_analysis(
                    response,
                    image_width=request["image_dimensions"]["width"],
                    image_height=request["image_dimensions"]["height"],
                )
            except ScreenVisionError:
                retry_messages = [{
                    "role": "user",
                    "content": prompt + "\nIMPORTANT: Return exactly one valid JSON object and no introduction, markdown fence, or trailing text. Required keys: screen_summary, active_application, elements.",
                    "images": [image_data],
                }]
                retry_response = client.chat(model, retry_messages)
                if not isinstance(retry_response, str):
                    raise ScreenVisionError("Gemini returned an unexpected response format")
                return self.validate_analysis(
                    retry_response,
                    image_width=request["image_dimensions"]["width"],
                    image_height=request["image_dimensions"]["height"],
                )
        except ScreenVisionError:
            raise
        except Exception as exc:
            raise ScreenVisionError(f"Gemini screen analysis failed: {exc}") from exc

    def validate_analysis(
        self,
        model_response: str | dict[str, Any],
        image_width: int,
        image_height: int,
    ) -> dict[str, Any]:
        """Validate structured output from a vision model."""

        if isinstance(model_response, str):
            response_text = model_response.strip()

            if response_text.startswith("```"):
                lines = response_text.splitlines()

                if lines and lines[0].startswith("```"):
                    lines = lines[1:]

                if lines and lines[-1].strip() == "```":
                    lines = lines[:-1]

                response_text = "\n".join(lines).strip()

            try:
                result = json.loads(response_text)
            except json.JSONDecodeError:
                # Some models prepend a sentence or append a short sign-off.
                # Extract the first balanced JSON object without accepting arbitrary text.
                start = response_text.find("{")
                if start < 0:
                    raise ScreenVisionError("Vision response is not valid JSON")
                depth = 0
                in_string = False
                escaped = False
                end = -1
                for index in range(start, len(response_text)):
                    char = response_text[index]
                    if in_string:
                        if escaped:
                            escaped = False
                        elif char == "\\":
                            escaped = True
                        elif char == '"':
                            in_string = False
                        continue
                    if char == '"':
                        in_string = True
                    elif char == "{":
                        depth += 1
                    elif char == "}":
                        depth -= 1
                        if depth == 0:
                            end = index + 1
                            break
                if end < 0:
                    raise ScreenVisionError("Vision response is not valid JSON")
                try:
                    result = json.loads(response_text[start:end])
                except json.JSONDecodeError as exc:
                    raise ScreenVisionError("Vision response is not valid JSON") from exc
        else:
            result = model_response

        if not isinstance(result, dict):
            raise ScreenVisionError("Invalid analysis structure")

        raw_elements = result.get("elements", [])

        if not isinstance(raw_elements, list):
            raise ScreenVisionError("Elements must be a list")

        elements = []

        for item in raw_elements[:100]:
            if not isinstance(item, dict):
                continue

            try:
                x = int(item["x"])
                y = int(item["y"])
                width = int(item["width"])
                height = int(item["height"])
                confidence = float(item.get("confidence", 0))
            except (KeyError, TypeError, ValueError):
                continue

            if width <= 0 or height <= 0:
                continue

            if x < 0 or y < 0:
                continue

            if x + width > image_width:
                continue

            if y + height > image_height:
                continue

            if not 0 <= confidence <= 1:
                continue

            element_type = str(item.get("type", "other"))

            if element_type not in self.SUPPORTED_TYPES:
                element_type = "other"

            elements.append({
                "id": item.get("id"),
                "type": element_type,
                "label": str(item.get("label", ""))[:200],
                "x": x,
                "y": y,
                "width": width,
                "height": height,
                "confidence": confidence,
            })

        return {
            "screen_summary": str(
                result.get("screen_summary", "")
            )[:500],
            "active_application": str(
                result.get("active_application", "")
            )[:150],
            "elements": elements,
        }

    def to_screen_coordinates(
        self,
        x: int,
        y: int,
        image_width: int,
        image_height: int,
    ) -> tuple[int, int]:
        """Convert screenshot coordinates to desktop coordinates."""

        screen = self.computer.screen_size()

        if image_width <= 0 or image_height <= 0:
            raise ScreenVisionError("Invalid image dimensions")

        if not (
            0 <= x < image_width
            and 0 <= y < image_height
        ):
            raise ScreenVisionError(
                "Image coordinates are outside the screenshot"
            )

        real_x = round(x * screen["width"] / image_width)
        real_y = round(y * screen["height"] / image_height)

        real_x = min(real_x, screen["width"] - 1)
        real_y = min(real_y, screen["height"] - 1)

        return real_x, real_y

    def get_element_center(
        self,
        element: dict[str, Any],
        image_width: int,
        image_height: int,
    ) -> tuple[int, int]:
        """Return the real desktop coordinates of an element center."""

        center_x = element["x"] + element["width"] // 2
        center_y = element["y"] + element["height"] // 2

        return self.to_screen_coordinates(
            center_x,
            center_y,
            image_width,
            image_height,
        )
