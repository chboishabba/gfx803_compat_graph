#!/usr/bin/env python3
"""Compile the exact added reservation method against a CPU-only fake queue.

No ROCr library, device open, GPU execution, or driver compilation.
"""
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / "patches/rocr/gfx803-schaka-bounded-ring-reservation-rfc.patch"

HARNESS = r'''
#include <atomic>
#include <cassert>
#include <chrono>
#include <cstdint>
#include <thread>

namespace os { void YieldThread() { std::this_thread::yield(); } }
struct Queue {
  struct Handle { uint32_t size = 4; } handle;
  std::atomic<uint64_t> r{0}, w{0};
  std::atomic<bool> lose{false};
  Handle* public_handle() { return &handle; }
  uint64_t LoadWriteIndexAcquire() { return w.load(std::memory_order_acquire); }
  uint64_t LoadReadIndexAcquire() { return r.load(std::memory_order_acquire); }
  uint64_t CasWriteIndexAcqRel(uint64_t expected, uint64_t value) {
    if (lose.exchange(false)) w.fetch_add(1);  // a competing reservation
    w.compare_exchange_strong(expected, value, std::memory_order_acq_rel);
    return expected;
  }
};
struct BlitKernel {
  Queue* queue_;
  bool TryAcquireWriteIndex(uint32_t num_packet, uint64_t& write_index);
};
#include "ring_impl.inc"
int main() {
  Queue q; BlitKernel b{&q}; uint64_t start = 99;
  assert(!b.TryAcquireWriteIndex(0, start) && q.w == 0 && start == 99);
  assert(!b.TryAcquireWriteIndex(5, start) && q.w == 0);
  q.r=5; q.w=7;
  assert(b.TryAcquireWriteIndex(2, start) && start == 7 && q.w == 9);
  start=99;
  assert(!b.TryAcquireWriteIndex(1, start) && q.w == 9 && start == 99);
  q.r=0; q.w=0; q.lose=true;
  assert(b.TryAcquireWriteIndex(2, start) && start == 1 && q.w == 3);
  q.r=UINT64_MAX-2; q.w=UINT64_MAX-1;
  assert(!b.TryAcquireWriteIndex(2, start) && q.w == UINT64_MAX-1);
  q.r=0; q.w=0;
  uint64_t first=99, second=99; bool a=false,c=false;
  std::thread t1([&]{a=b.TryAcquireWriteIndex(2, first);});
  std::thread t2([&]{c=b.TryAcquireWriteIndex(2, second);});
  t1.join(); t2.join();
  assert(a && c && q.w == 4 && ((first==0 && second==2)||(first==2 && second==0)));
  q.r=5; q.w=4; start=99;
  assert(!b.TryAcquireWriteIndex(1,start) && q.w==4 && start==99);
}
'''


class RingReservationNativeTest(unittest.TestCase):
    def test_patched_method(self):
        lines = PATCH.read_text().splitlines()
        start = next(i for i, line in enumerate(lines)
                     if line.startswith("+bool BlitKernel::TryAcquireWriteIndex("))
        end = next(i for i in range(start + 1, len(lines)) if lines[i] == "+}")
        method = lines[start:end + 1]
        self.assertTrue(all(line.startswith("+") for line in method))
        with tempfile.TemporaryDirectory(prefix="gfx803-ring-cpu-") as tmp:
            tmp = Path(tmp)
            (tmp / "ring_impl.inc").write_text("\n".join(line[1:] for line in method) + "\n")
            (tmp / "harness.cpp").write_text(HARNESS)
            subprocess.run(["c++", "-std=c++17", "-Wall", "-Wextra", "-Werror",
                            "-pthread", str(tmp / "harness.cpp"), "-o", str(tmp / "harness")],
                           check=True, timeout=90)
            subprocess.run([str(tmp / "harness")], check=True, timeout=12)


if __name__ == "__main__":
    unittest.main()
