#!/usr/bin/env python3
"""Compile the actual RFC admission primitive; no GPU or installed driver access."""
import pathlib
import re
import subprocess
import tempfile

root = pathlib.Path(__file__).resolve().parents[1]
patch = (root / "patches/rocr/gfx803-public-status-api-rundown-rfc.patch").read_text()
added = "\n".join(line[1:] for line in patch.splitlines() if line.startswith("+") and not line.startswith("+++"))
gate = re.search(r"^class PublicApiRundown \{.*?^\};", added, re.M | re.S)
assert gate, "admission class missing"
with tempfile.TemporaryDirectory() as td:
    p = pathlib.Path(td)
    (p / "gate.hpp").write_text("#pragma once\n#include <atomic>\n#include <cstdint>\n#include <cassert>\nnamespace rocr { namespace core {\n" + gate.group() + "\n}}\n")
    (p / "other.cpp").write_text('#include "gate.hpp"\nbool close_other() { return rocr::core::PublicApiRundown::TryClose(); }\n')
    (p / "test.cpp").write_text(r'''#include "gate.hpp"
#include <thread>
#include <cstdio>
using Gate = rocr::core::PublicApiRundown;
bool close_other();
int main() {
  { Gate::Guard a; assert(a); assert(!close_other()); { Gate::Guard b; assert(b); assert(!close_other()); } assert(!close_other()); }
  assert(close_other()); assert(Gate::IsClosed()); { Gate::Guard refused; assert(!refused); } assert(!Gate::TryClose()); Gate::Reopen();
  { Gate::Guard a; assert(a); } assert(close_other()); Gate::Reopen();
  std::atomic<bool> ready{false}, release{false};
  std::thread t([&] { Gate::Guard g; assert(g); ready.store(true); while (!release.load()) std::this_thread::yield(); });
  while (!ready.load()) { std::this_thread::yield(); } assert(!close_other()); release.store(true); t.join(); assert(close_other()); Gate::Reopen();
  for (int i=0;i<500;i++) {
    std::atomic<bool> start{false}; std::atomic<int> disposition{0};
    std::thread worker([&]{ while(!start.load()) std::this_thread::yield(); Gate::Guard g; disposition.store(g?1:2); if(g) while(disposition.load()==1) std::this_thread::yield(); });
    start.store(true); bool closed=close_other(); while(disposition.load()==0) std::this_thread::yield();
    if(closed) { assert(disposition.load()==2); assert(Gate::IsClosed()); } else { assert(disposition.load()==1); }
    disposition.store(3); worker.join(); if (!closed) assert(close_other()); Gate::Reopen();
  }
  std::puts("PASS: nested, cross-TU, closed refusal, reopen, active host call, 500 close/admit races");
}
''')
    subprocess.run(["c++", "-std=c++17", "-Wall", "-Wextra", "-Werror", "-pthread", "test.cpp", "other.cpp", "-o", "test"], cwd=p, check=True, timeout=60)
    subprocess.run([str(p / "test")], cwd=p, check=True, timeout=10)
