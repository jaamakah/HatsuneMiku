from __future__ import annotations

def choose_input_sample_rate(sd, device=None) -> int:
    """Choose a sample rate supported by the selected Windows microphone."""
    try:
        info = sd.query_devices(device) if device is not None else sd.query_devices(kind="input")
    except Exception as exc:
        raise RuntimeError("No usable microphone was found. Connect a microphone or choose another input in Tsuki Settings. Details: " + str(exc)) from exc
    if int(info.get("max_input_channels", 0) or 0) < 1:
        raise RuntimeError("The selected audio device has no microphone input channels. Choose an input device in Tsuki Settings.")
    try:
        default_rate = int(float(info.get("default_samplerate", 48000)))
    except (TypeError, ValueError):
        default_rate = 48000
    candidates = []
    for rate in (16000, default_rate, 48000, 44100, 32000, 22050):
        if rate > 0 and rate not in candidates:
            candidates.append(rate)
    errors = []
    for rate in candidates:
        try:
            sd.check_input_settings(device=device, channels=1, dtype="int16", samplerate=rate)
            return rate
        except Exception as exc:
            errors.append(f"{rate} Hz: {exc}")
    raise RuntimeError("Windows rejected common microphone sample rates. Check Windows Sound > Input and try another microphone. " + " | ".join(errors[-3:]))

def resample_int16(data: bytes, source_rate: int, target_rate: int = 16000) -> bytes:
    if source_rate == target_rate:
        return data
    import numpy as np
    samples = np.frombuffer(data, dtype=np.int16)
    if samples.size < 2 or source_rate <= 0 or target_rate <= 0:
        return data if source_rate == target_rate else b""
    target_count = max(1, int(round(samples.size * target_rate / source_rate)))
    old_x = np.arange(samples.size, dtype=np.float64)
    new_x = np.linspace(0, samples.size - 1, num=target_count, endpoint=True)
    output = np.interp(new_x, old_x, samples.astype(np.float64)).clip(-32768, 32767).astype(np.int16)
    return output.tobytes()

def resample_float32(samples, source_rate: int, target_rate: int = 16000):
    if source_rate == target_rate:
        return samples
    import numpy as np
    if len(samples) < 2 or source_rate <= 0 or target_rate <= 0:
        return samples
    target_count = max(1, int(round(len(samples) * target_rate / source_rate)))
    old_x = np.arange(len(samples), dtype=np.float64)
    new_x = np.linspace(0, len(samples) - 1, num=target_count, endpoint=True)
    return np.interp(new_x, old_x, samples.astype(np.float64)).astype(np.float32)
