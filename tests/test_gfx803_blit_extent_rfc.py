"""CPU-only tests of the RFC's exact arithmetic helper and reservation ordering.

No ROCr loading, no device access. The schedule is a conditional reference
counterexample, not a hardware reproduction or proof of incident reachability.
"""
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class BlitExtent(unittest.TestCase):
    def test_native_range_helper(self):
        patch = (ROOT / "patches/rocr/gfx803-blit-extent-admission-rfc.patch").read_text()
        added = "\n".join(s[1:] for s in patch.splitlines()
                          if s.startswith("+") and not s.startswith("+++"))
        start = added.index("static bool BlitRangeValid(")
        end = added.index("\n}", start) + 2
        helper = added[start:end]
        source = """#include <cstdint>
#include <cstddef>
#include <limits>
#include <cassert>
using std::size_t;
""" + helper + """
int main() {
  const auto m = std::numeric_limits<uintptr_t>::max();
  assert(BlitRangeValid(0, 0));
  assert(!BlitRangeValid(0, 1));
  assert(BlitRangeValid(1, m - 1));
  assert(!BlitRangeValid(1, m));
  assert(BlitRangeValid(m - 1, 1));
  assert(!BlitRangeValid(m - 1, 2));
  assert(!BlitRangeValid(m, 1));
  assert(BlitRangeValid(m, 0));
  for (uintptr_t tail = 0; tail < 512; ++tail)
    for (size_t n = 0; n < 512; ++n)
      assert(BlitRangeValid(m - tail, n) == (n <= tail));
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            src = pathlib.Path(tmp) / "bounds.cpp"
            exe = pathlib.Path(tmp) / "bounds"
            src.write_text(source)
            subprocess.run(["c++", "-std=c++17", "-Wall", "-Wextra",
                            "-Werror", str(src), "-o", str(exe)],
                           check=True, timeout=20)
            subprocess.run([str(exe)], check=True, timeout=5)

    def test_separate_ring_and_kernarg_reservations_can_alias(self):
        for capacity in (2, 4, 64, 256):
            with self.subTest(capacity=capacity):
                args = [None] * capacity
                packet_args = {}
                # Packet 0 reserves first but pauses before allocating args.
                # Later reserved packets get their args first.
                for counter, packet in enumerate([*range(1, capacity), 0]):
                    idx = counter & (capacity - 1)
                    args[idx] = packet
                    packet_args[packet] = idx
                # CP consumes exactly packet 0. Packet 1 is still unconsumed.
                rptr = 1
                write_index = capacity
                self.assertLessEqual(write_index + 1 - rptr, capacity)
                idx = capacity & (capacity - 1)
                self.assertEqual(args[idx], 1)
                self.assertEqual(packet_args[1], idx)
                args[idx] = write_index
                self.assertNotEqual(args[packet_args[1]], 1)


if __name__ == "__main__":
    unittest.main()
