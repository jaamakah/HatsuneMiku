import importlib.util
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[1] / "ai_desktop_hub" / "services" / "system_services.py"
SPEC = importlib.util.spec_from_file_location("tsuki_youtube_alias_under_test", SOURCE)
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)
WindowsActions = MODULE.WindowsActions


class YouTubeArabicAliasTests(unittest.TestCase):
    def test_arabic_definite_article_normalizes(self):
        self.assertEqual(WindowsActions.normalize_command_text("اليوتيوب"), "youtube")
        self.assertEqual(WindowsActions.normalize_command_text("افتح اليوتيوب"), "افتح youtube")

    def test_open_phrase_variants(self):
        cases = [
            "افتح اليوتيوب",
            "افتحلي اليوتيوب",
            "فوت ع اليوتيوب",
            "افتح موقع اليوتيوب",
            "Open YouTube",
        ]
        for phrase in cases:
            with self.subTest(phrase=phrase), patch("webbrowser.open", return_value=True) as browser:
                handled, reply = WindowsActions().run_phrase(phrase)
                self.assertTrue(handled, (phrase, reply))
                self.assertIn("YouTube", reply)
                browser.assert_called_once_with("https://www.youtube.com")


if __name__ == "__main__":
    unittest.main()
