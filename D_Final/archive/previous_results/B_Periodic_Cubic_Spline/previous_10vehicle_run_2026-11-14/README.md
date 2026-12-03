# Reserved for the group's OFFICIAL reconstruction results

This directory is intentionally empty in module D's pilot.

Everything under `../prototype_only/` was produced by module D's two isolated prototype
interpolants (`D_LIN_Periodic_Linear`, `TEMP_SciPy_Periodic_Spline`) and exists only to
prove that the evaluation pipeline works end to end. `D_LIN_Periodic_Linear` in particular
is only a stand-in for member E's official periodic piecewise linear baseline and must not
be quoted as the group's baseline result.

When member B (official periodic cubic spline solver, LU-based core) and member E
(official **periodic piecewise linear baseline**) deliver, put their curves here in the
exchange format described in `../../../README.md` §"Integrating member B and E outputs".

Proposed method identifiers — `E_Periodic_Linear` still needs confirming with member E:

    B_Periodic_Cubic_Spline     (member B)
    E_Periodic_Linear           (member E; also owns computational cost + integration)

    <sample_id>__<method>__m<m>.npy        (q, 2) float64
    <sample_id>__<method>__m<m>.json       {sample_id, method, m, q, coordinate_system, status}

then run

    python experiments/run_vehicle_evaluation.py \
        --methods B_Periodic_Cubic_Spline,E_Periodic_Linear \
        --out-dir results/pilot/official --figures-dir ../figures/official
