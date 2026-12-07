import base64

from ai_desktop_hub.services.gemini_client import (
    _gemini_contents,
    GeminiError,
)

fake_png = b"\x89PNG\r\n\x1a\n" + b"test-image-data"
encoded_image = base64.b64encode(fake_png).decode("ascii")

messages = [
    {"role": "system", "content": "You are Rias."},
    {
        "role": "user",
        "content": "Describe this image.",
        "images": [encoded_image],
    },
]

system_instruction, contents = _gemini_contents(messages)

assert system_instruction is not None
assert contents[0]["role"] == "user"
assert contents[0]["parts"][0]["text"] == "Describe this image."

image_part = contents[0]["parts"][1]["inline_data"]

assert image_part["mime_type"] == "image/png"
assert base64.b64decode(image_part["data"]).startswith(
    b"\x89PNG\r\n\x1a\n"
)

print("TEXT TEST: PASSED")
print("IMAGE MIME TEST: PASSED")
print("BASE64 TEST: PASSED")

try:
    _gemini_contents([
        {"role": "user", "images": ["invalid-base64"]}
    ])
except GeminiError:
    print("INVALID IMAGE TEST: PASSED")
else:
    raise AssertionError("Invalid image was not rejected")

print("\nALL TESTS PASSED")