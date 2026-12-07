import ast
from pathlib import Path
import unittest


class LiveVideoQueueRegressionTests(unittest.TestCase):
    def test_video_frames_are_not_added_to_general_outbound_queue(self):
        source = Path(__file__).parents[1] / "ai_desktop_hub" / "services" / "gemini_live.py"
        tree = ast.parse(source.read_text(encoding="utf-8"))
        worker = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "GeminiLiveWorker")
        method = next(n for n in worker.body if isinstance(n, ast.FunctionDef) and n.name == "send_video_frame")
        code = ast.unparse(method)
        self.assertIn("_latest_video_frame", code)
        self.assertIn("_video_frame_lock", code)
        self.assertNotIn("_outbound", code)

    def test_video_sender_consumes_latest_slot(self):
        source = Path(__file__).parents[1] / "ai_desktop_hub" / "services" / "gemini_live.py"
        tree = ast.parse(source.read_text(encoding="utf-8"))
        worker = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "GeminiLiveWorker")
        method = next(n for n in worker.body if isinstance(n, ast.FunctionDef) and n.name == "_send_pending")
        code = ast.unparse(method)
        self.assertIn("_latest_video_frame", code)
        self.assertIn("video_frame_sent", code)


if __name__ == "__main__":
    unittest.main()
