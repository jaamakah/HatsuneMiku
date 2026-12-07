import unittest
from unittest.mock import Mock
import numpy as np

from ai_desktop_hub.services.audio_helpers import choose_input_sample_rate, resample_int16


class VoiceHelperTests(unittest.TestCase):
    def test_selects_a_rate_supported_by_microphone(self):
        sd = Mock()
        sd.query_devices.return_value = {"max_input_channels": 1, "default_samplerate": 48000}
        def check(**kwargs):
            if kwargs["samplerate"] != 48000:
                raise ValueError("unsupported")
        sd.check_input_settings.side_effect = check
        self.assertEqual(choose_input_sample_rate(sd), 48000)

    def test_no_microphone_gives_clear_error(self):
        sd = Mock()
        sd.query_devices.return_value = {"max_input_channels": 0, "default_samplerate": 48000}
        with self.assertRaisesRegex(RuntimeError, "no microphone input"):
            choose_input_sample_rate(sd)

    def test_resamples_48k_pcm_to_16k(self):
        source = np.linspace(-10000, 10000, 4800).astype(np.int16).tobytes()
        target = resample_int16(source, 48000, 16000)
        self.assertEqual(len(target) // 2, 1600)


if __name__ == "__main__":
    unittest.main(verbosity=2)
