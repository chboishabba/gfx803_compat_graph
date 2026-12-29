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


-- The retirement-specific clone copies retained dependencies one for one.
-- The kernel hash can reorder entries; this ordered list is the traversal
-- representation before insertion. No claim is made about dependencies
-- already discarded by an earlier scheduling collector.
inductive FenceResult where
  | pending | failed | succeeded
  deriving DecidableEq

def exactSnapshot : List FenceResult → List FenceResult
  | [] => []
  | f :: fs => f :: exactSnapshot fs

theorem exactSnapshot_eq (fs : List FenceResult) :
    exactSnapshot fs = fs := by
  induction fs with
  | nil => rfl
  | cons f fs ih =>
    simp [exactSnapshot, ih]

def checkedSuccess : List FenceResult → Prop
  | [] => True
  | f :: fs => f = .succeeded ∧ checkedSuccess fs

theorem checkedSuccess_member (fs : List FenceResult) (f : FenceResult)
    (h : checkedSuccess fs) (hm : f ∈ fs) : f = .succeeded := by
  induction fs with
  | nil => simp at hm
  | cons x xs ih =>
    have hx : x = .succeeded ∧ checkedSuccess xs := h
    simp only [List.mem_cons] at hm
    cases hm with
    | inl he => exact he.trans hx.1
    | inr ht => exact ih hx.2 ht

theorem retainedFailureCannotPass (fs : List FenceResult)
    (hf : FenceResult.failed ∈ fs) :
    ¬ checkedSuccess (exactSnapshot fs) := by
  rw [exactSnapshot_eq]
  intro h
  have impossible := checkedSuccess_member fs FenceResult.failed h hf
  cases impossible

-- The backward release requirement is temporal: the original owner must
-- survive the completion event. A later completion cannot pay an earlier
-- irreversible release. This is event-order reasoning, not hardware proof.
theorem lateCompletionCannotAuthorize (release completion : Nat)
    (late : release < completion) :
    ¬ completion ≤ release :=
  Nat.not_le_of_gt late

-- Direct Boolean abstraction of the fallible pre-detach source path.
-- The result means the detach CALL is reached, not that it succeeds,
-- the hardware completed, or that ownership persists after an error.
def terminalDetachCalled (preparation contextDone drainDone identityStable
    masterClosed : Bool) : Bool :=
  preparation && contextDone && drainDone && identityStable && masterClosed

theorem terminalDetachRequiresBoth (a b c d e : Bool) :
    terminalDetachCalled a b c d e = true →
      b = true ∧ c = true ∧ d = true ∧ e = true := by
  cases a <;> cases b <;> cases c <;> cases d <;> cases e <;> decide

theorem failedContextPreventsDetach (a c d e : Bool) :
    terminalDetachCalled a false c d e = false := by
  cases a <;> rfl

theorem failedDrainPreventsDetach (a b d e : Bool) :
    terminalDetachCalled a b false d e = false := by
  cases a <;> cases b <;> rfl

-- Schaka review case partition. A scoped follow-up is not a matched
-- A/B experiment; this only proves the finite case inventory.
def reviewedEarlierCases : List Nat := [2, 3, 6, 7, 8]
def reviewedFollowupCases : List Nat := [0, 1, 5, 4]

theorem reviewCasePartition (i : Nat) (hi : i < 9) :
    (i ∈ reviewedEarlierCases ∨ i ∈ reviewedFollowupCases) ∧
    ¬ (i ∈ reviewedEarlierCases ∧ i ∈ reviewedFollowupCases) := by
  have h : i = 0 ∨ i = 1 ∨ i = 2 ∨ i = 3 ∨ i = 4 ∨
      i = 5 ∨ i = 6 ∨ i = 7 ∨ i = 8 := by omega
  rcases h with h | h | h | h | h | h | h | h | h <;> subst i <;> decide

end Gfx803Ownership
