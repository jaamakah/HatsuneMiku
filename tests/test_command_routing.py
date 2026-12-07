import importlib.util
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[1] / "ai_desktop_hub" / "services" / "system_services.py"
SPEC = importlib.util.spec_from_file_location("tsuki_combined_actions_test", SOURCE)
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)
WindowsActions = MODULE.WindowsActions

class CommandRoutingTests(unittest.TestCase):
    def test_arabic_open_youtube_music_with_google_suffix(self):
        with patch("webbrowser.open", return_value=True) as browser:
            handled, reply = WindowsActions().run_phrase("افتح YouTube Music على Google")
        self.assertTrue(handled, reply)
        self.assertIn("YouTube Music", reply)
        browser.assert_called_once_with("https://music.youtube.com/")

    def test_english_open_youtube_music_with_google_suffix(self):
        with patch("webbrowser.open", return_value=True) as browser:
            handled, reply = WindowsActions().run_phrase("open YouTube Music on Google")
        self.assertTrue(handled, reply)
        self.assertIn("YouTube Music", reply)
        browser.assert_called_once_with("https://music.youtube.com/")

    def test_direct_exact_alias_when_speech_drops_open_verb(self):
        with patch("webbrowser.open", return_value=True) as browser:
            handled, reply = WindowsActions().run_phrase("YouTube Music on Google")
        self.assertTrue(handled, reply)
        self.assertIn("YouTube Music", reply)
        browser.assert_called_once_with("https://music.youtube.com/")

    def test_arabic_spoken_open_phrase(self):
        self.assertEqual(WindowsActions._extract_launch_target("بدي فوت ع YouTube Music"), "youtube music")

    def test_fortnite_alias_spelling(self):
        self.assertEqual(WindowsActions._extract_launch_target("فوت ايبك قيمز"), "epic games")


    def test_arabic_pause_music_routes_to_local_media_broker(self):
        with patch.object(WindowsActions, "media_action") as media:
            handled, reply = WindowsActions().run_phrase("وقف الموسيقى")
        self.assertTrue(handled, reply)
        self.assertIn("إيقاف مؤقت", reply)
        media.assert_called_once_with("pause")

    def test_english_next_track_routes_to_local_media_broker(self):
        with patch.object(WindowsActions, "media_action") as media:
            handled, reply = WindowsActions().run_phrase("next track")
        self.assertTrue(handled, reply)
        self.assertIn("next track", reply)
        media.assert_called_once_with("next")

    def test_named_song_opens_search_without_claiming_playback(self):
        with patch("webbrowser.open", return_value=True) as browser:
            handled, reply = WindowsActions().run_phrase("شغل اغنية نانسي عجرم")
        self.assertTrue(handled, reply)
        self.assertIn("فتحت نتائج البحث", reply)
        self.assertNotIn("الأغنية تعمل", reply)
        browser.assert_called_once()

    def test_question_about_app_does_not_launch_automatically(self):
        with patch("webbrowser.open", return_value=True) as browser:
            handled, _ = WindowsActions().run_phrase("What is YouTube Music?")
        self.assertFalse(handled)
        browser.assert_not_called()

if __name__ == "__main__":
    unittest.main(verbosity=2)
