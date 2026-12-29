#!/usr/bin/env python3
"""Collect real host-side gfx803 admission telemetry without opening HIP/KFD.

VRAM and GTT values come from amdgpu sysfs. Queue/copy depth and quarantine
come from the live runtime-state file written by the HIP/ROCr telemetry path.
If either source is absent, this collector fails closed; it never substitutes
zeroes for missing telemetry.
"""
from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path


GFX803_DEVICE_IDS = {"0x67df", "0x67ef", "0x67ff", "0x6fdf", "0x6fef", "0x6fff"}


def read_int(path: Path) -> int:
    value = path.read_text().strip()
    try:
        parsed = int(value, 0)
    except ValueError as exc:
        raise ValueError(f"non-integer sysfs value: {path}") from exc
    if parsed < 0:
        raise ValueError(f"negative sysfs value: {path}")
    return parsed


def find_device(explicit: str | None, sysfs_root: Path) -> tuple[str, Path]:
    devices_root = sysfs_root / "bus/pci/devices"
    if explicit:
        candidates = [explicit]
    else:
        candidates = [p.name for p in devices_root.iterdir()]
    for bdf in candidates:
        dev = devices_root / bdf
        try:
            if (dev / "vendor").read_text().strip() != "0x1002":
                continue
            if (dev / "class").read_text().strip()[:4] != "0x03":
                continue
            if (dev / "device").read_text().strip() not in GFX803_DEVICE_IDS:
                continue
            if not (dev / "driver").resolve(strict=True).name == "amdgpu":
                continue
        except (FileNotFoundError, OSError):
            continue
        return bdf, dev
    raise ValueError("no gfx803 display device bound to amdgpu")


def load_runtime_state(path: Path) -> dict:
    if not path.is_file():
        raise ValueError(f"live HIP/ROCr telemetry state is missing: {path}")
    try:
        state = json.loads(path.read_text())
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"invalid live HIP/ROCr telemetry state: {path}") from exc
    if not isinstance(state, dict):
        raise ValueError("live telemetry state must be a JSON object")
    for name in ("pending_dispatches", "pending_copies", "active_queues"):
        value = state.get(name)
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError(f"live telemetry state requires nonnegative {name}")
    if not isinstance(state.get("device_quarantined"), bool):
        raise ValueError("live telemetry state requires device_quarantined")
    return state


def collect(device: str | None, state_path: Path, display_reservation: int,
            sysfs_root: Path = Path("/sys")) -> dict:
    if display_reservation < 0:
        raise ValueError("display reservation must be nonnegative")
    bdf, dev = find_device(device, sysfs_root)
    vram_total = read_int(dev / "mem_info_vram_total")
    vram_used = read_int(dev / "mem_info_vram_used")
    gtt_total = read_int(dev / "mem_info_gtt_total")
    gtt_used = read_int(dev / "mem_info_gtt_used")
    if vram_used > vram_total or gtt_used > gtt_total:
        raise ValueError("amdgpu sysfs used memory exceeds total memory")
    state = load_runtime_state(state_path)
    source = "amdgpu-sysfs+hip-rocr-runtime-state+display-policy"
    return {
        "schema": 1,
        "gpu_arch": "gfx803",
        "device_bdf": bdf,
        "runtime_layer": "hip-rocr",
        "telemetry_source": source,
        "display_reservation_bytes": display_reservation,
        "vram_total_bytes": vram_total,
        "vram_free_bytes": vram_total - vram_used,
        "gtt_total_bytes": gtt_total,
        "gtt_free_bytes": gtt_total - gtt_used,
        "pending_dispatches": state["pending_dispatches"],
        "pending_copies": state["pending_copies"],
        "active_queues": state["active_queues"],
        "device_quarantined": state["device_quarantined"],
        "runtime_state_path": str(state_path),
        "observed_ns": time.time_ns(),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device")
    parser.add_argument("--state", type=Path,
                        default=Path(os.environ.get("GFX803_TELEMETRY_STATE",
                                                   "/run/gfx803/telemetry.json")))
    parser.add_argument("--sysfs-root", type=Path, default=Path("/sys"))
    parser.add_argument("--display-reservation-bytes", type=int,
                        default=int(os.environ.get("GFX803_DISPLAY_RESERVATION_BYTES",
                                                   str(512 * 1024 * 1024))))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = collect(args.device, args.state, args.display_reservation_bytes,
                         args.sysfs_root)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    if args.output.exists():
        parser.error("refuse to overwrite existing telemetry snapshot")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    tmp = args.output.with_suffix(args.output.suffix + ".partial")
    tmp.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    tmp.replace(args.output)
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
