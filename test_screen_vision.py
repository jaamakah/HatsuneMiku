
from ai_desktop_hub.services.screen_vision import ScreenVision

vision = ScreenVision()

request = vision.build_analysis_request()

print("SCREEN VISION INITIALIZED")
print("Image type:", request["image"]["mime_type"])
print("Image dimensions:", request["image_dimensions"])
print("Desktop dimensions:", request["screen_dimensions"])
print("Image captured:", bool(request["image"]["data_base64"]))

print("\nSCREEN VISION TEST PASSED")
