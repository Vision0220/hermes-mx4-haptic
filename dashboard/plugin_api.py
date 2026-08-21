"""Scoped FastAPI backend for the MX4 Haptic Alerts desktop plugin."""

from __future__ import annotations

import asyncio
import importlib.util
import logging
import sys
from pathlib import Path
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field

log = logging.getLogger(__name__)
router = APIRouter()

_DRIVER_NAME = "hermes_mx4_haptic_driver"
_DRIVER_PATH = Path(__file__).with_name("mx4_hid.py")
_SPEC = importlib.util.spec_from_file_location(_DRIVER_NAME, _DRIVER_PATH)
if _SPEC is None or _SPEC.loader is None:
    raise RuntimeError("could not load MX4 haptic driver")
_DRIVER = importlib.util.module_from_spec(_SPEC)
sys.modules[_DRIVER_NAME] = _DRIVER
_SPEC.loader.exec_module(_DRIVER)


class BuzzRequest(BaseModel):
    pattern: Literal["complete", "attention"]
    source: str = Field(default="manual", max_length=80)


def _safe_log_source(value: str) -> str:
    """Keep renderer-provided source text on one harmless log line."""

    return "".join(char if char.isalnum() or char in "._:-" else "_" for char in value)


def _public_error(error: Exception) -> str:
    text = str(error).lower()
    if "not connected" in text:
        return "mouse_not_connected"
    if "disabled" in text:
        return "haptics_disabled"
    if "timed out" in text:
        return "hid_timeout"
    if "windows" in text:
        return "unsupported_platform"
    return "driver_unavailable"


@router.get("/status")
async def status() -> dict:
    try:
        current = await asyncio.wait_for(
            asyncio.to_thread(_DRIVER.read_status), timeout=4.0
        )
        return {"ok": True, "status": current.public_dict()}
    except Exception as error:
        log.warning("MX4 haptic status failed: %s", error)
        return {"ok": False, "error": _public_error(error)}


@router.post("/buzz")
async def buzz(body: BuzzRequest) -> dict:
    try:
        result = await asyncio.wait_for(
            asyncio.to_thread(_DRIVER.play_pattern, body.pattern), timeout=8.0
        )
        return result
    except Exception as error:
        log.warning(
            "MX4 haptic request failed (%s): %s",
            _safe_log_source(body.source),
            error,
        )
        return {"ok": False, "error": _public_error(error)}
