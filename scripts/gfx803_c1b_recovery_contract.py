#!/usr/bin/env python3
"""CPU-only C1b recovery contract for GFX8 KFD post-reset failure handling.

This models the required fail-closed state transition. It does not patch or
load a kernel module and performs no HIP, KFD, reset, or GPU operation.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass, field
import json
from pathlib import Path


@dataclass
class RecoveryModel:
    """Minimal state machine for the C1b post-reset contract."""

    phase: str = "idle"
    kfd_locked: bool = False
    queue_manager_started: bool = False
    schedulers_open: bool = False
    admission: str = "closed"
    recovery_errno: int | None = None
    events: list[str] = field(default_factory=list)

    def begin_reset(self) -> None:
        if self.phase not in ("idle", "quarantined"):
            raise RuntimeError("reset already active or recovery completed")
        self.phase = "resetting"
        self.kfd_locked = True
        self.queue_manager_started = False
        self.schedulers_open = False
        self.admission = "closed"
        self.recovery_errno = None
        self.events.append("reset-begun")

    def post_reset(self, kfd_resume_rc: int, *, cleanup_rc: int = 0) -> None:
        """Apply the C1b result and make scheduler admission explicit.

        A nonzero KFD resume or cleanup result always quarantines the device.
        The failure path releases the modelled lock and clears partial queue
        manager state before returning. Scheduler admission is never reopened
        on failure.
        """
        if self.phase != "resetting":
            raise RuntimeError("post_reset requires an active reset")
        if kfd_resume_rc != 0:
            self.recovery_errno = kfd_resume_rc
            self.queue_manager_started = False
            self.schedulers_open = False
            self.admission = "quarantined"
            self.phase = "quarantined"
            self.kfd_locked = False
            self.events.append(f"kfd-resume-failed:{kfd_resume_rc}")
            self.events.append("queue-manager-cleaned")
            self.events.append("reset-lock-released")
            self.events.append("scheduler-admission-denied")
            return
        if cleanup_rc != 0:
            self.recovery_errno = cleanup_rc
            self.queue_manager_started = False
            self.schedulers_open = False
            self.admission = "quarantined"
            self.phase = "quarantined"
            self.kfd_locked = False
            self.events.append(f"post-reset-cleanup-failed:{cleanup_rc}")
            self.events.append("queue-manager-cleaned")
            self.events.append("reset-lock-released")
            self.events.append("scheduler-admission-denied")
            return
        self.queue_manager_started = True
        self.kfd_locked = False
        self.recovery_errno = None
        self.admission = "qualified"
        self.phase = "recovered"
        self.events.append("kfd-resume-succeeded")
        self.events.append("queue-manager-ready")
        self.events.append("reset-lock-released")
        self.events.append("scheduler-admission-open")

    def scheduler_admission_allowed(self) -> bool:
        return (
            self.phase == "recovered"
            and self.admission == "qualified"
            and self.queue_manager_started
            and not self.kfd_locked
            and self.schedulers_open
        )

    def qualify_schedulers(self) -> None:
        if self.phase != "recovered" or self.admission != "qualified":
            raise RuntimeError("cannot open schedulers before qualified recovery")
        self.schedulers_open = True
        self.events.append("schedulers-qualified")

    def receipt(self) -> dict:
        return {
            "schema": 1,
            "mode": "cpu-only-c1b-recovery-contract",
            "gpu_executed": False,
            "phase": self.phase,
            "kfd_locked": self.kfd_locked,
            "queue_manager_started": self.queue_manager_started,
            "schedulers_open": self.schedulers_open,
            "admission": self.admission,
            "recovery_errno": self.recovery_errno,
            "scheduler_admission_allowed": self.scheduler_admission_allowed(),
            "events": list(self.events),
            "claim_boundary": [
                "This contract models failure propagation and admission state.",
                "It does not prove deployed kernel source or module identity.",
                "It does not prove hardware recovery or prevent the initial ring fault.",
            ],
        }


def run(kfd_resume_rc: int, cleanup_rc: int = 0) -> dict:
    model = RecoveryModel()
    model.begin_reset()
    model.post_reset(kfd_resume_rc, cleanup_rc=cleanup_rc)
    if kfd_resume_rc == 0 and cleanup_rc == 0:
        model.qualify_schedulers()
    return model.receipt()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kfd-resume-rc", type=int, required=True)
    parser.add_argument("--cleanup-rc", type=int, default=0)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.out is not None and args.out.exists():
        parser.error("refuse to overwrite existing receipt")
    result = run(args.kfd_resume_rc, args.cleanup_rc)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        tmp = args.out.with_suffix(args.out.suffix + ".partial")
        tmp.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
        tmp.replace(args.out)
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
