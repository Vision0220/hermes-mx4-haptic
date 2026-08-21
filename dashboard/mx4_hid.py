"""Bounded MX Master 4 HID++ haptic driver for Windows.

Only Logitech VID 046D / Bluetooth PID B042 and the HID++ vendor collection are
accepted. The driver can read the current haptic configuration and play two
fixed patterns; callers cannot submit arbitrary HID bytes or device paths.
"""

from __future__ import annotations

import importlib
import sys
import threading
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

VENDOR_ID = 0x046D
PRODUCT_ID = 0xB042
HIDPP_USAGE_PAGE = 0xFF43
HIDPP_USAGE = 0x0202
DEVICE_INDEX = 0xFF
SOFTWARE_ID = 0x07
HAPTIC_FEATURE_ID = 0x19B0
REPORT_ID_LONG = 0x11
REPORT_LENGTH = 20
WAVEFORM_DAMP_STATE_CHANGE = 1
MAX_INTENSITY = 100

_VENDOR_DIR = Path(__file__).with_name("vendor")
_HID_MODULE: Any | None = None
_HID_LOAD_LOCK = threading.Lock()
_PLAY_LOCK = threading.Lock()
_LAST_ATTEMPT_AT = 0.0
_MIN_PATTERN_INTERVAL_SECONDS = 0.4


class HapticError(RuntimeError):
    """Raised when the supported local device cannot complete an operation."""


@dataclass(frozen=True)
class HapticStatus:
    supported: bool
    connected: bool
    enabled: bool | None = None
    intensity: int | None = None

    def public_dict(self) -> dict[str, Any]:
        """Return only non-identifying status fields."""

        return asdict(self)


def _load_hid() -> Any:
    """Load hidapi, preferring the plugin-vendored Windows extension."""

    global _HID_MODULE
    if _HID_MODULE is not None:
        return _HID_MODULE

    with _HID_LOAD_LOCK:
        if _HID_MODULE is not None:
            return _HID_MODULE
        vendor_text = str(_VENDOR_DIR) if _VENDOR_DIR.is_dir() else None
        if vendor_text:
            sys.path.insert(0, vendor_text)
        try:
            module = importlib.import_module("hid")
        except Exception as exc:  # binary import errors vary by host
            raise HapticError(
                "hidapi is unavailable; refresh dashboard/vendor for this Python runtime"
            ) from exc
        finally:
            if vendor_text:
                try:
                    sys.path.remove(vendor_text)
                except ValueError:
                    pass

        if not callable(getattr(module, "enumerate", None)) or not callable(
            getattr(module, "device", None)
        ):
            raise HapticError("loaded hid module does not expose hidapi")
        _HID_MODULE = module
        return module


def _find_device(hid_api: Any) -> dict[str, Any] | None:
    """Find the exact MX Master 4 HID++ collection, excluding mouse input."""

    for item in hid_api.enumerate(VENDOR_ID, PRODUCT_ID):
        if (
            item.get("usage_page") == HIDPP_USAGE_PAGE
            and item.get("usage") == HIDPP_USAGE
            and item.get("path")
        ):
            return item
    return None


def _long_report(feature_index: int, function: int, payload: bytes = b"") -> bytes:
    """Build one Bluetooth HID++ long report with a fixed software id."""

    if not 0 <= feature_index <= 0xFF:
        raise ValueError("feature index must fit one byte")
    if not 0 <= function <= 0x0F:
        raise ValueError("function must fit one nibble")
    if len(payload) > 16:
        raise ValueError("HID++ payload exceeds 16 bytes")

    function_and_software_id = (function << 4) | SOFTWARE_ID
    report = bytes(
        [REPORT_ID_LONG, DEVICE_INDEX, feature_index, function_and_software_id]
    ) + payload.ljust(16, b"\x00")
    if len(report) != REPORT_LENGTH:
        raise AssertionError("invalid HID++ report length")
    return report


