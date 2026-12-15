# Native factory handoff — 15 December 2026

> **Latest delivery scope (15 December):** [Schaka reuse-first handoff](GFX803_SCHAKA_REUSE_DELIVERY_20261215.md) and [controlling cut](GFX803_EVIDENCE_FIRST_DELIVERY_CUT_20261215.md) supersede earlier mandatory native-source acquisition/build instructions. The full native factory is deferred; preserve it and its checkpoints. Use the existing published reviewed candidate first. No new admission or kernel hardening.

> **Controlling priority correction (15 December):** [Evidence-first delivery cut](GFX803_EVIDENCE_FIRST_DELIVERY_CUT_20261215.md) supersedes earlier P0 assignments. Comprehensive physical teardown is frozen research, not a compatibility delivery gate. Retain historical receipts and excluded candidates; no new admission.

Source implementation: current branch fix/gfx803-c1b-kfd-recovery-model.
Local agent: acquire exact source inputs, evaluate and compile. Do not
replace missing native dependencies with stock ROCm or silently choose
imported SDK mode. All new outputs are candidates, not release evidence.

## Inputs and build frontier

1. Reuse prospective-source-plan.json, native-sdk-sources.json,
   native-cget-sources.json under nix/gfx803, and the existing
   scripts/gfx803_native_source_hashes.py acquisition/checkpoint workflow.
   Retain exact revisions, submodule modes and fixed-output hashes.
   Acquire the MIGraphX Eigen archive hash and rocFFT SQLite hash;
   rocFFT additionally checks the upstream SHA3-256 for 3.51.3.
2. Evaluate nix/gfx803/native-factory.nix with useNativeSdk=true and
   exact native SDK/CGet inputs. First build compiler and independent
   rocm-core/rocprofiler-register owners; then ROCr/CLR; early math
   owners rocRAND/rocPRIM/hipRAND/hipBLAS-common; patched BLAS, MIOpen,
   solver, SGEMM shim; downstream ancillary math and system owners,
   MIGraphX and Triton. Respect the evaluated dependency graph rather
   than forcing a serial rebuild of independent nodes.
3. Resolve framework Python environments separately using
   framework-python-source-requirements.json. Use frameworkInputs
   buildPythonByComponent and buildPythonLocks where appropriate.
   Keep the reviewed torch source/patch unchanged. Supply runtimePythonLock
   for final environment snapshot comparison. Record resolved archive
   hashes separately: metadata snapshots are not package-byte locks.
4. Build actual framework wheels and final closure. Collect output
   store paths, derivation and closure identities, source hashes,
   CMake selections, build logs, ELF/fatbin/ABI evidence and CPU import
   and loader receipts. Report the first exact failure with component,
   revision, configuration, stderr and missing owner; do not mask it.
   hipBLASLt host ABI candidate needs explicit qualification: gfx942
   metadata is not gfx803 device capability. RCCL and remaining SDK
   gaps must be tracked, not silently omitted from original compatibility.

## Acceptance limits

No repeated paid TopK benchmark, no GPU execution for factory bring-up,
no routine restart, host fallback, CI or upstream communication. The
two new physical recovery candidates remain excluded; do not stage them
into the active ordered series or deploy them. Do not equate a successful
build or CPU import with a qualified physical recovery or release.
Preserve existing published reviewed candidate and receipt identities.

## Later continuation

Acquire only the new HIPIFY and libhipcxx hashes in addition to unpaid
previous inputs. The source-hash helper now accepts an exact monotonic
inventory extension, not changed prior source rows. The factory wires
native HIPIFY, libhipcxx headers/config and an explicit gfx803 RCCL
candidate; report actual compile failures rather than substituting newer
device architecture. Preserve exact original dependency configurations.
Final assembly additionally records selected import mappings and expanded
host ELF linkage checks.

For the separate already-published reviewed wheel, the restore runner
scripts/gfx803_topk_reviewed_restore.py is available on a genuinely
independent clean Nix client, with the intended cache key already trusted.
It is CPU-only, bounded and resumable, and does not modify live links.
The runner's result does not self-certify independent client provenance.
The two added QI backing/admission patches are also excluded from deployment.

## Python archive correspondence and Triton lock continuation

The existing Python closure auditor now supports `--archive-dir WHEELHOUSE --archive-out RECEIPT` with optional `--archive-lock EXPECTED` on the exact selected interpreter. It refuses missing, extra, duplicate, incompatible or metadata-mismatched wheels and records archive SHA-256. Use distinct offline wheelhouses per environment, containing exactly the distributions in its snapshot. The receipt verifies wheel archive/metadata correspondence, not installed-file integrity or Nix package derivation equivalence. Nix-built packages whose metadata does not match the archive are refused rather than substituted. No resolver or network operation.

Frameworks accept `buildPythonWheelhouses` and `buildPythonArchiveLocks` by component. Triton now snapshots its selected Python, with `tritonBuildPythonLock`, `tritonBuildPythonWheelhouse`, `tritonBuildPythonArchiveLock` factory inputs. Final assembly accepts `runtimePythonWheelhouse` and `runtimePythonArchiveLock`. Omitted locks remain candidate-only, not qualification. Actual resolved archives and hashes remain acquisition obligations. Nix evaluation/build not performed.

Final runtime candidate now installs `bin/gfx803-native-python`; the build-time dependency/import checks use this same launcher with GPU visibility disabled. Actual Nix build and loader qualification remain local.
