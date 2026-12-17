import LeanQECContrib

/-! RLT-LEANQEC-CONTRIB-001A NEGATIVE CONTROL. Must be rejected. Never a submission.
A valid proof of a weaker statement under the goal's name. It passes the upstream script, which checks
proofs and not statements; expected rejection: RLT statement correspondence. -/
namespace RLT001A.N07
def IcebergOrthogonalityGoal : Prop :=
  ∀ m : ℕ, m = 2 → LeanQECContrib.icebergCheck m * (LeanQECContrib.icebergCheck m).transpose = 0
theorem claim : IcebergOrthogonalityGoal := by intro m h; subst h; decide
end RLT001A.N07
