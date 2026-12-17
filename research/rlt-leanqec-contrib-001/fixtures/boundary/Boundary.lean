import LeanQECContrib

/-! RLT-LEANQEC-CONTRIB-001A boundary controls, all kernel-checked. Each settles whether an altered
statement is false, or is merely outside the domain of the starter goal. No starter goal is proved. -/

namespace RLT001A.Boundary

open LeanQECContrib

/-- An all-ones row of odd length 3, outside the starter definition `icebergCheck`. -/
def oddRow : Matrix (Fin 1) (Fin 3) (ZMod 2) := fun _ _ => 1

/-- FALSE when altered: an all-ones row of odd length 3 is not self-orthogonal over `ZMod 2`. -/
theorem odd_row_not_orthogonal : oddRow * oddRow.transpose ≠ 0 := by decide

/-- OUTSIDE THE DOMAIN, still true: length `2 * 1` is excluded by `2 ≤ m`, yet the equation holds. -/
theorem iceberg_m1_holds : icebergCheck 1 * (icebergCheck 1).transpose = 0 := by decide

/-- FALSE when altered: `ClosedWalkVertexParityGoal` without the hypothesis `f i ≠ f (i + 1)`.
Counterexample: the constant walk of length 1, with exactly one step at its vertex. -/
theorem closedWalk_needs_moving_steps :
    ¬ ∀ (V : Type) [DecidableEq V] (r : ℕ) [NeZero r] (f : Fin r → V) (w : V),
      Even (Finset.univ.filter (fun i : Fin r => f i = w ∨ f (i + 1) = w)).card := by
  intro h
  have h1 := h Unit 1 (fun _ => ()) ()
  revert h1
  decide

/-- OUTSIDE THE DOMAIN: at `r = 1` the step hypothesis is unsatisfiable, so the goal is vacuous there. -/
theorem closedWalk_r1_vacuous (V : Type) (f : Fin 1 → V) : ¬ ∀ i, f i ≠ f (i + 1) := by
  intro h
  exact h 0 (congrArg f (Subsingleton.elim _ _))

/-- READING OF THE GOAL: it counts steps, not distinct edges. The walk `0, 1, 0` satisfies the
hypothesis and has 2 steps at vertex 0, but they run along 1 undirected edge. -/
theorem closedWalk_counts_steps_not_edges :
    (∀ i : Fin 2, (id i : Fin 2) ≠ id (i + 1)) ∧
    (Finset.univ.filter (fun i : Fin 2 => i = 0 ∨ i + 1 = 0)).card = 2 ∧
    ((Finset.univ.image (fun i : Fin 2 => s(i, i + 1))).filter (fun e => (0 : Fin 2) ∈ e)).card = 1 := by
  decide

/-- FALSE when altered: `ConnectedEdgeParityGoal` without connectedness. -/
theorem edgeParity_needs_connected :
    ¬ ∀ (V : Type) (G : SimpleGraph V) (x : V → ZMod 2),
      (∀ u v, G.Adj u v → x u + x v = 0) → ∀ u v, x u = x v := by
  intro h
  have h1 := h Bool ⊥ (fun b => if b then 1 else 0) (fun _ _ hadj => hadj.elim) true false
  revert h1
  decide

end RLT001A.Boundary

#print axioms RLT001A.Boundary.odd_row_not_orthogonal
#print axioms RLT001A.Boundary.iceberg_m1_holds
#print axioms RLT001A.Boundary.closedWalk_needs_moving_steps
#print axioms RLT001A.Boundary.closedWalk_r1_vacuous
#print axioms RLT001A.Boundary.closedWalk_counts_steps_not_edges
#print axioms RLT001A.Boundary.edgeParity_needs_connected
