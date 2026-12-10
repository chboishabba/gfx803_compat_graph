#!/usr/bin/env python3
"""Offline RADV incident attribution; never loads Vulkan or runs the binary."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

SHA = '0580ed99c59877b82218f842bbbc3625ee5e3b1230d0290176b016cc51bb445b'
BUILD = 'a25872a9e22dc4cd4a2ebb9a49170caa56dcd54c'
BASE = 0x7f446a2ce000
EXEC_MAP = (0x7f446a2df000, 0x7f446ac8e000, 0x11000)
POINTS = {'fault': 0x192966, 'preceding_call': 0x192960,
          'callee': 0x97c610, 'frame_1_return': 0x174b2f,
          'frame_2_return': 0x174ffb, 'frame_3_return': 0x1752d9,
          'frame_4_return': 0x175563}


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def command(*args):
    return subprocess.check_output([str(a) for a in args], text=True, timeout=90,
                                   env={**os.environ, 'LC_ALL': 'C', 'DEBUGINFOD_URLS': ''})


def build_id(path):
    ids = set(re.findall(r'Build ID:\s*([0-9a-fA-F]+)', command('readelf', '-n', path)))
    if len(ids) != 1:
        raise ValueError('unique ELF build ID required')
    return ids.pop().lower()


def executable_loads(path):
    loads = []
    for line in command('readelf', '-Wl', path).splitlines():
        p = line.split()
        if p and p[0] == 'LOAD' and 'E' in p[6:-1]:
            off, va, size = int(p[1], 16), int(p[2], 16), int(p[4], 16)
            if size and off + size <= path.stat().st_size:
                loads.append((off, va, size))
    if not loads:
        raise ValueError('no file-backed executable LOAD segments')
    return loads


def resolve(elf, debug, *, expected_sha, expected_build, points, base, mapping):
    elf = elf.resolve(strict=True)
    if digest(elf) != expected_sha or build_id(elf) != expected_build:
        raise ValueError('wrong incident ELF identity')
    debug = debug.resolve(strict=True) if debug is not None else None
    if debug is not None and build_id(debug) != expected_build:
        raise ValueError('wrong debug ELF build ID')
    if debug is not None and not re.search(r'\.(?:z?debug_info)\s', command('readelf', '-WS', debug)):
        raise ValueError('debug info section absent')
    symbol_file = debug or elf
    debug_sha = digest(debug) if debug else None
    loads = executable_loads(elf)
    lo, hi, file_off = mapping
    rows = {}
    for name, va in points.items():
        if type(va) is not int or not lo <= base + va < hi:
            raise ValueError('point outside retained executable mapping: ' + name)
        hits = [(off + va - start) for off, start, size in loads if start <= va < start + size]
        if len(hits) != 1 or hits[0] != file_off + base + va - lo:
            raise ValueError('ELF LOAD/file mapping disagreement: ' + name)
        output = command('addr2line', '-f', '-C', '-i', '-e', symbol_file, hex(va))
        rows[name] = dict(virtual_address=hex(va), file_offset=hex(hits[0]),
                          runtime_address=hex(base + va), symbol_lines=output.splitlines())
    if digest(elf) != expected_sha or (debug is not None and digest(debug) != debug_sha):
        raise ValueError('input changed during offline resolution')
    return dict(elf_sha256=expected_sha, build_id=expected_build, debug_sha256=debug_sha,
                points=rows, gpu_executed=False, causal_repair_proven=False,
                historical_shader_identified=False, physical_retirement_certified=False)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--elf', type=Path, required=True)
    p.add_argument('--debug', type=Path)
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args()
    if a.out.exists():
        p.error('refusing to overwrite evidence')
    result = resolve(a.elf, a.debug, expected_sha=SHA, expected_build=BUILD,
                     points=POINTS, base=BASE, mapping=EXEC_MAP)
    with a.out.open('x') as f:
        json.dump(result, f, indent=2, sort_keys=True)
        f.write('\n')


if __name__ == '__main__':
    main()
