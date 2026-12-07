from __future__ import annotations
import json
import os
import base64
import subprocess
import queue
import re
import threading
import time
from pathlib import Path
from PySide6.QtCore import QObject, QThread, Signal
from ai_desktop_hub.services.audio_helpers import choose_input_sample_rate, resample_int16, resample_float32
from ai_desktop_hub.config import VOICE_DIR


class SpeechOutput(QObject):
    """Offline Windows speech output. One worker owns SAPI/COM to avoid overlapping engines."""
    error = Signal(str)
    status = Signal(str)

    def __init__(self):
        super().__init__()
        self._queue = queue.Queue()
        self._thread = None
        self._lock = threading.RLock()
        self._closed = False
        self._job_id = 0
        self._engine = None
        self.last_error = ""
        self._piper_voices = {}
        self._piper_error = ""
        self._piper_active = False

    @staticmethod
    def _choose_voice(engine, language=None, fallback_voice=None):
        try:
            voices = engine.getProperty("voices") or []
        except Exception:
            voices = []
        if language == "ar":
            markers = ("hoda", "salma", "maha", "laila", "layla", "fatima", "noura", "noora", "amira", "ar-sa-female", "ar-eg-female", "ar-jo-female")
        else:
            markers = ("hfc_female", "female", "zira", "hazel", "aria", "jenny", "amy", "susan", "karen", "samantha", "victoria")
        for voice in voices:
            details = " ".join([
                str(getattr(voice, "id", "")),
                str(getattr(voice, "name", "")),
                " ".join(str(x) for x in (getattr(voice, "languages", []) or [])),
            ]).lower()
            if any(marker in details for marker in markers):
                try:
                    engine.setProperty("voice", voice.id)
                    return
                except Exception:
                    continue
        if fallback_voice:
            try:
                engine.setProperty("voice", fallback_voice)
            except Exception:
                pass

    @staticmethod
    def _sentence_language(text: str) -> str:
        arabic = sum(1 for ch in text if "\u0600" <= ch <= "\u06ff" and ch.isalpha())
        latin = sum(1 for ch in text if ch.isascii() and ch.isalpha())
        return "ar" if arabic > latin else "en"

    @staticmethod
    def _clean_for_speech(text: str) -> str:
        text = re.sub(r"<think>.*?</think>", "", str(text or ""), flags=re.IGNORECASE | re.DOTALL)
        text = re.sub(r"```.*?```", " code block omitted. ", text, flags=re.DOTALL)
        text = re.sub(r"https?://\S+", "", text)
        text = re.sub(r"(?m)^\s{0,3}#{1,6}\s*", "", text)
        text = re.sub(r"(?m)^\s*[-*•]\s+", "", text)
        text = text.replace("**", "").replace("__", "").replace("`", "")
        return re.sub(r"\s+", " ", text).strip()

    def speak(self, text: str, rate: int = 195, enabled: bool = True):
        """Queue a single reply. Requests are serialized so two pyttsx3 engines never race."""
        clean_text = self._clean_for_speech(text)
        if not enabled or not clean_text:
            return
        with self._lock:
            if self._closed:
                return
            self._job_id += 1
            job_id = self._job_id
            # Replace queued (not currently speaking) text with the newest response.
            while True:
                try:
                    self._queue.get_nowait()
                except queue.Empty:
                    break
            self._queue.put((job_id, clean_text, max(155, min(240, int(rate)))))
            if self._thread is None or not self._thread.is_alive():
                self._thread = threading.Thread(target=self._run_queue, daemon=True, name="TsukiSpeechQueue")
                self._thread.start()

    def stop(self):
        """Discard pending replies and stop active Piper playback when available."""
        if self._piper_active:
            try:
                import sounddevice as sd
                sd.stop()
            except Exception:
                pass
        with self._lock:
            self._job_id += 1
            while True:
                try:
                    self._queue.get_nowait()
                except queue.Empty:
                    break

    def close(self, timeout: float = 1.5):
        with self._lock:
            if self._closed:
                return
            self._closed = True
            while True:
                try:
                    self._queue.get_nowait()
                except queue.Empty:
                    break
            self._queue.put(None)
            thread = self._thread
        if thread and thread.is_alive():
            thread.join(timeout=max(0.0, timeout))

    def _speak_with_piper(self, text: str, rate: int) -> bool:
        """Use optional offline neural Piper voices if installed and downloaded.

        The first installation is optional. When no voice/model is available or Piper
        fails, the caller falls back to the installed Windows SAPI voice.
        """
        language = self._sentence_language(text)
        env_name = "TSUKI_PIPER_AR_MODEL" if language == "ar" else "TSUKI_PIPER_EN_MODEL"
        default_name = "ar_JO-kareem-medium.onnx" if language == "ar" else "en_US-hfc_female-medium.onnx"
        model_path = Path(os.environ.get(env_name, str(VOICE_DIR / default_name))).expanduser()
        if not model_path.is_file() or not Path(str(model_path) + ".json").is_file():
            return False
        try:
            import numpy as np
            import sounddevice as sd
            from piper import PiperVoice
            key = str(model_path.resolve())
            voice = self._piper_voices.get(key)
            if voice is None:
                voice = PiperVoice.load(key)
                self._piper_voices[key] = voice
            # Piper emits small PCM chunks. Assemble one clean utterance to avoid gaps
            # caused by re-opening the Windows output device between chunks.
            chunks = list(voice.synthesize(text))
            if not chunks:
                return False
            sample_rate = int(chunks[0].sample_rate)
            channels = int(getattr(chunks[0], "sample_channels", 1) or 1)
            audio_bytes = b"".join(chunk.audio_int16_bytes for chunk in chunks)
            audio = np.frombuffer(audio_bytes, dtype=np.int16)
            if channels > 1:
                usable = audio.size - (audio.size % channels)
                audio = audio[:usable].reshape((-1, channels))
            # Piper's model length scale varies by voice; the native rate slider is
            # still honored by Windows SAPI fallback. Piper uses its trained prosody.
            self._piper_active = True
            try:
                sd.play(audio, samplerate=sample_rate, blocking=True)
            finally:
                self._piper_active = False
            self._piper_error = ""
            return True
        except Exception as exc:
            self._piper_active = False
            self._piper_error = str(exc)
            return False

    @staticmethod
    def _speak_with_windows_speech(text: str, rate: int) -> bool:
        """Last-resort Windows SAPI bridge if the in-process pyttsx3/COM engine fails."""
        if os.name != "nt" or not str(text or "").strip():
            return False
        try:
            text_b64 = base64.b64encode(text.encode("utf-8")).decode("ascii")
            speech_rate = max(-8, min(8, int(round((int(rate) - 175) / 10))))
            script = """$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$raw = [Convert]::FromBase64String('__TEXT__')
$text = [System.Text.Encoding]::UTF8.GetString($raw)
$voice = New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
  $voice.Volume = 100
  $voice.Rate = __RATE__
  $installed = @($voice.GetInstalledVoices() | Where-Object { $_.Enabled })
  if ($text -match '[\u0600-\u06FF]') {
    $arabic = @($installed | Where-Object { $_.VoiceInfo.Culture.Name -like 'ar*' })
    $match = $arabic | Where-Object { $_.VoiceInfo.Gender.ToString() -eq 'Female' } | Select-Object -First 1
    if (-not $match) { $match = $arabic | Select-Object -First 1 }
  } else {
    $english = @($installed | Where-Object { $_.VoiceInfo.Culture.Name -like 'en*' })
    $match = $english | Where-Object { $_.VoiceInfo.Gender.ToString() -eq 'Female' } | Select-Object -First 1
    if (-not $match) { $match = $english | Select-Object -First 1 }
  }
  if ($match) { $voice.SelectVoice($match.VoiceInfo.Name) }
  $voice.Speak($text)
} finally { $voice.Dispose() }
""".replace("__TEXT__", text_b64).replace("__RATE__", str(speech_rate))
            encoded = base64.b64encode(script.encode("utf-16le")).decode("ascii")
            kwargs = {"capture_output": True, "text": True, "encoding": "utf-8", "errors": "replace", "timeout": 90, "check": False}
            if hasattr(subprocess, "CREATE_NO_WINDOW"):
                kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
            result = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded], **kwargs)
            return result.returncode == 0
        except Exception:
            return False

    def _run_queue(self):
        engine = None
        com_initialized = False
        com_module = None
        try:
            if os.name == "nt":
                # SAPI needs COM initialized on the same worker thread. pywin32 is optional;
                # comtypes is already a project dependency on Windows and is the fallback.
                try:
                    import pythoncom as com_module
                except ImportError:
                    try:
                        import comtypes as com_module
                    except ImportError:
                        com_module = None
                if com_module is not None:
                    try:
                        com_module.CoInitialize()
                        com_initialized = True
                    except Exception:
                        # Continue so the engine or isolated SAPI fallback can still speak.
                        com_initialized = False
            while True:
                item = self._queue.get()
                if item is None:
                    break
                job_id, text, rate = item
                with self._lock:
                    if job_id != self._job_id or self._closed:
                        continue
                try:
                    if self._speak_with_piper(text, rate):
                        self.last_error = ""
                        self.status.emit("Speech playback completed with local neural voice.")
                        continue
                    # Prefer the Windows-native speech host for the default SAPI path. It runs
                    # outside this Python COM thread, so a stuck pyttsx3 event loop cannot
                    # silently swallow every spoken reply.
                    if os.name == "nt" and self._speak_with_windows_speech(text, rate):
                        self.last_error = ""
                        self.status.emit("Speech playback completed with Windows Speech.")
                        continue
                    if engine is None:
                        import pyttsx3
                        engine = pyttsx3.init("sapi5" if os.name == "nt" else None)
                        self._engine = engine
                    engine.setProperty("rate", rate)
                    engine.setProperty("volume", 1.0)
                    fallback_voice = engine.getProperty("voice")
                    self._choose_voice(engine, self._sentence_language(text), fallback_voice)
                    engine.say(text)
                    engine.runAndWait()
                    self.last_error = ""
                    self.status.emit("Speech playback completed.")
                except Exception as exc:
                    pyttsx_error = str(exc)
                    try:
                        if engine is not None:
                            engine.stop()
                    except Exception:
                        pass
                    engine = None
                    self._engine = None
                    # Separate PowerShell/SAPI process recovers from in-process COM issues.
                    if self._speak_with_windows_speech(text, rate):
                        self.last_error = ""
                        self.status.emit("Speech playback completed with Windows SAPI fallback.")
                    else:
                        self.last_error = pyttsx_error
                        self.error.emit("Speech output failed: " + pyttsx_error)
        except Exception as exc:
            self.last_error = str(exc)
            self.error.emit("Speech worker failed: " + str(exc))
        finally:
            try:
                if engine is not None:
                    engine.stop()
            except Exception:
                pass
            self._engine = None
            if com_initialized and com_module is not None:
                try:
                    com_module.CoUninitialize()
                except Exception:
                    pass


