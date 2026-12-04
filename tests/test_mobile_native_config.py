"""Regression checks for manually maintained native iOS permission config."""

import json
import plistlib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP_CONFIG = json.loads((ROOT / "mobile" / "app.json").read_text(encoding="utf-8"))
INFO_PLIST = plistlib.loads(
    (ROOT / "mobile" / "ios" / "Solaceo" / "Info.plist").read_bytes()
)


class MobileNativeConfigurationTests(unittest.TestCase):
    def test_native_privacy_permissions_match_expo_app_config(self):
        app_info = APP_CONFIG["expo"]["ios"]["infoPlist"]
        for key in (
            "NSLocalNetworkUsageDescription",
            "NSAppTransportSecurity",
            "NSMicrophoneUsageDescription",
            "NSSpeechRecognitionUsageDescription",
        ):
            with self.subTest(key=key):
                self.assertEqual(INFO_PLIST[key], app_info[key])

    def test_speech_recognition_plugin_permissions_match_native_strings(self):
        plugin_options = next(
            options
            for name, options in APP_CONFIG["expo"]["plugins"]
            if name == "expo-speech-recognition"
        )
        self.assertEqual(
            plugin_options["microphonePermission"],
            INFO_PLIST["NSMicrophoneUsageDescription"],
        )
        self.assertEqual(
            plugin_options["speechRecognitionPermission"],
            INFO_PLIST["NSSpeechRecognitionUsageDescription"],
        )


if __name__ == "__main__":
    unittest.main()
