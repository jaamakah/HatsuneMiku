
import base64

from ai_desktop_hub.services.computer_use import ComputerUse

computer = ComputerUse()

print("=" * 45)
print("RIAS COMPUTER USE TEST")
print("=" * 45)

# 1. Screen size
print("\n[1] SCREEN SIZE")
print(computer.screen_size())

# 2. Active windows
print("\n[2] WINDOWS")
windows = computer.list_windows()

for window in windows:
    status = "ACTIVE" if window["is_active"] else ""
    print(f'{window["title"]} {status}')

# 3. Screenshot
print("\n[3] SCREEN CAPTURE")

screenshot = computer.capture_screen(
    image_format="PNG"
)

image_data = base64.b64decode(
    screenshot["data_base64"]
)

with open("rias_screen_test.png", "wb") as file:
    file.write(image_data)

print("Screenshot saved: rias_screen_test.png")
print("Image dimensions:", screenshot["width"], screenshot["height"])

print("\nTEST COMPLETED")
