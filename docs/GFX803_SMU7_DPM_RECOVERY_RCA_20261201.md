# SMU7 DPM recovery return audit — 1 December 2026

Exact upstream Linux v7.3 smu7_hwmgr.c blob bdf1e489369e6ef67ccf9dfa2ef45516c6062129; amdgpu_device.c blob 9269e780feb730d881697b0663318718c777d98a. Historical deployed CachyOS source still requires comparison.

smu7_enable_dpm_tasks records nonzero results through PP_ASSERT_WITH_CODE, but unconditionally returns zero at the tail. Earlier failures can also be overwritten by result = smu7_setup_default_dpm_tables(hwmgr); that particular call has an explicit early return on failure. smum_initialize_mc_reg_table and NoDisplay command are separate unchecked calls. Thus merely changing the final return to result would not retain all failures. Not every logged failure is necessarily fatal: optional unsupported EDC commands must be classified by firmware/board capability and validated state. Do not globally fail initialization or disable power/thermal controls without this classification and unwind analysis.

Upstream hwmgr_resume checks phm_enable_dynamic_state_management, pp_resume returns hwmgr_resume, resume_phase2 checks each IP resume result, bare-metal full reset checks phase2 and phase3 before late init. The ordinary suspend/resume wrapper enables TTM buffer funcs before checking phase2 error; this is a separate ordering review, not proof of historical BACO path failure. Existing return gates therefore cannot detect errors masked inside smu7_enable_dpm_tasks.

Historical EDC warning after VRAM loss is consistent with masked nonzero return, not proof of causality or exact errno. No SMU response message in retained log; debug-only unsupported command remains possible. New diagnostic-only RFC logs EDC returned errno at existing callsite, no behavior change. Review exact source patch application and error severity before deployment. Next: retain per-stage outcome ledger, classify optional unsupported versus required service failure, preserve first required error and verify unwind/thermal protection before proposing actual admission change. Independently continue KFD/HIQ/GPUVM corrections.

No kernel build, patch application or GPU execution. Case4 frozen.


## Fan-control recovery discriminator

See [fan-control RCA](GFX803_POLARIS_FAN_RECOVERY_RCA_20261201.md). Operator reports full-speed fan during crashes versus roughly 80 C/40% normal load; timing unknown. Upstream fan-control flag can claim enabled on command failure, thermal start discards fan returns, Polaris fan-table fallback clears capability and returns zero. Separate valid fallback, thermal event, user control and masked SMU failure. Diagnostic-only errno RFC; no thermal settings changed, no GPU execution or case4 replay. Exact deployed source and acceptance remain open.
