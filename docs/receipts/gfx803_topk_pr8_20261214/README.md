# RX 580 TopK benchmark follow-up — 14 December 2026

Scope: Schaka's [PR #8 review request](https://github.com/Schaka/rocm-gfx803/pull/8#issuecomment-6761369575). Same nine case definitions, order modified to preserve evidence, 10 warmups and 50 timed iterations. Native imported ROCm 10.1 with Nix overlay, not the original Docker command. Local runner checks equality of sorted value sets, gather consistency and distinct indices; it does not independently assert output ordering in this benchmark. Both reported runs used the same boot and ROCm/shim environment. The patched arm was the original November force-full-sort wheel, not a newly built final-review wheel.

## Results

- [patched.csv](patched.csv): 6/6 executed cases correct, 3 withheld. Operator reports exit 0, complete independent host observation, KWin activity during and after each case, zero kernel fault lines.
- [unpatched.csv](unpatched.csv): case 3 correct (0.4070 ms); case 5 GPU VM fault / SIGABRT, stopped before any further GPU work; cases 0/1/4 withheld and 6/7/8/2 not reached. No full control acceptance.
- Matched case 3: 0.4070 → 0.4301 ms (+5.68%). Case 5: control faulted, candidate correct at 3.1797 ms. No timing ratio for a fault.

These CSVs are **transcribed from the operator-reported December results**, formatted in case-ID order with explicit missing/fault dispositions. They are not the original byte streams or an independently verified raw receipt. Original candidate CSV SHA-256 reported: `091899600e7c186f7741b0aed93c63e9c4d545e360b59851fb379c6774893ded`. Original candidate and control reports are [candidate](../gfx803_topk_display_candidate_operator_20261214.json) and [control](../gfx803_topk_display_control_fault_operator_20261214.json). Raw local files have not been retrieved. Do not compare the hashes of the transcriptions to the original CSV.

### Historical context, not matched performance

| Case | Nov 14 unpatched ms | Dec 14 candidate ms | Change |
|---:|---:|---:|---:|
| 3 | 0.4290 | 0.4301 | +0.26% |
| 5 | 3.7567 | 3.1797 | -15.36% |
| 6 | 2.0603 | 1.9044 | -7.57% |
| 7 | 2.1426 | 1.8258 | -14.79% |
| 8 | 15.0219 | 12.7994 | -14.80% |
| 2 | 0.1456 | 0.1357 | -6.80% |

Historical baseline: [November unpatched CSV](../gfx803_topk_pr8_review_safe_20261114/unpatched.csv). The six historical timing differences are below +10%; these are not same-session matched measurements.

### Source and artifact boundary

PyTorch `2.14.0+gitd70fd61`, HIP `7.16.26385`, gfx803. Candidate wheel SHA-256 `0968548982ba69858d2dfe4ec0090ef1ce41ed610f0f9b3b9f38aebe0f0319eb`. Control libtorch_hip.so SHA-256 `41fa40318cd691357df2b956421e37f42588372b75f133ed64312121204ada36`. The final reviewed PR head `31606972555846a3d5ba15fc4abcc1d01cb09ef7` uses the same force-full-sort routing intent but its exact built artifact has not been established.

The pinned [TensorTopK.cpp](https://github.com/ROCm/pytorch/blob/d70fd61bab718a3d49b053efa8058efc0566b2b0/aten/src/ATen/native/cuda/TensorTopK.cpp) rejects full sort for multirow case 5, launches gather selection, then sorts selected results when sorted=true. The reported unpatched host stack `sortCommon<WarpMergeSort<128,64>>` is consistent with that post-selection route, not evidence of a fault in the patched full-input-sort path. Device instruction identity not established; no new RCA is needed to explain the routing workaround.

The affected boot remains blocked. No further control replay on the sole display GPU. Request maintainer agreement on the fault-limited comparison and separate final reviewed-wheel validation; general KFD recovery is independent.

[Reproduction, Nix overlay and final reviewed-build procedure](../../GFX803_SCHAKA_TOPK_REPRODUCTION_AND_REVIEWED_BUILD_20261214.md). Both arms ran today; the control fault was expected in class, and the original full-sort workaround remains supported. Final build closure is our own delivery responsibility.

## December 14 — empirical same-boot fresh compute PASS (superseding execution status)

[Operator result](../gfx803_topk_postfault_experiment_operator_20261214.json): one-shot exit 0 on unchanged boot 3d4da2d4-d328-475a-afe7-086738b6740f after prior PID 988320 / PASID 102 VM fault. Original successful patched candidate, fresh PID 1102768, case 2 (2048x128 FP16 k=8), two TopK calls, correct values and indices, complete reported journal with no new fault lines, completed empirical-pass result. Together with the preceding positive same-client KWin counter and journal evidence this demonstrates scoped empirical graphics and fresh compute continuity without an observed reset. Original blocked lease and consumed one-shot marker retained. No general recovery admission, no retry, no physical retirement certificate, no long-duration stability or attribution to undeployed native patches. The 0.5494 ms single timed call with zero warmups is not a performance regression comparison against the original 50-iteration benchmark. Raw workstation files have not been independently retrieved; recorded hashes are operator supplied. Schaka's benchmark control was stopped by policy; subsequent compute was possible. The final reviewed-wheel CPU build and separate qualification remain our delivery responsibility. The current one-shot is consumed; do not execute its earlier instructions again.
