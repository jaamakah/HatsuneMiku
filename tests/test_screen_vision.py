import base64
import sys
import types
import unittest
from unittest.mock import patch

# ScreenVision itself is platform-independent. Stub desktop libraries so these
# unit tests also run in headless CI environments without an X11 display.
_fake_pyautogui = types.ModuleType("pyautogui")
_fake_pyautogui.FAILSAFE = True
_fake_pyautogui.PAUSE = 0.15
_fake_pyautogui.size = lambda: (1600, 1000)
_fake_pygetwindow = types.ModuleType("pygetwindow")
with patch.dict(sys.modules, {"pyautogui": _fake_pyautogui, "pygetwindow": _fake_pygetwindow}):
    from ai_desktop_hub.services.screen_vision import ScreenVision, ScreenVisionError


class FakeComputer:
    def capture_screen(self, image_format=None):
        assert image_format == "PNG"
        return {
            "mime_type": "image/png",
            "data_base64": base64.b64encode(b"fake-png").decode("ascii"),
            "width": 800,
            "height": 500,
        }

    def screen_size(self):
        return {"width": 1600, "height": 1000}


class FakeGemini:
    def chat(self, model, messages):
        assert model == "gemini-test-model"
        assert messages[0]["images"]
        return (
            '{"screen_summary":"Desktop","active_application":"Notepad",'
            '"elements":[{"id":1,"type":"button","label":"Save",'
            '"x":100,"y":50,"width":80,"height":30,"confidence":0.9}]}'
        )


class ScreenVisionTests(unittest.TestCase):
    def setUp(self):
        self.vision = ScreenVision(FakeComputer())

    def test_capture_includes_image_and_desktop_dimensions(self):
        result = self.vision.capture()
        self.assertEqual(result["image_width"], 800)
        self.assertEqual(result["screen_width"], 1600)
        self.assertTrue(result["data_base64"])

    def test_analyze_uses_supplied_gemini_client(self):
        result = self.vision.analyze(FakeGemini(), "gemini-test-model")
        self.assertEqual(result["active_application"], "Notepad")
        self.assertEqual(result["elements"][0]["label"], "Save")

    def test_coordinate_scaling_accounts_for_capture_resize(self):
        self.assertEqual(self.vision.to_screen_coordinates(400, 250, 800, 500), (800, 500))
        element = {"x": 100, "y": 50, "width": 80, "height": 30}
        self.assertEqual(self.vision.get_element_center(element, 800, 500), (280, 130))

    def test_accepts_markdown_fenced_json(self):
        response = '```json\n{"screen_summary":"Desktop","active_application":"Explorer","elements":[]}\n```'
        result = self.vision.validate_analysis(response, 800, 500)
        self.assertEqual(result["active_application"], "Explorer")

    def test_extracts_json_after_short_intro(self):
        response = 'Here is the analysis:\n{"screen_summary":"Desktop","active_application":"Chrome","elements":[]}\nDone.'
        result = self.vision.validate_analysis(response, 800, 500)
        self.assertEqual(result["active_application"], "Chrome")

    def test_invalid_first_response_triggers_one_retry(self):
        class RetryGemini:
            def __init__(self):
                self.calls = 0

            def chat(self, model, messages):
                self.calls += 1
                if self.calls == 1:
                    return "I can see the desktop."
                return '{"screen_summary":"Desktop","active_application":"Settings","elements":[]}'

        client = RetryGemini()
        result = self.vision.analyze(client, "gemini-test-model")
        self.assertEqual(client.calls, 2)
        self.assertEqual(result["active_application"], "Settings")

    def test_invalid_json_is_rejected(self):
        with self.assertRaises(ScreenVisionError):
            self.vision.validate_analysis("not json", 800, 500)


if __name__ == "__main__":
    unittest.main()
