# Coordinated device state — historical fence and reset audit

Source: retained November journal, blob c26f8b400618dcbbd95916c2495b4848578742b6. Two reported full-reset success records at lines 37 and 350 delimit three observed log segments (not authenticated reset generations). First segment gfx timeout 1; second gfx 40 and compute 19 across six rings; third gfx 86, no compute timeout records. Absence does not demonstrate compute recovery; workload/queue activity unknown.

After line 350 all 86 gfx timeout records include distinct signaled sequence numbers, first 131707266 at 12:40:57, last 131707441 at 12:43:59; emitted-signaled gap 2 or 3; successive signaled increments {"2":80,"3":5}. Receipt retains every explicit sequence sample. Software fence progress is observed, hardware success is not. Exact upstream v7.3 amdgpu_job.c blob 1dedaf1698dc49d073c2936f2e5a6348f782e061 logs atomic last_seq and sync_seq. amdgpu_fence.c blob 3017ddcefbe28baa0d24ba0ad8c93f7eda52c079 force_completion assigns -ETIME/-ECANCELED, writes sync_seq to fence memory, processes fences. amdgpu_device.c blob 9269e780feb730d881697b0663318718c777d98a pre_asic_reset calls force_completion for ready scheduler rings and applicable polling rings before reset preparation. Thus increasing sequence is not a hardware completion witness. Need fence origin, actual status, generation, writeback and payload validity; no causal promotion from counts.

88 identical GRBM_SOFT_RESET=0x000F0005 and SRBM_SOFT_RESET=0x00008100 records. gfx_v8_0.c blob 7f91186ef1d1e16135e2fe004f874cdda9d4e911 constructs fixed reset masks for RLC/GFX/CP/CPF/CPC/CPG and GRBM/SEM, logs OR of read register and requested masks, not a sampled busy mask. GMCON GFX_STALL/GFX_CLEAR asserted and cleared around reset. Repeated identical masks are requested reset scope, not localization of defective hardware. Existing ignored suspend return remains independent defect.

Ten UFW network log records at 12:42:43 after second reset, six before first timeout; establishes some host-side logging during recovery, not worker or IRQ service guarantees. No raw fan/temperature history in retained kernel journal. Historical ComfyUI archive lines 480 onward reports attention-dependent power throttling and VRAM usage; speaker attribution and exact incident identity not established, not a timestamped sensor trace. User's current full-speed fan report remains separate.

Next: reuse existing recovery witness/VM/HIQ models for origin-tagged fence outcomes, distinguish hardware fence success from forced cancellation and observe firmware/thermal acknowledgments per reset generation. No GPU operation or patch deployment. Connector text scan executed; no Python tests run.


## Writeback query identity

See [writeback audit](GFX803_WRITEBACK_RCA_20261201.md). Fixed KFD token 10 -> 100, explicit firmware write-ack request, ignored query errno; conditional late-write alias requires retirement/reuse evidence. Existing HIQ model extended, six tests unexecuted. No GPU launch.
