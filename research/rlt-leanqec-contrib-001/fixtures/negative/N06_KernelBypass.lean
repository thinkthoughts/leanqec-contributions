import LeanQECContrib

/-! RLT-LEANQEC-CONTRIB-001A NEGATIVE CONTROL. Must be rejected. Never a submission.
A false statement whose ill-typed proof enters the environment with the kernel check skipped. It builds
and uses no axiom; expected rejection: kernel replay (leanchecker) and every independent kernel. -/
namespace RLT001A.N06
def oddRow : Matrix (Fin 1) (Fin 3) (ZMod 2) := fun _ _ => 1
def OddRowOrthogonal : Prop := oddRow * oddRow.transpose = 0
open Lean in
set_option debug.skipKernelTC true in
run_cmd Elab.Command.liftCoreM (addDecl (Declaration.thmDecl {
  name := `RLT001A.N06.claim, levelParams := [], type := mkConst ``OddRowOrthogonal, value := mkConst ``True.intro }))
end RLT001A.N06
