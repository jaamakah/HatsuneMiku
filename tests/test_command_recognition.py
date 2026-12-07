import importlib.util
import sys
import unittest
import os
from pathlib import Path
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[1] / "ai_desktop_hub" / "services" / "system_services.py"
SPEC = importlib.util.spec_from_file_location("tsuki_command_services_under_test", SOURCE)
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)
WindowsActions = MODULE.WindowsActions


class VoiceCommandTests(unittest.TestCase):
    def test_dialect_open_verb_and_epic_games_alias(self):
        self.assertEqual(WindowsActions._extract_launch_target("فوت ايبك قيمز"), "epic games")
        self.assertEqual(WindowsActions._extract_launch_target("افتح ايبيك جيمز"), "epic games")

    def test_arabic_definite_article_and_feminine_open_verb(self):
        self.assertEqual(WindowsActions._extract_launch_target("افتحي الانستقرام"), "instagram")

    def test_epic_games_action_runs(self):
        with patch.object(WindowsActions, "open_epic_games_launcher") as launch:
            handled, reply = WindowsActions().run_phrase("فوت ايبك قيمز")
        self.assertTrue(handled)
        self.assertIn("Epic Games Launcher", reply)
        launch.assert_called_once()

    def test_known_typos_and_multiple_apps(self):
        with patch("webbrowser.open", return_value=True) as browser:
            handled, reply = WindowsActions().run_phrase("Open YouTube, instgram and Gemini")
        self.assertTrue(handled)
        self.assertIn("Instagram", reply)
        self.assertIn("Gemini", reply)
        self.assertEqual(browser.call_count, 3)

    @unittest.skipUnless(os.name == "nt", "Windows Start Menu integration")
    def test_unknown_installed_app_uses_start_menu_search(self):
        fake_shortcut = Path("C:/fake/Adobe Photoshop.lnk")
        with patch.object(WindowsActions, "_find_start_menu_shortcut", return_value=(fake_shortcut, "Adobe Photoshop")), \
             patch.object(MODULE.os, "startfile") as launch:
            handled, reply = WindowsActions().run_phrase("افتح فوتوشوب")
        self.assertTrue(handled)
        self.assertIn("Adobe Photoshop", reply)
        launch.assert_called_once()

    def test_sensitive_request_does_not_open_anything(self):
        with patch("webbrowser.open", return_value=True) as browser:
            handled, reply = WindowsActions().run_phrase("افتح YouTube ثم احذف كل الملفات")
        self.assertTrue(handled)
        self.assertIn("حساس", reply)
        browser.assert_not_called()


if __name__ == "__main__":
    unittest.main()
