import base64
import io
import json
import unittest
import urllib.error
from unittest.mock import patch

from ai_desktop_hub.services.gemini_client import GeminiClient
try:
    from ai_desktop_hub.services.gemini_live import GeminiLiveConfig, GeminiLiveWorker
    HAVE_PYSIDE6 = True
except ImportError:
    HAVE_PYSIDE6 = False


class GeminiTransientRetryTests(unittest.TestCase):
    def test_http_503_is_retried_then_succeeds(self):
        client = GeminiClient(api_key="test-key")
        unavailable = urllib.error.HTTPError(
            "https://example.invalid", 503, "Unavailable", {},
            io.BytesIO(b'{"error":{"message":"temporary high demand"}}')
        )
        response = io.BytesIO(b'{"ok":true}')
        with (
            patch("ai_desktop_hub.services.gemini_client.urllib.request.urlopen",
                  side_effect=[unavailable, response]) as urlopen,
            patch("ai_desktop_hub.services.gemini_client.time.sleep"),
        ):
            result = client._request("models/test:generateContent", payload={"contents": []})
        self.assertIs(result, response)
        self.assertEqual(urlopen.call_count, 2)

    def test_http_503_stops_after_three_attempts(self):
        client = GeminiClient(api_key="test-key")
        errors = [
            urllib.error.HTTPError(
                "https://example.invalid", 503, "Unavailable", {},
                io.BytesIO(b'{"error":{"message":"high demand"}}')
            )
            for _ in range(3)
        ]
        with (
            patch("ai_desktop_hub.services.gemini_client.urllib.request.urlopen",
                  side_effect=errors) as urlopen,
            patch("ai_desktop_hub.services.gemini_client.time.sleep"),
        ):
            with self.assertRaisesRegex(Exception, "temporarily unavailable"):
                client._request("models/test:generateContent", payload={"contents": []})
        self.assertEqual(urlopen.call_count, 3)


@unittest.skipUnless(HAVE_PYSIDE6, "PySide6 is required for Gemini Live worker tests")
class GeminiLiveVideoQueueTests(unittest.TestCase):
    def setUp(self):
        self.worker = GeminiLiveWorker(GeminiLiveConfig(api_key="test-key"))

    def test_video_frame_is_queued_as_gemini_realtime_video(self):
        payload = b"fake-jpeg-data"
        self.assertTrue(self.worker.send_video_frame(payload))
        frame = self.worker._outbound.get_nowait()
        video = frame["realtimeInput"]["video"]
        self.assertEqual(video["mimeType"], "image/jpeg")
        self.assertEqual(base64.b64decode(video["data"]), payload)

    def test_stop_cancels_pending_video_without_removing_text(self):
        self.worker.send_video_frame(b"frame")
        self.worker.send_text("keep this text")
        self.worker.cancel_pending_video_frames()
        remaining = list(self.worker._outbound.queue)
        self.assertEqual(len(remaining), 1)
        self.assertIn("clientContent", remaining[0])


if __name__ == "__main__":
    unittest.main()
