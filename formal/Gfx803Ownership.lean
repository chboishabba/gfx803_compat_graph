import Lean

namespace Gfx803Ownership

-- Event positions in a single interleaving. The intervals are half-open.
structure Interval where
  start : Nat
  stop : Nat
  ordered : start < stop

def Disjoint (a b : Interval) : Prop :=
  a.stop ≤ b.start ∨ b.stop ≤ a.start

structure Export where
  lock : Interval
  lookup : Nat
  commit : Nat
  lookupInside : lock.start ≤ lookup ∧ lookup < lock.stop
  lookupBeforeCommit : lookup < commit

structure Release where
  lock : Interval
  retire : Nat
  retireInside : lock.start ≤ retire ∧ retire < lock.stop

-- The original fmm.c unlocks before its ioctl. A release can occur in the gap.
def oldExport : Export := ⟨⟨0, 2, by decide⟩, 1, 5, by decide, by decide⟩
def oldRelease : Release := ⟨⟨3, 6, by decide⟩, 4, by decide⟩

theorem originalStaleSchedule :
    Disjoint oldExport.lock oldRelease.lock ∧
    oldExport.lookup < oldRelease.retire ∧
    oldRelease.retire < oldExport.commit := by
  unfold Disjoint
  decide

-- For any interleaving of the same aperture mutex, an export that looked
-- up a live handle and commits under the lock precedes its retirement.
-- This proves the local ordering invariant, not context or kernel lifetime.
theorem correctedExportPrecedesRetirement (e : Export) (r : Release)
    (mutex : Disjoint e.lock r.lock)
    (commitInside : e.commit < e.lock.stop)
    (liveAtLookup : e.lookup < r.retire) : e.commit < r.retire := by
  unfold Disjoint at mutex
  cases mutex with
  | inl before =>
    exact Nat.lt_of_lt_of_le commitInside (Nat.le_trans before r.retireInside.1)
  | inr after =>
    have reversed : r.retire < e.lookup :=
      Nat.lt_of_lt_of_le r.retireInside.2 (Nat.le_trans after e.lookupInside.1)
    exact False.elim (Nat.lt_irrefl e.lookup (Nat.lt_trans liveAtLookup reversed))

-- At a mandatory callback deadline with a still-live secondary accessor
-- and no other supported cessation producer, distinguish the three legal
-- dispositions under consideration. The hardware premise is not inferred.
inductive Disposition where
  | success | failure | wait
  deriving DecidableEq

def safeAtStall : Disposition → Bool
  | .success => false
  | _ => true

def bounded : Disposition → Bool
  | .wait => false
  | _ => true

def mandatoryLegal : Disposition → Bool
  | .failure => false
  | _ => true

theorem stalledMandatoryNoDisposition (d : Disposition) :
    (safeAtStall d && bounded d && mandatoryLegal d) = false := by
  cases d <;> rfl

end Gfx803Ownership
