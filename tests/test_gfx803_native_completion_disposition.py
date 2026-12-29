"""CPU-only extracted ROCr method regression. No GPU or driver access."""
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

PATCH = Path(__file__).resolve().parents[1] / "patches/rocr/gfx803-schaka-parent-and-sync-retirement-rfc.patch"


class CompletionDispositionTest(unittest.TestCase):
    def test_native_method(self):
        added = "\n".join(line[1:] for line in PATCH.read_text().splitlines()
                          if line.startswith("+") and not line.startswith("+++"))
        match = re.search(r"hsa_status_t BlitKernel::WaitForOwnedCompletion\(bool retain_on_failure\) \{.*?\n\}", added, re.S)
        self.assertIsNotNone(match)
        prefix = r"""
#include <atomic>
#include <chrono>
#include <mutex>
#include <thread>
#include <cstdio>
#include <cassert>
using hsa_status_t=int;
constexpr int HSA_STATUS_SUCCESS=0,HSA_STATUS_ERROR=1;
namespace os { void YieldThread(){std::this_thread::yield();} }
namespace core { struct Signal { std::atomic<int> value{1}; std::atomic<bool> valid{true}; static Signal* Convert(Signal* p){return p;} bool IsValid(){return valid.load();} int LoadAcquire(){return value.load(std::memory_order_acquire);} }; }
struct BlitKernel { core::Signal* completion_signal_; std::mutex kernarg_lock_; bool retained_copy_uncertain_=false,kernarg_closing_=false; hsa_status_t WaitForOwnedCompletion(bool); };
"""
        suffix = r"""
int main(){
  {core::Signal s; s.value=0; BlitKernel b{&s,{}}; assert(b.WaitForOwnedCompletion(false)==0); assert(!b.kernarg_closing_);}
  {core::Signal s; s.valid=false; BlitKernel b{&s,{}}; assert(b.WaitForOwnedCompletion(true)==1); assert(b.kernarg_closing_ && b.retained_copy_uncertain_);}
  {core::Signal s; s.valid=false; BlitKernel b{&s,{}}; std::atomic<bool> returned=false; std::thread t([&]{assert(b.WaitForOwnedCompletion(false)==0);returned=true;}); std::this_thread::sleep_for(std::chrono::milliseconds(20)); assert(!returned); s.value=-1;s.valid=true;std::this_thread::sleep_for(std::chrono::milliseconds(20));assert(!returned);s.value=0;t.join();assert(returned&&b.kernarg_closing_);}
  {core::Signal s; BlitKernel b{&s,{}}; std::thread t([&]{std::this_thread::sleep_for(std::chrono::milliseconds(20));s.value=0;});assert(b.WaitForOwnedCompletion(false)==0);t.join();assert(!b.kernarg_closing_);}
  {core::Signal s; BlitKernel b{&s,{}}; assert(b.WaitForOwnedCompletion(true)==1); assert(b.kernarg_closing_ && b.retained_copy_uncertain_);}
}
"""
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "test.cpp"
            exe = Path(td) / "test"
            src.write_text(prefix + match.group(0) + suffix)
            subprocess.run(["c++", "-std=c++17", "-Wall", "-Wextra", "-Werror", "-pthread", str(src), "-o", str(exe)], check=True, timeout=30)
            subprocess.run([str(exe)], check=True, timeout=30)


if __name__ == "__main__":
    unittest.main()
