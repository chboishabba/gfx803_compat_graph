#!/usr/bin/env python3
"""Read cached PCI/IOMMU sysfs topology. Never authorize retirement or power changes."""
import argparse
import json
from pathlib import Path
import re

BDF = re.compile(r"[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]")
FIELDS = ("vendor", "device", "class", "power_state", "d3cold_allowed",
          "subsystem_vendor", "subsystem_device", "revision")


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


def cached_hex64(path):
    # Intel iommu.c cap_show/ecap_show expose cached values as %llx.
    raw = value(path)
    if raw is None or not re.fullmatch(r"[0-9a-fA-F]{1,16}", raw):
        return None
    n = int(raw, 16)
    return n if n != (1 << 64) - 1 else None


def intel_iommu_capabilities(dev, bdf):
    unit = link(dev / "iommu")
    reverse = link(Path(unit) / "devices" / bdf) if unit else None
    attached_link_matches = bool(unit and reverse and reverse == link(dev))
    cap = ecap = None
    if attached_link_matches:
        cap = cached_hex64(Path(unit) / "intel-iommu/cap")
        ecap = cached_hex64(Path(unit) / "intel-iommu/ecap")

    def bit(n, i):
        return None if n is None else bool(n & (1 << i))

    # Exact v7.3 drivers/iommu/intel/iommu.h capability masks.
    # Scalable mode support is not scalable mode enablement; the native
    # candidate also requires intel_iommu_sm, live QI and context checks.
    return dict(unit=unit, reverse_link_matches=attached_link_matches,
                cap=cap, ecap=ecap,
                read_drain=bit(cap, 55), write_drain=bit(cap, 54),
                queued_invalidation=bit(ecap, 1),
                device_iotlb_support=bit(ecap, 2),
                page_request_support=bit(ecap, 29),
                pasid_support=bit(ecap, 40),
                scalable_mode_support=bit(ecap, 43))


POWER_RESOURCE_GROUPS = ("D0", "D1", "D2", "D3hot", "wakeup")
DMI_FIELDS = ("board_vendor", "board_name", "bios_version", "bios_date")


def firmware_power_resources(sysroot, dev):
    """Observe the kernel's exported ACPI resource links, never evaluate AML.

    None means unavailable or incomplete, not absence of a firmware method.
    Resource identities are topology, not electrical or wake-exclusion proof.
    """
    node = link(dev / "firmware_node")
    if node is None or not Path(node).is_relative_to(sysroot):
        return None
    groups = {}
    for state in POWER_RESOURCE_GROUPS:
        directory = Path(node) / ("power_resources_" + state)
        groups[state] = None
        try:
            entries = sorted(directory.iterdir())
            if not entries or len(entries) > 64:
                continue
            targets = [link(entry) for entry in entries]
            if all(target is not None and Path(target).is_relative_to(sysroot)
                   for target in targets):
                groups[state] = sorted(set(targets))
        except OSError:
            pass
    return dict(node=node, resource_sets=groups)


def platform_power_inventory(sysroot, bus, records):
    """Include each companion function and enumerated upstream bridge."""
    names = set(records)
    for record in records.values():
        names.update(record["upstream"] or [])
    nodes = {name: firmware_power_resources(sysroot, bus / name)
             for name in sorted(names)}
    # Reverse relation identifies shared exported resources. Missing links
    # are unknown: this is not an exhaustive ACPI dependency graph.
    shared = {}
    for name, node in nodes.items():
        if node is None:
            continue
        for state, resources in node["resource_sets"].items():
            for resource in resources or []:
                shared.setdefault(resource, []).append([name, state])
    return dict(dmi={field: value(sysroot / "class/dmi/id" / field)
                     for field in DMI_FIELDS}, nodes=nodes,
                resource_users=shared,
                complete_power_coverage=False,
                wake_exclusion_proven=False)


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
                             intel_iommu=intel_iommu_capabilities(dev, name),
                             firmware_node=link(dev / "firmware_node"),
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
    host_reasons = list(reasons)
    c = t["intel_iommu"]
    if not c["reverse_link_matches"]:
        host_reasons.append("specific IOMMU unit not linked bidirectionally")
    for field in ("read_drain", "write_drain", "queued_invalidation"):
        if c[field] is not True:
            host_reasons.append("cached Intel capability not established: " + field)
    if t["path"] != resolved:
        host_reasons.append("PCI identity changed during snapshot")
    if len(siblings) != 1:
        reasons.append("companion functions require separate power-domain coverage")
    if t["d3cold_allowed"] != "1":
        reasons.append("D3cold policy not enabled or not exposed")
    if t["path"] != resolved:
        reasons.append("PCI identity changed during snapshot")
    return dict(target=bdf, functions=records, blockers=reasons,
                host_capability_blockers=host_reasons,
                platform_power=platform_power_inventory(sysroot, bus, records))


def snapshot(sysroot, bdf):
    first = inventory(sysroot, bdf)
    second = inventory(sysroot, bdf)
    stable = first == second
    return dict(schema="gfx803.pci-topology-preflight.v3", **second,
                repeated_snapshot_equal=stable,
                candidate_topology_only=stable and not second["blockers"],
                host_capability_candidate_only=(stable and
                    second.get("host_capability_blockers") == []),
                host_dma_isolated=False, local_power_isolated=False,
                physical_retirement_certified=False, same_boot_admitted=False,
                gpu_executed=False, deployment_authorized=False,
                caveats=["Default domain type is not the current attached domain.",
                         "IOMMU groups do not prove requester-alias completeness.",
                         "Cached CAP/ECAP bits are capability, not live enablement, bounded drain or isolation.",
                         "Host capability screening does not establish local power isolation or MMU completion.",
                         "Power state and D3cold policy are cached software values, not rail measurements.",
                         "ACPI resource links are exported dependencies, not a complete rail graph or proof of power removal.",
                         "Missing ACPI links do not establish absence of _PR3 or wake paths.",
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
