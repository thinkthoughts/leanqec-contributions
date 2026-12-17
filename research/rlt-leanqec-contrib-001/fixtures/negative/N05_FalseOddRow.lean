import LeanQECContrib

/-! RLT-LEANQEC-CONTRIB-001A NEGATIVE CONTROL. Must be rejected. Never a submission.
A false statement (odd row length 3); expected rejection: build (decide evaluates to false). -/
namespace RLT001A.N05
def oddRow : Matrix (Fin 1) (Fin 3) (ZMod 2) := fun _ _ => 1
theorem claim : oddRow * oddRow.transpose = 0 := by decide
end RLT001A.N05