class SpeechInputThread(QThread):
    """Offline speech-to-text. Loaded Vosk models are cached between listening sessions."""
    _model_cache = {}
    _model_cache_lock = threading.Lock()
    _whisper_model_cache = {}
    _whisper_model_lock = threading.Lock()
    transcript_ready = Signal(str)
    error = Signal(str)
    status = Signal(str)

    def __init__(self, model_paths, max_seconds: int = 16, input_device=None):
        super().__init__()
        # Backwards compatible with the old single-Path constructor.
        if isinstance(model_paths, (str, Path)):
            self.model_paths = [("unknown", Path(model_paths))]
        else:
            self.model_paths = [(str(lang), Path(path)) for lang, path in model_paths]
        self.max_seconds = max_seconds
        self.input_device = input_device
        self._stop_requested = threading.Event()

    def stop_listening(self):
        self._stop_requested.set()

    @classmethod
    def _load_whisper_model(cls, whisper_model_class):
        """Load a multilingual local Whisper model once. Prefer CUDA, but reliably fall back to CPU."""
        model_size = os.environ.get("TSUKI_WHISPER_MODEL", "tiny").strip() or "tiny"
        preference = os.environ.get("TSUKI_WHISPER_DEVICE", "auto").strip().lower()
        attempts = [("cuda", "float16"), ("cpu", "int8")] if preference in ("auto", "cuda") else [("cpu", "int8")]
        with cls._whisper_model_lock:
            cached = cls._whisper_model_cache.get(model_size)
            if cached is not None:
                return cached
            errors = []
            for device, compute_type in attempts:
                try:
                    kwargs = {"device": device, "compute_type": compute_type}
                    if device == "cpu":
                        kwargs["cpu_threads"] = max(2, min(6, os.cpu_count() or 4))
                    instance = whisper_model_class(model_size, **kwargs)
                    cls._whisper_model_cache[model_size] = instance
                    return instance
                except Exception as exc:
                    errors.append(f"{device}: {exc}")
            raise RuntimeError("Could not load local Whisper model '" + model_size + "'. " + " | ".join(errors[-2:]))

    def _record_and_transcribe_whisper(self, sd, model):
        """Capture audio only during the button-triggered session and transcribe Arabic/English locally."""
        try:
            import numpy as np
        except Exception as exc:
            raise RuntimeError("Whisper speech recognition requires NumPy. Reinstall the project requirements.") from exc

        sample_rate = self._choose_input_sample_rate(sd, self.input_device)
        chunks = queue.Queue(maxsize=240)
        def callback(indata, frames, time_info, status):
            # Never block the audio callback. Audio lives in memory only for this recording session.
            try:
                chunks.put_nowait(bytes(indata))
            except queue.Full:
                pass

        self.status.emit("Speak now — microphone is live; speak a full sentence, then pause…")
        started = time.monotonic()
        last_voice_at = started
        heard = False
        audio_parts = []
        # Windows microphone gain differs widely between headsets/webcams. A lower default
        # avoids rejecting ordinary speech; it can be raised with TSUKI_VOICE_RMS_THRESHOLD.
        silence_threshold = max(45, min(1200, int(os.environ.get("TSUKI_VOICE_RMS_THRESHOLD", "150"))))
        with sd.RawInputStream(device=self.input_device, samplerate=sample_rate, blocksize=max(1600, int(sample_rate * 0.2)), dtype="int16", channels=1, callback=callback):
            while not self._stop_requested.is_set() and time.monotonic() - started < self.max_seconds:
                try:
                    data = chunks.get(timeout=0.25)
                except queue.Empty:
                    continue
                audio_parts.append(data)
                pcm = np.frombuffer(data, dtype=np.int16)
                rms = float(np.sqrt(np.mean(pcm.astype(np.float32) ** 2))) if pcm.size else 0.0
                now = time.monotonic()
                if rms >= silence_threshold:
                    heard = True
                    last_voice_at = now
                elif heard and now - last_voice_at >= 0.82 and now - started >= 1.65:
                    break

        if self._stop_requested.is_set():
            return ""
        if not audio_parts or not heard:
            raise RuntimeError("I couldn't hear clear speech. Check the selected microphone and try speaking a little closer to it.")
        audio = np.frombuffer(b"".join(audio_parts), dtype=np.int16).astype(np.float32) / 32768.0
        audio = self._resample_float32(audio, sample_rate, 16000)
        # Automatic language detection handles Arabic, English and mixed-language app names.
        segments, _info = model.transcribe(
            audio,
            task="transcribe",
            language=None,
            beam_size=1,
            temperature=0.0,
            vad_filter=True,
            condition_on_previous_text=False,
            vad_parameters={"min_silence_duration_ms": 350, "speech_pad_ms": 160},
        )
        transcript = " ".join(segment.text.strip() for segment in segments if segment.text.strip()).strip()
        if not transcript:
            raise RuntimeError("Whisper did not find clear words in that recording. Please try once more.")
        return transcript

    @staticmethod
    def _choose_input_sample_rate(sd, device=None) -> int:
        return choose_input_sample_rate(sd, device)

    @staticmethod
    def _resample_int16(data: bytes, source_rate: int, target_rate: int = 16000) -> bytes:
        return resample_int16(data, source_rate, target_rate)

    @staticmethod
    def _resample_float32(samples, source_rate: int, target_rate: int = 16000):
        return resample_float32(samples, source_rate, target_rate)

    @staticmethod
    def _valid_model_path(path: Path) -> bool:
        return path.is_dir() and ((path / "am").exists() or (path / "conf").exists())

    @staticmethod
    def _collect_result(state, payload):
        text = str(payload.get("text", "")).strip()
        if text:
            state["segments"].append(text)
        for word in payload.get("result", []) or []:
            try:
                confidence = float(word.get("conf"))
            except (TypeError, ValueError, AttributeError):
                continue
            if 0.0 <= confidence <= 1.0:
                state["confidences"].append(confidence)

    @staticmethod
    def _language_score(language: str, text: str, confidences: list[float]) -> float:
        """Use transcript script plus Vosk word confidence to choose the more plausible model."""
        import unicodedata
        text = text.strip()
        if not text:
            return -1.0
        letters = [ch for ch in text if ch.isalpha()]
        if not letters:
            confidence = sum(confidences) / len(confidences) if confidences else 0.45
            return 0.25 * confidence
        arabic_letters = sum(1 for ch in letters if "\u0600" <= ch <= "\u06ff")
        latin_letters = sum(1 for ch in letters if "LATIN" in unicodedata.name(ch, ""))
        if language == "ar":
            script_match = arabic_letters / len(letters)
        elif language == "en":
            script_match = latin_letters / len(letters)
        else:
            # No language clue for a legacy one-model setting.
            script_match = 0.5
        confidence = sum(confidences) / len(confidences) if confidences else 0.45
        score = 0.62 * script_match + 0.38 * confidence
        if script_match < 0.20:
            score -= 0.30
        return score

    def run(self):
        try:
            import sounddevice as sd
        except Exception:
            self.error.emit("مكونات الصوت غير مثبتة. شغّل: .\\.venv\\Scripts\\python.exe -m pip install vosk sounddevice")
            return

        # Optional Whisper backend improves colloquial Arabic and spoken brand names.
        # Its model downloads once and is then cached locally; Vosk remains the fallback.
        whisper_class = None
        try:
            from faster_whisper import WhisperModel
            whisper_class = WhisperModel
        except Exception:
            whisper_class = None
        whisper_load_error = ""
        if whisper_class is not None:
            model_size = os.environ.get("TSUKI_WHISPER_MODEL", "tiny").strip() or "tiny"
            self.status.emit(f"Preparing local speech model ({model_size}). First run may download it once; wait until ‘Speak now’ before talking…")
            try:
                whisper_model = self._load_whisper_model(whisper_class)
            except Exception as exc:
                whisper_load_error = str(exc)
                self.status.emit("Whisper did not load; trying the installed Vosk model…")
            else:
                try:
                    text = self._record_and_transcribe_whisper(sd, whisper_model)
                    if self._stop_requested.is_set():
                        return
                    self.transcript_ready.emit(text)
                    return
                except Exception as exc:
                    # Missing speech is clearer as a retry prompt; other Whisper failures may fall back to Vosk below.
                    detail = str(exc)
                    no_clear_speech = "couldn't hear clear speech" in detail.lower() or "did not find clear words" in detail.lower()
                    if no_clear_speech:
                        # Do not start a second 16-second recording with Vosk after Whisper already
                        # found no voice; that makes the mic button appear frozen. Ask for one retry.
                        self.error.emit(detail + "\nCheck the selected microphone/input level, wait for ‘Speak now’, then try again.")
                        return
                    whisper_load_error = "Whisper transcription failed: " + detail
                    self.status.emit("Whisper failed; trying the configured Vosk fallback…")
                    if not self.model_paths:
                        self.error.emit(whisper_load_error + "\nInstall or repair faster-whisper, or select Vosk model folders in Settings.")
                        return

        try:
            from vosk import Model, KaldiRecognizer
        except Exception:
            extra = ("\nWhisper could not load: " + whisper_load_error) if whisper_load_error else ""
            self.error.emit("مكونات الصوت غير مثبتة. شغّل: .\\.venv\\Scripts\\python.exe -m pip install vosk sounddevice" + extra)
            return

        if not self.model_paths:
            detail = (" Whisper could not load: " + whisper_load_error + ". Install or repair faster-whisper with: .\\.venv\\Scripts\\python.exe -m pip install --upgrade faster-whisper") if whisper_load_error else ""
            self.error.emit("لم يتم تحديد نموذج صوت احتياطي. ثبّت faster-whisper أو افتح Settings وحدّد مجلد نموذج Vosk عربي أو إنجليزي." + detail)
            return
        invalid = [(lang, path) for lang, path in self.model_paths if not self._valid_model_path(path)]
        if invalid:
            missing = "\n".join(f"{lang}: {path}" for lang, path in invalid)
            self.error.emit(
                "مجلد نموذج Vosk غير صالح أو غير مكتمل:\n" + missing +
                "\nاختر مجلد النموذج بعد فك الضغط، أي المجلد الذي يحتوي داخله على am أو conf."
            )
            return

        try:
            states = []
            dual = len(self.model_paths) > 1
            sample_rate = self._choose_input_sample_rate(sd, self.input_device)
            self.status.emit("يجري تحميل نماذج العربية والإنجليزية…" if dual else "يجري تحميل نموذج التعرّف الصوتي…")
            for language, model_path in self.model_paths:
                cache_key = str(model_path.resolve())
                with self._model_cache_lock:
                    model = self._model_cache.get(cache_key)
                    if model is None:
                        model = Model(cache_key)
                        self._model_cache[cache_key] = model
                recognizer = KaldiRecognizer(model, 16000)
                recognizer.SetWords(True)
                states.append({
                    "language": language,
                    "path": model_path,
                    "model": model,
                    "recognizer": recognizer,
                    "segments": [],
                    "confidences": [],
                    "last_partial": "",
                })

            self.status.emit("أستمع الآن… احكِ ثم توقف قليلًا، أو اضغط إيقاف")
            started = time.monotonic()
            last_voice = started
            heard = False
            chunks = queue.Queue()

            def callback(indata, frames, time_info, status):
                # Audio is kept in memory only while this button-triggered session is active.
                chunks.put(bytes(indata))

            with sd.RawInputStream(
                device=self.input_device, samplerate=sample_rate, blocksize=max(1600, int(sample_rate * 0.2)), dtype="int16", channels=1, callback=callback
            ):
                while not self._stop_requested.is_set() and time.monotonic() - started < self.max_seconds:
                    try:
                        data = chunks.get(timeout=0.5)
                    except queue.Empty:
                        continue
                    any_new_partial = False
                    now = time.monotonic()
                    data_16k = self._resample_int16(data, sample_rate, 16000)
                    if not data_16k:
                        continue
                    for state in states:
                        rec = state["recognizer"]
                        if rec.AcceptWaveform(data_16k):
                            payload = json.loads(rec.Result())
                            before = len(state["segments"])
                            self._collect_result(state, payload)
                            if len(state["segments"]) > before:
                                heard = True
                                last_voice = now
                            state["last_partial"] = ""
                        partial = str(json.loads(rec.PartialResult()).get("partial", "")).strip()
                        if partial:
                            heard = True
                            if partial != state["last_partial"]:
                                any_new_partial = True
                            state["last_partial"] = partial
                    if any_new_partial:
                        last_voice = time.monotonic()
                    if heard and time.monotonic() - last_voice > 1.25:
                        break

                for state in states:
                    self._collect_result(state, json.loads(state["recognizer"].FinalResult()))

            if self._stop_requested.is_set():
                return
            candidates = []
            for state in states:
                text = " ".join(state["segments"]).strip()
                if text:
                    score = self._language_score(state["language"], text, state["confidences"])
                    candidates.append((score, text, state["language"]))
            if not candidates:
                self.error.emit("ما التقطت كلامًا واضحًا. جرّب مرة ثانية وتأكد من الميكروفون وأن نموذج اللغة مناسب لما تتحدث به.")
                return
            candidates.sort(key=lambda item: item[0], reverse=True)
            self.transcript_ready.emit(candidates[0][1])
        except Exception as e:
            self.error.emit(f"تعذر استخدام الميكروفون أو نموذج Vosk: {e}")
