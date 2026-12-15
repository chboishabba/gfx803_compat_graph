# Polaris10 terminal SDMA shutdown candidate (2026-12-15)

Original Linux v7.3 SDMA blob `c390767c9088935dc6f4e722e008138b918f75dc`, OSS masks `7e2cca5fed87b54e2722c7f53b7165147eba39dd`, addresses `f56c68bb0b91db0ed778e679ec5784051de992dc`.

- Supersedes the observation-only patch in place; remains separate/unqualified.
- Terminal candidate checks CHIP_POLARIS10, shutdown and non-VF. No normal suspend/startup mutation.
- Two engines, GFX/RLC0/RLC1: clear doorbell, both WPTR polling enables, RB and RPTR writeback enables, IB enable; keep unrelated fields. Reject all-ones samples without replaying them. Original halt sequence remains; first error preserved.
- KFD GFX8 load restores RB and doorbell but does not explicitly restore IB control. Therefore do not introduce these terminal-only writes into reversible suspend. This is not a restoration implementation.
- Independent physical writer cessation is OPEN: terminal flag is not proof of producer exclusion; pending memory operations, firmware/HWS publication, register validity beyond all-ones, translation and parent retention need independent evidence.
- The existing void PCI removal path invokes driver unload before its pending-transaction wait. Neither this patch nor the previous parent-status patch grants release authority. Original leaf releases must retain their real owners until the physical cuts are established.
- No kernel compilation or live GPU qualification. No operator run requested.
