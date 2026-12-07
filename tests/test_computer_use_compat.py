import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

SOURCE = Path(__file__).resolve().parents[1] / "ai_desktop_hub" / "services" / "computer_use.py"

class ComputerUseCompatibilityTests(unittest.TestCase):
    def setUp(self):
        self.fake_pyautogui = types.SimpleNamespace(
            FAILSAFE=True, PAUSE=0.1, size=lambda: (1920, 1080),
            press=Mock(), screenshot=Mock(), click=Mock(), scroll=Mock(),
            write=Mock(), hotkey=Mock(), position=lambda: types.SimpleNamespace(x=0, y=0),
        )
        self.fake_pygetwindow = types.SimpleNamespace(
            getActiveWindow=lambda: None, getAllWindows=lambda: [], getWindowsWithTitle=lambda _title: []
        )
        self.modules = patch.dict(sys.modules, {
            "pyautogui": self.fake_pyautogui,
            "pygetwindow": self.fake_pygetwindow,
        })
        self.modules.start()
        spec = importlib.util.spec_from_file_location("computer_use_compat_under_test", SOURCE)
        self.module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = self.module
        spec.loader.exec_module(self.module)
        self.computer = self.module.ComputerUse.__new__(self.module.ComputerUse)
        self.computer.screen_width, self.computer.screen_height = 1920, 1080

    def tearDown(self):
        sys.modules.pop("computer_use_compat_under_test", None)
        self.modules.stop()

    def test_list_windows_compatibility_alias(self):
        with patch.object(self.computer, "get_windows", return_value=[{"title": "Browser"}]) as get_windows:
            self.assertEqual(self.computer.list_windows(), [{"title": "Browser"}])
            get_windows.assert_called_once_with()

    def test_safe_navigation_key_is_supported(self):
        result = self.computer.press_key("tab")
        self.assertTrue(result["success"])
        self.fake_pyautogui.press.assert_called_once_with("tab")

    def test_enter_requires_confirmation(self):
        with self.assertRaises(self.module.ComputerUseError):
            self.computer.press_key("enter")
        self.fake_pyautogui.press.assert_not_called()

    def test_enter_runs_after_confirmation(self):
        result = self.computer.press_key("enter", confirmed=True)
        self.assertTrue(result["success"])
        self.fake_pyautogui.press.assert_called_once_with("enter")

    def test_unknown_key_is_rejected(self):
        with self.assertRaises(ValueError):
            self.computer.press_key("win")
        self.fake_pyautogui.press.assert_not_called()

if __name__ == "__main__":
    unittest.main()
