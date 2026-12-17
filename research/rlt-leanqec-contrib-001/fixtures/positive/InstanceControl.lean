import LeanQECContrib

/-! RLT-LEANQEC-CONTRIB-001A positive control: closed instances of starter definitions.
These exercise the acceptance pipeline. They are finite instances and prove no starter goal. -/

namespace RLT001A.Instance

open LeanQECContrib

/-- The Iceberg orthogonality equation at the single block length `2 * 2 = 4`. -/
def IcebergM2 : Prop := icebergCheck 2 * (icebergCheck 2).transpose = 0

theorem icebergM2 : IcebergM2 := by unfold IcebergM2; decide

/-- The closed-walk count at one triangle and one vertex. -/
def TriangleParity : Prop :=
  Even (Finset.univ.filter (fun i : Fin 3 => i = 0 ∨ i + 1 = 0)).card

theorem triangleParity : TriangleParity := by unfold TriangleParity; decide

end RLT001A.Instance

#print axioms RLT001A.Instance.icebergM2
#print axioms RLT001A.Instance.triangleParity
