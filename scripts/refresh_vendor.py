"""Refresh the plugin-local hidapi binary for the active Windows Python.

Run this only when the bundled CPython 3.11 x64 extension cannot load. The
script downloads the pinned PyPI wheel compatible with the current interpreter
and extracts only its ``hid`` extension into ``dashboard/vendor``.
"""

from __future__ import annotations

import hashlib
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

PACKAGE = "hidapi==0.15.0"
ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / "dashboard" / "vendor"


def main() -> int:
    if sys.platform != "win32":
        raise SystemExit("mx4-haptic currently supports Windows only")

    with tempfile.TemporaryDirectory(prefix="mx4-hidapi-") as temp_dir:
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pip",
                "download",
                PACKAGE,
                "--only-binary=:all:",
                "--no-deps",
                "--dest",
                temp_dir,
            ],
            check=True,
        )
        wheels = list(Path(temp_dir).glob("hidapi-0.15.0-*.whl"))
        if len(wheels) != 1:
            raise RuntimeError(f"expected one compatible wheel, found {len(wheels)}")

        with zipfile.ZipFile(wheels[0]) as archive:
            candidates = [
                name
                for name in archive.namelist()
                if Path(name).name.startswith("hid.") and name.endswith(".pyd")
            ]
            if len(candidates) != 1:
                raise RuntimeError(
                    f"expected one hid extension in wheel, found {len(candidates)}"
                )
            binary_name = Path(candidates[0]).name
            binary = archive.read(candidates[0])

    VENDOR.mkdir(parents=True, exist_ok=True)
    for old_binary in VENDOR.glob("hid.*.pyd"):
        old_binary.unlink()
    target = VENDOR / binary_name
    target.write_bytes(binary)
    digest = hashlib.sha256(binary).hexdigest()
    print(f"installed {target}")
    print(f"sha256 {digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
