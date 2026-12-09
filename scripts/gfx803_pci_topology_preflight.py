#!/usr/bin/env python3
"""Read cached PCI/IOMMU sysfs topology. Never authorize retirement or power changes."""
import argparse
import json
from pathlib import Path
import re

BDF = re.compile(r"[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]")
FIELDS = ("vendor", "device", "class", "power_state", "d3cold_allowed")


def value(path):
    try:
        return path.read_text().strip()
    except OSError:
        return None


def link(path):
    try:
        return str(path.resolve(strict=True)) if path.is_symlink() else None
    except (OSError, RuntimeError):
        return None


def inventory(sysroot, bdf):
    if not BDF.fullmatch(bdf):
        raise ValueError("canonical lowercase PCI BDF required")
    bus = sysroot / "bus/pci/devices"
    target = bus / bdf
    resolved = link(target)
    if resolved is None:
        raise ValueError("PCI function not present as a sysfs link")
    siblings = sorted(p.name for p in bus.iterdir()
                      if BDF.fullmatch(p.name) and p.name[:-1] == bdf[:-1])
    if len(siblings) > 8 or bdf not in siblings:
        raise ValueError("inconsistent PCI function inventory")
    records = {}
    for name in siblings:
        dev = bus / name
        loc = link(dev)
        group = link(dev / "iommu_group")
        members = None
        group_type = None
        if group is not None:
            g = Path(group)
            try:
                entries = sorted(p.name for p in (g / "devices").iterdir())
                if len(entries) <= 256 and all(BDF.fullmatch(p) for p in entries):
                    members = entries
            except OSError:
                pass
            group_type = value(g / "type")
        records[name] = dict(path=loc, driver=link(dev / "driver"),
                             iommu_group=group, members=members,
                             default_domain_type=group_type,
                             upstream=[p.name for p in Path(loc).parents
                                       if BDF.fullmatch(p.name)] if loc else None,
                             **{f: value(dev / f) for f in FIELDS})
    t = records[bdf]
    reasons = []
    if t["vendor"] != "0x1002":
        reasons.append("not confirmed AMD PCI function")
    if t["members"] != [bdf]:
        reasons.append("singleton requester group not established")
    if t["default_domain_type"] != "DMA":
        reasons.append("strict DMA default domain not observed")
    if len(siblings) != 1:
        reasons.append("companion functions require separate power-domain coverage")
    if t["d3cold_allowed"] != "1":
        reasons.append("D3cold policy not enabled or not exposed")
    if t["path"] != resolved:
        reasons.append("PCI identity changed during snapshot")
    return dict(target=bdf, functions=records, blockers=reasons)


def snapshot(sysroot, bdf):
    first = inventory(sysroot, bdf)
    second = inventory(sysroot, bdf)
    stable = first == second
    return dict(schema="gfx803.pci-topology-preflight.v1", **second,
                repeated_snapshot_equal=stable,
                candidate_topology_only=stable and not second["blockers"],
                host_dma_isolated=False, local_power_isolated=False,
                physical_retirement_certified=False, same_boot_admitted=False,
                gpu_executed=False, deployment_authorized=False,
                caveats=["Default domain type is not the current attached domain.",
                         "IOMMU groups do not prove requester-alias completeness.",
                         "Power state and D3cold policy are cached software values, not rail measurements.",
                         "Equal snapshots do not exclude intervening topology changes."])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bdf", required=True)
    p.add_argument("--sysroot", type=Path, default=Path("/sys"))
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    report = snapshot(a.sysroot.resolve(strict=True), a.bdf)
    with a.out.open("x") as f:
        json.dump(report, f, indent=2, sort_keys=True)
        f.write("\n")


if __name__ == "__main__":
    main()
