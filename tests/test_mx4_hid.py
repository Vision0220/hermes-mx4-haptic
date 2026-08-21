from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

DRIVER_PATH = Path(__file__).resolve().parents[1] / "dashboard" / "mx4_hid.py"
SPEC = importlib.util.spec_from_file_location("mx4_hid_under_test", DRIVER_PATH)
assert SPEC is not None and SPEC.loader is not None
DRIVER = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = DRIVER
SPEC.loader.exec_module(DRIVER)


class FakeDevice:
    def __init__(self, enabled: int = 1, intensity: int = 60) -> None:
        self.responses: list[list[int]] = []
        self.writes: list[bytes] = []
        self.closed = False
        self.enabled = enabled
        self.intensity = intensity

    def open_path(self, path) -> None:
        self.path = path

    def set_nonblocking(self, value) -> None:
        self.nonblocking = bool(value)

    def read(self, _size: int):
        return self.responses.pop(0) if self.responses else []

    def write(self, report: bytes) -> int:
        report = bytes(report)
        self.writes.append(report)
        response = bytearray(20)
        response[0:4] = bytes([0x11, 0xFF, report[2], report[3]])
        function = report[3] >> 4
        if report[2] == 0 and function == 0:
            response[4] = 0x0B
        elif report[2] == 0x0B and function == 1:
            response[4:7] = bytes([self.enabled, self.intensity, 0])
        elif report[2] == 0x0B and function == 4:
            response[4] = report[4]
        else:
            response[2] = 0xFF
        self.responses.append(list(response))
        return len(report)

    def error(self) -> str:
        return "Success"

    def close(self) -> None:
        self.closed = True


class FakeHid:
    def __init__(
        self, connected: bool = True, enabled: int = 1, intensity: int = 60
    ) -> None:
        self.connected = connected
        self.enabled = enabled
        self.intensity = intensity
        self.created: list[FakeDevice] = []

    def enumerate(self, vendor_id: int, product_id: int):
        assert vendor_id == DRIVER.VENDOR_ID
        assert product_id == DRIVER.PRODUCT_ID
        if not self.connected:
            return []
        return [
            {"usage_page": 0x01, "usage": 0x02, "path": b"mouse-input"},
            {
                "usage_page": DRIVER.HIDPP_USAGE_PAGE,
                "usage": DRIVER.HIDPP_USAGE,
                "path": b"mx4-hidpp",
            },
        ]

    def device(self) -> FakeDevice:
        device = FakeDevice(enabled=self.enabled, intensity=self.intensity)
        self.created.append(device)
        return device


class DriverTests(unittest.TestCase):
    def setUp(self) -> None:
        DRIVER._LAST_ATTEMPT_AT = 0.0

    def test_long_report_is_bounded_and_exact(self) -> None:
        report = DRIVER._long_report(0x0B, 4, b"\x01")
        self.assertEqual(len(report), 20)
        self.assertEqual(report[:5], bytes([0x11, 0xFF, 0x0B, 0x47, 0x01]))
        self.assertEqual(report[5:], bytes(15))

    def test_status_selects_vendor_collection_only(self) -> None:
        fake = FakeHid()
        status = DRIVER.read_status(fake)
        self.assertTrue(status.supported)
        self.assertTrue(status.connected)
        self.assertTrue(status.enabled)
        self.assertEqual(status.intensity, 60)
        self.assertTrue(fake.created[0].closed)

    def test_offline_status_is_non_exceptional(self) -> None:
        status = DRIVER.read_status(FakeHid(connected=False))
        self.assertTrue(status.supported)
        self.assertFalse(status.connected)

    def test_invalid_configuration_is_rejected(self) -> None:
        with self.assertRaisesRegex(DRIVER.HapticError, "invalid haptic configuration"):
            DRIVER.read_status(FakeHid(intensity=101))

    def test_disabled_haptics_never_play(self) -> None:
        fake = FakeHid(enabled=0)
        with self.assertRaisesRegex(DRIVER.HapticError, "disabled"):
            DRIVER.play_pattern("complete", fake)
        play_reports = [
            report
            for report in fake.created[0].writes
            if report[2] == 0x0B and report[3] >> 4 == 4
        ]
        self.assertEqual(play_reports, [])

    def test_open_device_closes_handle_when_initialization_fails(self) -> None:
        device = FakeDevice()

        def fail_nonblocking(_value) -> None:
            raise OSError("set_nonblocking failed")

        device.set_nonblocking = fail_nonblocking

        class FailingHid:
            @staticmethod
            def device() -> FakeDevice:
                return device

        with self.assertRaisesRegex(OSError, "set_nonblocking failed"):
            DRIVER._open_device(FailingHid(), {"path": b"mx4-hidpp"})
        self.assertTrue(device.closed)

    def test_attention_sends_two_play_reports_without_config_write(self) -> None:
        fake = FakeHid()
        with patch.object(DRIVER.time, "sleep", return_value=None):
            result = DRIVER.play_pattern("attention", fake)
        self.assertEqual(result["pulses"], 2)
        writes = fake.created[0].writes
        play_reports = [r for r in writes if r[2] == 0x0B and r[3] >> 4 == 4]
        config_writes = [r for r in writes if r[2] == 0x0B and r[3] >> 4 == 2]
        self.assertEqual(len(play_reports), 2)
        self.assertEqual(config_writes, [])

    def test_backend_rate_limit_suppresses_immediate_duplicate(self) -> None:
        fake = FakeHid()
        first = DRIVER.play_pattern("complete", fake)
        second = DRIVER.play_pattern("complete", fake)
        self.assertFalse(first["suppressed"])
        self.assertTrue(second["suppressed"])
        self.assertEqual(len(fake.created), 1)

    def test_backend_rate_limit_backs_off_after_failure(self) -> None:
        fake = FakeHid(connected=False)
        with self.assertRaisesRegex(DRIVER.HapticError, "not connected"):
            DRIVER.play_pattern("complete", fake)
        second = DRIVER.play_pattern("complete", fake)
        self.assertTrue(second["suppressed"])
        self.assertEqual(fake.created, [])

    def test_unknown_pattern_is_rejected_before_opening_device(self) -> None:
        fake = FakeHid()
        with self.assertRaisesRegex(ValueError, "unsupported haptic pattern"):
            DRIVER.play_pattern("arbitrary", fake)
        self.assertEqual(fake.created, [])


if __name__ == "__main__":
    unittest.main()
