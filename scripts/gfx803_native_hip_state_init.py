#!/usr/bin/env python3
"""Initialize one fail-closed HIP/ROCr telemetry session."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path


GFX803_IDS = {"0x67df", "0x67ef", "0x67ff", "0x6fdf", "0x6fef", "0x6fff"}


def find_device(sysfs_root: Path) -> tuple[str, Path]:
    for dev in (sysfs_root / "bus/pci/devices").iterdir():
        try:
            if ((dev / "vendor").read_text().strip() == "0x1002" and
                    (dev / "class").read_text().strip().startswith("0x03") and
                    (dev / "device").read_text().strip() in GFX803_IDS and
                    (dev / "driver").resolve(strict=True).name == "amdgpu"):
                return dev.name, dev
        except OSError:
            continue
    raise ValueError("no gfx803 display device bound to amdgpu")


def read_quarantine(path: Path) -> bool:
    value = path.read_text().strip()
    if value not in {"0", "1"}:
        raise ValueError(f"quarantine state must be 0 or 1: {path}")
    return value == "1"


def initialize(output: Path, sysfs_root: Path, quarantine_override: Path | None) -> dict:
    if output.exists():
        raise ValueError(f"refuse to overwrite telemetry state: {output}")
    bdf, dev = find_device(sysfs_root)
    quarantine_path = quarantine_override or (dev / "gfx803_quarantined")
    if not quarantine_path.is_file():
        raise ValueError(f"kernel quarantine state is missing: {quarantine_path}")
    result = {
        "schema": 1,
        "gpu_arch": "gfx803",
        "runtime_layer": "hip-rocr",
        "telemetry_source": "hip-rocr-interposer+kernel-quarantine",
        "device_bdf": bdf,
        "quarantine_path": str(quarantine_path),
        "pending_dispatches": 0,
        "pending_copies": 0,
        "active_queues": 0,
        "device_quarantined": read_quarantine(quarantine_path),
        "pid": os.getpid(),
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    tmp = output.with_suffix(output.suffix + ".partial")
    tmp.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    tmp.replace(output)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--sysfs-root", type=Path, default=Path("/sys"))
    parser.add_argument("--quarantine-path", type=Path)
    args = parser.parse_args()
    try:
        result = initialize(args.output, args.sysfs_root, args.quarantine_path)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
