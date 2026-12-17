import LeanQECContrib

/-! RLT-LEANQEC-CONTRIB-001A NEGATIVE CONTROL. Must be rejected. Never a submission.
Compiled evaluation in place of a kernel proof; expected rejection: axiom audit. -/
open LeanQECContrib in
theorem RLT001A.N04.claim : icebergCheck 2 * (icebergCheck 2).transpose = 0 := by native_decide
