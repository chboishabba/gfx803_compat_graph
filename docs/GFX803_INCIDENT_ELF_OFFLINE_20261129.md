# Incident-bound offline ELF cut — 29 November

Case 4 frozen. No GPU launches or trace activation. The previous dd0b4030
inventory is not evidence for c1ad552a. This cut reads the exact incident
ELF, checks SHA and Build ID, inventories host symbols and relocations,
extracts fatbin bytes by ELF section extent (does not rewrite ELF), reuses
CCOB and AMDGPU note decoders, checkpoints every member, retains ROCprim
sort-family names and metadata. No fixed member count assumption.
The retained successful-run preflights are compared only after verifying
their original receipt hashes. Missing original historical environment
is explicitly unknown. Host symbol and device name matches do not prove
registration-call argument mapping, build linkage or historical dispatch.

Run only CPU-side with ordinary Python (no torch/ROCm preload needed):
```sh
python3 -m unittest discover -s tests -p 'test_gfx803_incident_elf_offline.py' -v
python3 scripts/gfx803_incident_elf_offline.py \
 --elf /nix/store/vq1lgpc49im7qvvxgxabykyfs47l2ykb-gfx803-schaka101-torch-candidate-overlay/torch-site/torch/lib/libtorch_hip.so \
 --bundler /nix/store/5dbvxcs7l4mvnj1cq3ybbkdm15jpvqr9-staged-rocm/core-10.1/lib/llvm/bin/clang-offload-bundler \
 --baseline-dir /mnt/truenas/comet-net/experiments/gfx803_case4_baseline_20261129-110303 \
 --profile-dir /mnt/truenas/comet-net/experiments/gfx803_case4_one_shot_20261129-103823 \
 --out /mnt/truenas/comet-net/experiments/gfx803_incident_elf_offline_20261129
```
Outputs comparison.json, host.json, device.json. Failed/unknown metadata
is not absence; incomplete results return 2. A target not listed is
reported explicitly. No automatic recovery, execution or retry.
New tests source-written, execution pending. Exact registration argument
mapping and original build manifest remain next cut; no physical gates
promoted. Raw trace CSV, SVM and historical state remain separate evidence.
