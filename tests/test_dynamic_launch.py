import importlib.util
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[1] / "ai_desktop_hub" / "services" / "system_services.py"
SPEC = importlib.util.spec_from_file_location("tsuki_dynamic_launch_under_test", SOURCE)
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)
WindowsActions = MODULE.WindowsActions

class DynamicLaunchTests(unittest.TestCase):
    def test_youtube_music_does_not_open_regular_youtube(self):
        with patch("webbrowser.open", return_value=True) as browser:
            handled, reply = WindowsActions().run_phrase("افتحلي اليوتيوب ميوزك")
        self.assertTrue(handled, reply)
        browser.assert_called_once_with("https://music.youtube.com/")
        self.assertIn("YouTube Music", reply)

    def test_english_youtube_music(self):
        with patch("webbrowser.open", return_value=True) as browser:
            handled, reply = WindowsActions().run_phrase("open YouTube Music")
        self.assertTrue(handled, reply)
        browser.assert_called_once_with("https://music.youtube.com/")

    def test_unknown_target_reports_not_installed_without_opening_web(self):
        with patch.object(WindowsActions, "_find_start_menu_shortcut", return_value=None), \
             patch.object(WindowsActions, "_find_registered_app", return_value=None), \
             patch("webbrowser.open", return_value=True) as browser:
            handled, reply = WindowsActions().run_phrase("open Nova Photo Editor")
        self.assertTrue(handled, reply)
        browser.assert_not_called()
        self.assertIn("couldn't find an installed app", reply.lower())
        self.assertNotIn("permission", reply.lower())

    def test_arabic_verb_foto_is_launch_intent(self):
        self.assertEqual(WindowsActions._extract_launch_target("فوت ايبك قيمز"), "epic games")

if __name__ == "__main__":
    unittest.main()