def _request(
    device: Any,
    feature_index: int,
    function: int,
    payload: bytes = b"",
    timeout_seconds: float = 1.5,
) -> bytes:
    """Send one bounded request and wait for its matching HID++ response."""

    for _ in range(32):
        if not device.read(64):
            break

    report = _long_report(feature_index, function, payload)
    written = device.write(report)
    if written != len(report):
        error_fn = getattr(device, "error", None)
        detail = error_fn() if callable(error_fn) else "unknown error"
        raise HapticError(f"HID write failed ({written}/{len(report)}): {detail}")

    expected_function = (function << 4) | SOFTWARE_ID
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        response = bytes(device.read(64))
        if not response:
            time.sleep(0.01)
            continue
        if len(response) < 4 or response[1] != DEVICE_INDEX:
            continue
        if response[2] == feature_index and response[3] == expected_function:
            return response
        if response[2] == 0xFF:
            raise HapticError("device returned a HID++ protocol error")
    raise HapticError("timed out waiting for the MX Master 4")


def _open_device(hid_api: Any, item: dict[str, Any]) -> Any:
    device = hid_api.device()
    try:
        device.open_path(item["path"])
        device.set_nonblocking(True)
        return device
    except Exception:
        try:
            device.close()
        except Exception:
            pass
        raise


def _feature_index(device: Any) -> int:
    response = _request(
        device,
        feature_index=0,
        function=0,
        payload=HAPTIC_FEATURE_ID.to_bytes(2, "big") + b"\x00",
    )
    if len(response) < 5 or response[4] == 0:
        raise HapticError("MX Master 4 haptic feature is unavailable")
    return response[4]


def _status_on_device(device: Any) -> tuple[HapticStatus, int]:
    feature_index = _feature_index(device)
    response = _request(device, feature_index, function=1)
    if len(response) < 7:
        raise HapticError("device returned a short haptic configuration")
    enabled = response[4]
    intensity = response[5]
    if enabled not in {0, 1} or intensity > MAX_INTENSITY:
        raise HapticError("device returned an invalid haptic configuration")
    return (
        HapticStatus(
            supported=True,
            connected=True,
            enabled=bool(enabled),
            intensity=intensity,
        ),
        feature_index,
    )


def read_status(hid_api: Any | None = None) -> HapticStatus:
    """Read non-identifying connection and haptic configuration status."""

    if sys.platform != "win32" and hid_api is None:
        return HapticStatus(supported=False, connected=False)

    api = hid_api if hid_api is not None else _load_hid()
    item = _find_device(api)
    if item is None:
        return HapticStatus(supported=True, connected=False)

    device = _open_device(api, item)
    try:
        status, _ = _status_on_device(device)
        return status
    finally:
        device.close()


def play_pattern(pattern: str, hid_api: Any | None = None) -> dict[str, Any]:
    """Play one of the two fixed patterns: ``complete`` or ``attention``."""

    if pattern not in {"complete", "attention"}:
        raise ValueError("unsupported haptic pattern")
    if sys.platform != "win32" and hid_api is None:
        raise HapticError("MX4 haptics are supported only on Windows")

    global _LAST_ATTEMPT_AT
    with _PLAY_LOCK:
        now = time.monotonic()
        if now - _LAST_ATTEMPT_AT < _MIN_PATTERN_INTERVAL_SECONDS:
            return {
                "ok": True,
                "pattern": pattern,
                "pulses": 0,
                "suppressed": True,
            }

        _LAST_ATTEMPT_AT = now
        try:
            api = hid_api if hid_api is not None else _load_hid()
            item = _find_device(api)
            if item is None:
                raise HapticError("MX Master 4 is not connected")

            device = _open_device(api, item)
            try:
                status, feature_index = _status_on_device(device)
                if not status.enabled or not status.intensity:
                    raise HapticError("haptics are disabled in device settings")

                pulses = 1 if pattern == "complete" else 2
                for index in range(pulses):
                    _request(
                        device,
                        feature_index,
                        function=4,
                        payload=bytes([WAVEFORM_DAMP_STATE_CHANGE]),
                    )
                    if index + 1 < pulses:
                        time.sleep(0.18)

                return {
                    "ok": True,
                    "pattern": pattern,
                    "pulses": pulses,
                    "suppressed": False,
                    "status": status.public_dict(),
                }
            finally:
                device.close()
        finally:
            _LAST_ATTEMPT_AT = time.monotonic()
