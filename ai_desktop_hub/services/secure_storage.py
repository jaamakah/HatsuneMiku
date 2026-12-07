
import keyring

SERVICE_NAME = "HatsuneMiku"
GEMINI_KEY_NAME = "gemini_api_key"


def save_gemini_key(api_key: str) -> None:
    key = (api_key or "").strip()

    if not key:
        raise ValueError("Gemini API key cannot be empty.")

    keyring.set_password(
        SERVICE_NAME,
        GEMINI_KEY_NAME,
        key
    )


def get_gemini_key() -> str:
    return keyring.get_password(
        SERVICE_NAME,
        GEMINI_KEY_NAME
    ) or ""


def delete_gemini_key() -> None:
    try:
        keyring.delete_password(
            SERVICE_NAME,
            GEMINI_KEY_NAME
        )
    except keyring.errors.PasswordDeleteError:
        pass
