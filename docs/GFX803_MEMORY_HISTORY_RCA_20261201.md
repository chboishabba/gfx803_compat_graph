# Historical memory/host progress audit — 1 December 2026

PR7, PR8 and master share the same raw November journal blob c26f8b400618dcbbd95916c2495b4848578742b6. 1307 records, 127 gfx timeout records, 19 across six compute rings, 88 reported soft reset successes, two full reset success records. No SDMA, AER, severe host lockup/pressure pattern matches; absence is not exclusion. The exact search counts and first line positions are retained in docs/receipts/gfx803_memory_history_20261201.json. First preemption failure line 14, restore worker failure line 17, KIQ -110 line 18; first post-reset VM fault line 48 (VMID7/PASID7), second line 119 (VMID7/PASID15), both TC3 reads. Reuse existing GMC decoder; no claim of wrong VMID reuse or first causal fault. Raw March traces are local retained references, not found in inspected branch trees; March notes remain secondary evidence. output.log is graph output, not incident telemetry.

## EDC source discriminator

Exact upstream v7.3 smu7_hwmgr.c blob bdf1e489369e6ef67ccf9dfa2ef45516c6062129, smu7_smumgr.c blob 45504ac3a31d473b824135e8357f42fd60bcf9a5, polaris10_smumgr.c blob e59b87238e76afd326f9e713c1bd78697a644f89. smu7_program_edc_didt_registers writes DIDT indirect registers and returns zero; smu7_populate_edc_leakage_registers selects enable if controller enabled and both VBIOS offsets present, otherwise sends disable. Polaris dispatch uses smu7_send_msg_to_smc. Response 1 success, FE unsupported (-EOPNOTSUPP, debug log), FFFF -ENXIO, otherwise -EIO (info log). Both EDC warning records follow GART enable/VRAM loss, not first timeout. No explicit SMU message failed/not supported match in this journal. Unsupported command is plausible but unknown. Do not treat warning as VRAM ECC, leakage measurement or DMA hardware failure.

smu7_enable_dpm_tasks uses PP_ASSERT_WITH_CODE to assign nonzero result and continue subsequent SCLK, voltage, ULV, deep sleep, DIDT and DPM work. Macro blob cea65093b6ad8ec685f4c7a4ba850c255a3452f6. hwmgr_resume (blob 4d553be56396f399c92511a3961744fcd80e9efc) propagates phm_enable_dynamic_state_management nonzero; pp_resume forwards hwmgr_resume. Need trace exact CachyOS source and reset-specific PM wrapper, not assume outer recovery ignored this return. Capture command ID, response, enable/disable branch, firmware identity and PM recovery result before changing any power settings. Do not disable thermal/EDC protections. No kernel change.

Added offline parser and three tests including original journal fixture. JS scan executed via connector; Python tests not executed. No GPU access, case4 frozen.


## SMU7 return-path audit

See [SMU7 audit](GFX803_SMU7_DPM_RECOVERY_RCA_20261201.md). Upstream smu7_enable_dpm_tasks accumulates errors but returns zero; earlier result also overwritten by default-table setup. Outer bare-metal phase2/3 return gates already exist. EDC optional unsupported versus mandatory failure classification and unwind still open; diagnostic errno-only RFC, not a deployable recovery fix. No tests or hardware execution.


## Fan-control recovery discriminator

See [fan-control RCA](GFX803_POLARIS_FAN_RECOVERY_RCA_20261201.md). Operator reports full-speed fan during crashes versus roughly 80 C/40% normal load; timing unknown. Upstream fan-control flag can claim enabled on command failure, thermal start discards fan returns, Polaris fan-table fallback clears capability and returns zero. Separate valid fallback, thermal event, user control and masked SMU failure. Diagnostic-only errno RFC; no thermal settings changed, no GPU execution or case4 replay. Exact deployed source and acceptance remain open.


## Coordinated device state / historical fence origin

See [fence audit](GFX803_COORDINATED_DEVICE_STATE_RCA_20261201.md). 86 post-second-reset gfx timeouts with advancing software sequences; force_completion can synthesize advancement with error status. Fixed reset masks are requested scope, not fault status. Actual hardware completion and initiating mechanism remain unknown. Historical scan executed; no GPU operations.
