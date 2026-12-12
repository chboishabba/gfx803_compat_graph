#!/usr/bin/env python3
"""Offline Gate F loader provenance audit. Never loads a runtime or opens a GPU.
Candidate identity is not incident identity: independent expected hashes required.
Reference blob checks are not proof of the deployed patched source.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import unittest

REF = "7da43026e4f2ef7600433c38c820732f7a205d22"
PREFIX = "projects/rocr-runtime/runtime/hsa-runtime"
BLOBS = {
    "core/runtime/amd_blit_kernel.cpp": "94958c0cafd6c0735755fc1908adad78079b4733",
    "core/runtime/amd_loader_context.cpp": "89a65765ca4265f4ab0b63aa6e31f0d8c3bd2ea0",
    "core/runtime/amd_gpu_agent.cpp": "d8d0713c361b869f0432335e5a2085d0ad691b5d",
    "core/runtime/interrupt_signal.cpp": "ef5db87c07f5eb1f5c4d64171e383403c007f6df",
    "loader/executable.cpp": "0fbb4a038f49f7425a63970c0ec4d07a7686a8e1",
}
# Exact recorded module-relative offsets, not reconstructed GPU PCs.
FRAMES = {
    0xb582a: "InterruptSignal::WaitRelaxed",
    0xb5a10: "InterruptSignal::WaitAcquire",
    0xa20d1: "hsa_signal_wait_scacquire",
    0x4d8c8: "BlitKernel::SubmitLinearCopyCommand",
    0x942f5: "RegionMemory::Freeze",
    0x11291a: "ExecutableImpl::Freeze",
    0x113ae0: "AmdHsaCodeLoader::FreezeExecutable",
    0xa4b3c: "hsa_executable_freeze",
}
def blob_sha(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()

def source_audit(root):
    rows = {}
    for name, expected in BLOBS.items():
        p = root / PREFIX / name
        actual = blob_sha(p.read_bytes()) if p.is_file() else None
        rows[name] = {"actual": actual, "expected": expected,
                      "status": "match" if actual == expected else
                      "missing" if actual is None else "different"}
    return {"reference": REF, "files": rows,
            "reference_exact": all(x["status"] == "match" for x in rows.values()),
            "deployed_source_proven": False}

def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def identity_status(actual_sha, ids, expected_sha, expected_id):
    if not expected_sha or not expected_id:
        return "candidate_only"
    if not re.fullmatch(r"[0-9a-f]{64}", expected_sha) or not re.fullmatch(r"[0-9a-f]+", expected_id):
        raise ValueError("malformed expected identity")
    return "matches_supplied_identity" if (actual_sha == expected_sha and
            set(ids) == {expected_id}) else "mismatch"

def readelf(path, arg):
    return subprocess.check_output(["readelf", arg, str(path)], text=True,
                                   errors="replace", timeout=90)

def parse_symbols(table):
    rows = []
    for line in table.splitlines():
        m = re.match(r"^\s*\d+:\s+([0-9a-fA-F]+)\s+(\d+)\s+FUNC\s+\S+\s+\S+\s+(\S+)\s+(.+)$", line)
        if m and m[3] != "UND" and int(m[2]):
            rows.append((int(m[1], 16), int(m[2]), m[4]))
    return sorted(set(rows))

def frame_candidates(symbols, offset):
    return [{"start": hex(a), "size": n, "symbol": name}
            for a, n, name in symbols if a <= offset < a + n]

def elf_audit(path, expected_sha=None, expected_id=None):
    p = path.resolve(strict=True)
    sha = digest(p)
    ids = sorted(set(re.findall(r"Build ID:\s*([0-9a-fA-F]+)", readelf(p, "-n"))))
    header = readelf(p, "-h")
    if not re.search(r"Type:\s+DYN\b", header):
        raise ValueError("expected shared-object ELF")
    # Module-relative offsets can be compared directly only if the ELF's
    # lowest load segment virtual address is zero. Otherwise refuse.
    ph = readelf(p, "-lW")
    loads = [int(m, 16) for m in re.findall(r"^\s*LOAD\s+0x[0-9a-fA-F]+\s+(0x[0-9a-fA-F]+)", ph, re.M)]
    if not loads or min(loads) != 0:
        raise ValueError("unverified module-relative address convention")
    symbols = parse_symbols(readelf(p, "-Ws"))
    rows = [{"module_offset": hex(pc), "reported_frame": name,
             "symbol_candidates": frame_candidates(symbols, pc)}
            for pc, name in FRAMES.items()]
    return {"candidate_path": str(p), "sha256": sha, "build_ids": ids,
            "identity_status": identity_status(sha, ids, expected_sha, expected_id),
            "expected_identity_origin_verified": False,
            "frame_candidates": rows, "incident_identity_proven": False,
            "first_stalled_packet_proven": False, "gpu_runs": 0}

class Tests(unittest.TestCase):
    def test_blob(self):
        self.assertEqual(blob_sha(b""), "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391")
    def test_missing_identity(self):
        self.assertEqual(identity_status("a"*64, ["b"], None, None), "candidate_only")
    def test_identity(self):
        self.assertEqual(identity_status("a"*64, ["b"], "a"*64, "b"), "matches_supplied_identity")
        self.assertEqual(identity_status("a"*64, ["b","c"], "a"*64, "b"), "mismatch")
        self.assertEqual(identity_status("c"*64, ["b"], "a"*64, "b"), "mismatch")
    def test_symbols(self):
        rows = parse_symbols("  1: 0000000000000010 4 FUNC GLOBAL DEFAULT 3 sample\n"
                             "  2: 0000000000000000 0 FUNC GLOBAL DEFAULT UND ext")
        self.assertEqual(len(frame_candidates(rows, 0x10)), 1)
        self.assertEqual(len(frame_candidates(rows, 0x13)), 1)
        self.assertFalse(frame_candidates(rows, 0x14))
    def test_missing_source(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            self.assertFalse(source_audit(Path(td))["reference_exact"])

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-root", type=Path)
    p.add_argument("--elf", type=Path)
    p.add_argument("--expected-sha256")
    p.add_argument("--expected-build-id")
    p.add_argument("--self-test", action="store_true")
    args = p.parse_args()
    if args.self_test:
        return 0 if unittest.TextTestRunner(verbosity=2).run(
            unittest.defaultTestLoader.loadTestsFromTestCase(Tests)).wasSuccessful() else 1
    if not args.source_root and not args.elf:
        p.error("supply --source-root or --elf")
    if bool(args.expected_sha256) != bool(args.expected_build_id):
        p.error("supply both independent identity values or neither")
    result = {"gpu_runs": 0, "root_cause": "unresolved"}
    if args.source_root:
        result["source"] = source_audit(args.source_root)
    if args.elf:
        result["elf"] = elf_audit(args.elf, args.expected_sha256, args.expected_build_id)
    print(json.dumps(result, indent=2))
    return 2 if (result.get("source", {}).get("reference_exact") is False or
                 result.get("elf", {}).get("identity_status") == "mismatch") else 0
if __name__ == "__main__":
    raise SystemExit(main())
