# December 14 same-boot compute experiment (one-shot, residual risk)

The [passive receipt](receipts/gfx803_topk_postfault_passive_operator_20261214.json)
demonstrates graphics continuity, not physical retirement of faulting PASID
102. The currently loaded driver did not emit a complete native retirement
certificate. The existing LILA recover() remains unavailable and ordinary
software-refusal admission does not apply. Do not clear state.json.

A separate empirical experiment, not a recovery authority, is prepared in
scripts/gfx803_topk_postfault_experiment.py. It is bound to this exact boot,
BDF, fault PID, control plan, known successful candidate plan/CSV and
original observer evidence. It requires the actual original candidate
files, a complete original parent journal observation, no further fault
lines, absence of the old PID, empty readable KFD process inventory and
positive same-client KWin progress. The original wheel and loaded HIP/HSA
are checked. Explicit interactive acceptance of a possible desktop/system
hang is mandatory. No general lease clearance or physical proof is implied.
The ordinary device remains blocked even after a pass. No reset, no control
replay, no other case, no full benchmark, no LILA training.

The experiment uses the existing supervisor lock, child lease lock, pinned
passive host observer and display progress owner, one durable per-boot
marker before spawn, a single fresh child, case 2 (known passing FP16
2048x128 k=8), one correctness call and one timed call, zero warmups,
90 s child timeout. A timeout is not a hardware guarantee. A missing
counter or journal, invalid historical receipt, fault, incorrect result or
failed observer refuses. No retry even after CPU-only failure after the
marker is consumed. The original lease and exact incident bytes are
preserved; a timeout may add the original supervisor fault sidecar.
A successful result is an empirical fresh compute observation only.

## CPU-only inspection first

Use the same actual candidate wrapper PY, same pinned LILA checkout and
candidate run directory as the successful December campaign. Authenticate
the existing restricted KWin reader in the operator's local tmux terminal.
No GPU commands on inspect.

    python3 -m unittest discover -s tests -p 'test_gfx803_topk_postfault_experiment.py' -v
    sudo -v
    "$PY" scripts/gfx803_topk_postfault_experiment.py inspect       --candidate /tmp/topk-candidate-run-88093814

If inspection succeeds, review its scope. The experimental execution
requires a separate explicit typed local acknowledgement of residual
risk and a fresh output directory. Save work and ensure recovery access
before deciding; decline if interruption is unacceptable. This is not
the normal TopK qualification entrypoint. A successful experiment does
not authorize any training or additional experiment.

    "$PY" scripts/gfx803_topk_postfault_experiment.py execute       --candidate /tmp/topk-candidate-run-88093814       --output /tmp/topk-postfault-one-shot-20261214

Retain the original blocked lease, one-shot marker, raw journal, observer
and all result files. Do not remove the marker or manually clear the lease.
The exact current source and policy tests are authored; not host executed.

## December 14 — empirical same-boot fresh compute PASS (superseding execution status)

[Operator result](receipts/gfx803_topk_postfault_experiment_operator_20261214.json): one-shot exit 0 on unchanged boot 3d4da2d4-d328-475a-afe7-086738b6740f after prior PID 988320 / PASID 102 VM fault. Original successful patched candidate, fresh PID 1102768, case 2 (2048x128 FP16 k=8), two TopK calls, correct values and indices, complete reported journal with no new fault lines, completed empirical-pass result. Together with the preceding positive same-client KWin counter and journal evidence this demonstrates scoped empirical graphics and fresh compute continuity without an observed reset. Original blocked lease and consumed one-shot marker retained. No general recovery admission, no retry, no physical retirement certificate, no long-duration stability or attribution to undeployed native patches. The 0.5494 ms single timed call with zero warmups is not a performance regression comparison against the original 50-iteration benchmark. Raw workstation files have not been independently retrieved; recorded hashes are operator supplied. Schaka's benchmark control was stopped by policy; subsequent compute was possible. The final reviewed-wheel CPU build and separate qualification remain our delivery responsibility. The current one-shot is consumed; do not execute its earlier instructions again.
