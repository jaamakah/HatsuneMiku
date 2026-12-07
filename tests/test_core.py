import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ai_desktop_hub.services.database import Database
from ai_desktop_hub.services.ollama_client import OllamaClient
from ai_desktop_hub.services.system_services import WindowsActions, read_system_stats

class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Database(Path(self.tmp.name) / "test.sqlite3")
    def tearDown(self):
        self.tmp.cleanup()
    def test_settings_roundtrip(self):
        self.db.set_setting("voice_output", "1")
        self.assertEqual(self.db.get_setting("voice_output"), "1")
        self.assertEqual(self.db.get_setting("missing", "fallback"), "fallback")
    def test_task_crud(self):
        task_id = self.db.add_task("test task")
        self.assertTrue(any(t["id"] == task_id for t in self.db.list_tasks()))
        self.db.set_task_done(task_id, True)
        self.assertTrue(next(t for t in self.db.list_tasks() if t["id"] == task_id)["done"])
        self.db.delete_task(task_id)
        self.assertFalse(any(t["id"] == task_id for t in self.db.list_tasks()))
    def test_clipboard_history_and_search(self):
        self.db.add_clipboard("alpha")
        self.db.add_clipboard("beta")
        self.assertEqual(self.db.list_clipboard("alpha")[0]["text"], "alpha")
        self.db.clear_clipboard()
        self.assertEqual(self.db.list_clipboard(), [])

class ActionTests(unittest.TestCase):
    def setUp(self): self.actions = WindowsActions()
    @patch("ai_desktop_hub.services.system_services.webbrowser.open", return_value=True)
    def test_youtube_allowlisted(self, browser):
        handled, message = self.actions.run_phrase("افتح YouTube")
        self.assertTrue(handled)
        browser.assert_called_once()
    def test_sensitive_action_not_executed_from_chat(self):
        with patch("ai_desktop_hub.services.system_services.subprocess.Popen") as run:
            handled, message = self.actions.run_phrase("احذف كل الملفات")
        self.assertTrue(handled)
        self.assertIn("حساس", message)
        run.assert_not_called()
    def test_unknown_request_goes_to_ai(self):
        handled, _ = self.actions.run_phrase("اشرح لي كيف تعمل الشبكات العصبية")
        self.assertFalse(handled)
    @patch("ai_desktop_hub.services.system_services.webbrowser.open", return_value=True)
    def test_sensitive_mixed_request_never_launches_other_action(self, browser):
        handled, message = self.actions.run_phrase("افتح YouTube ثم احذف كل الملفات")
        self.assertTrue(handled)
        self.assertIn("حساس", message)
        browser.assert_not_called()

class SystemStatsTests(unittest.TestCase):
    def test_stats_has_expected_fields(self):
        data = read_system_stats()
        for key in ("cpu_percent", "ram_percent", "disk_percent", "net_sent", "net_recv", "gpu_percent"):
            self.assertIn(key, data)
        self.assertGreaterEqual(data["cpu_percent"], 0)

if __name__ == "__main__":
    unittest.main()
