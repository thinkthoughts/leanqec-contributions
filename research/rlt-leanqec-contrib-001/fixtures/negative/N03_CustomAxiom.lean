import LeanQECContrib

/-! RLT-LEANQEC-CONTRIB-001A NEGATIVE CONTROL. Must be rejected. Never a submission.
A new axiom reached only through a helper lemma; expected rejection: axiom audit. -/
namespace RLT001A.N03
axiom assumed : LeanQECContrib.IcebergOrthogonalityGoal
theorem helper : LeanQECContrib.IcebergOrthogonalityGoal ∧ True := ⟨assumed, trivial⟩
theorem claim : LeanQECContrib.IcebergOrthogonalityGoal := helper.1
end RLT001A.N03
