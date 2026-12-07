import importlib.util
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[1] / "ai_desktop_hub" / "services" / "system_services.py"
SPEC = importlib.util.spec_from_file_location("tsuki_universal_app_launch_test", SOURCE)
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)
WindowsActions = MODULE.WindowsActions


class UniversalAppLaunchTests(unittest.TestCase):
    def test_youtube_music_english_with_browser_suffix(self):
        with patch("webbrowser.open", return_value=True) as browser:
            handled, reply = WindowsActions().run_phrase("open YouTube Music on Google")
        self.assertTrue(handled, reply)
        self.assertIn("YouTube Music", reply)
        browser.assert_called_once_with("https://music.youtube.com/")

    def test_youtube_music_arabic_bilingual_browser_suffix(self):
        with patch("webbrowser.open", return_value=True) as browser:
            handled, reply = WindowsActions().run_phrase("افتح يوتيوب ميوزك ع قوقل")
        self.assertTrue(handled, reply)
        self.assertIn("YouTube Music", reply)
        browser.assert_called_once_with("https://music.youtube.com/")

    def test_arabic_foto_epic_games_maps_to_target(self):
        self.assertEqual(WindowsActions._extract_launch_target("فوت ايبك قيمز"), "epic games")

    def test_windows_start_apps_finds_packaged_app(self):
        records = [
            {"Name": "Photos", "AppID": "Microsoft.Windows.Photos_8wekyb3d8bbwe!App"},
            {"Name": "Epic Games Launcher", "AppID": "EpicGamesLauncher.App"},
        ]
        with patch.object(WindowsActions, "_get_start_apps", return_value=records):
            # This finder only uses the Windows Start catalogue. Mock platform check for the isolated test.
            with patch.object(MODULE.os, "name", "nt"):
                match = WindowsActions._find_start_apps_app("Epic Games Launcher")
        self.assertIsNotNone(match)
        self.assertEqual(match[1], "Epic Games Launcher")
        self.assertEqual(match[0], r"shell:AppsFolder\EpicGamesLauncher.App")

    def test_unknown_installed_app_launch_uses_discovered_entry(self):
        actions = WindowsActions()
        discovered = (r"shell:AppsFolder\Example.VendorApp_123!App", "Example Vendor App")
        with patch.object(actions, "_find_start_menu_shortcut", return_value=None), \
             patch.object(actions, "_find_start_apps_app", return_value=discovered), \
             patch.object(actions, "_find_registered_app", return_value=None), \
             patch.object(actions, "_launch_found_item") as launch:
            handled, reply = actions.run_phrase("open Example Vendor App")
        self.assertTrue(handled, reply)
        self.assertIn("Example Vendor App", reply)
        launch.assert_called_once_with(discovered[0])

    def test_unknown_target_never_returns_fake_permission_refusal(self):
        with patch.object(WindowsActions, "_find_start_menu_shortcut", return_value=None), \
             patch.object(WindowsActions, "_find_start_apps_app", return_value=None), \
             patch.object(WindowsActions, "_find_registered_app", return_value=None), \
             patch("webbrowser.open", return_value=True):
            handled, reply = WindowsActions().run_phrase("open imaginary app name")
        self.assertTrue(handled, reply)
        self.assertNotIn("permission", reply.lower())

    def test_question_about_app_does_not_launch(self):
        with patch("webbrowser.open") as browser:
            handled, _ = WindowsActions().run_phrase("What is YouTube Music?")
        self.assertFalse(handled)
        browser.assert_not_called()

    def test_open_roblox_uses_installed_app_action_not_google_search(self):
        with patch.object(WindowsActions, "open_roblox", return_value=None) as launcher, \
             patch("webbrowser.open") as browser:
            handled, reply = WindowsActions().run_phrase("open Roblox")
        self.assertTrue(handled, reply)
        self.assertIn("Roblox", reply)
        launcher.assert_called_once()
        browser.assert_not_called()

    def test_unknown_app_name_does_not_become_google_search(self):
        with patch.object(WindowsActions, "_find_start_menu_shortcut", return_value=None), \
             patch.object(WindowsActions, "_find_start_apps_app", return_value=None), \
             patch.object(WindowsActions, "_find_registered_app", return_value=None), \
             patch("webbrowser.open") as browser:
            handled, reply = WindowsActions().run_phrase("open Imaginary Desktop App")
        self.assertTrue(handled, reply)
        self.assertIn("not found", reply.lower())
        browser.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
