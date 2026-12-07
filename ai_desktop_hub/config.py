
from __future__ import annotations

import os
import sqlite3
from pathlib import Path

APP_NAME = "Hatsune Miku — AI Desktop Assistant"
APP_VERSION = "1.0.0"

# Gemini models
DEFAULT_MODEL = os.environ.get(
    "AIHUB_GEMINI_TEXT_MODEL",
    "gemini-3.5-flash-lite"
)

GEMINI_LIVE_MODEL = os.environ.get(
    "AIHUB_GEMINI_LIVE_MODEL",
    "gemini-3.8-live"
)

GEMINI_API_KEY_ENV = "GEMINI_API_KEY"

# User-specific application storage
APP_DATA_ROOT = (
    Path(os.environ.get("LOCALAPPDATA", str(Path.home())))
    / "HatsuneMiku"
)

DATA_DIR = APP_DATA_ROOT / "data"
DB_PATH = DATA_DIR / "ai_desktop_hub.sqlite3"

# Keep existing shared model and voice folders
LEGACY_ROOT = (
    Path(os.environ.get("LOCALAPPDATA", str(Path.home())))
    / "AI Desktop Hub"
)

MODELS_DIR = LEGACY_ROOT / "models"
VOICE_DIR = LEGACY_ROOT / "voices"

DATA_DIR.mkdir(parents=True, exist_ok=True)
MODELS_DIR.mkdir(parents=True, exist_ok=True)
VOICE_DIR.mkdir(parents=True, exist_ok=True)


# Migrate the existing database once, preserving user data.
LEGACY_DB_PATH = (
    LEGACY_ROOT / "data" / "ai_desktop_hub.sqlite3"
)

if not DB_PATH.exists() and LEGACY_DB_PATH.exists():
    try:
        with sqlite3.connect(str(LEGACY_DB_PATH)) as source:
            with sqlite3.connect(str(DB_PATH)) as destination:
                source.backup(destination)
    except Exception as exc:
        if DB_PATH.exists():
            DB_PATH.unlink()
        raise RuntimeError(
            "Could not migrate the existing HatsuneMiku database. "
            "The original database has not been deleted."
        ) from exc


PROJECT_ROOT = Path(__file__).resolve().parents[1]
PROJECT_MODELS_DIR = PROJECT_ROOT / "models"

VOSK_MODEL_CANDIDATES = [
    PROJECT_MODELS_DIR / "vosk-model-ar-mgb2-0.4",
    PROJECT_MODELS_DIR / "vosk-model-small-en-us-0.15",
    PROJECT_MODELS_DIR / "vosk-model-en-us-0.22-lgraph",
    Path(os.environ.get("AIHUB_VOSK_MODEL", ""))
    if os.environ.get("AIHUB_VOSK_MODEL")
    else None,
    MODELS_DIR / "vosk-model-ar-mgb2-0.4",
    MODELS_DIR / "vosk-model-en-us-0.22-lgraph",
    MODELS_DIR / "vosk-model-small-en-us-0.15",
]
