import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ai_desktop_hub.services.documents import read_attachment
from ai_desktop_hub.services.personalization import DEFAULT_PROFILE, ensure_profile, load_profile, save_profile


class AttachmentTests(unittest.TestCase):
    def test_plain_text_attachment_is_read_locally(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "notes.md"
            path.write_text("Unit test content\nSummarize this", encoding="utf-8")
            item = read_attachment(path)
            self.assertEqual(item["name"], "notes.md")
            self.assertIn("Summarize this", item["text"])
            self.assertEqual(item["images"], [])

    def test_missing_attachment_fails_with_clear_error(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "missing.txt"
            with self.assertRaises(RuntimeError):
                read_attachment(path)


class ProfileTests(unittest.TestCase):
    def test_profile_created_and_saved(self):
        with tempfile.TemporaryDirectory() as folder:
            profile_path = Path(folder) / "tsuki_profile.md"
            with patch("ai_desktop_hub.services.personalization.PROFILE_PATH", profile_path):
                ensure_profile()
                self.assertIn("i5-9400F", load_profile())
                save_profile("User-added preference: speak naturally.")
                self.assertIn("speak naturally", load_profile())

    def test_old_profile_gets_upgraded_without_losing_notes(self):
        with tempfile.TemporaryDirectory() as folder:
            profile_path = Path(folder) / "tsuki_profile.md"
            profile_path.write_text("Old custom note: keep this.", encoding="utf-8")
            with patch("ai_desktop_hub.services.personalization.PROFILE_PATH", profile_path):
                result = ensure_profile()
                content = result.read_text(encoding="utf-8")
                self.assertIn("Old custom note: keep this.", content)
                self.assertIn("## Conversation preferences", content)


if __name__ == "__main__":
    unittest.main()
