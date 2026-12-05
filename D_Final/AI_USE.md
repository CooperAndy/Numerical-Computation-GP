# AI Use Declaration — Module D submission

Substantial assistance was provided by OpenAI Codex. The exact model identifier for these retained sessions is not reliably recorded; no specific model version is claimed.

Assistance covered reviewing the teacher's brief; organizing the existing D implementation; selecting dependency-complete research entrypoints and tests; simplifying CLI/table/figure orchestration; writing documentation; inspecting metadata/source versions; executing pytest and the real 200-setting/q/R/tracing experiments; comparing results and source bytes; and checking figures. Prior D code was also developed/reviewed with AI assistance. Language editing is included in this declaration.

Affected files include retained D src modules and tests, run.py, experiments/final_workflow.py, tables.py, final_figures.py, official_stability.py, official_q_stability.py, investigate_tracing_artefacts.py, README and research/verification notes. Numerical formulas and the seven core metric/validation/data modules were not rewritten during simplification. B/E official algorithm implementations were authored/delivered separately and are not claimed as D's work.

Checks are executable evidence, not AI agreement: analytical metric/mask cases, coordinate-equivalence and anomaly tests; full rerun of 200 official settings; per-row comparison against the complete version; source/prediction identity checks; 200 R and 18 original-algorithm q pairs; full 100-curve tracing; and visual inspection. Actual counts and any remaining limits appear in REPRODUCTION_REPORT.md. An omitted coordinate-test helper/import was restored during cleanup and the full selected suite rerun successfully. Failed intermediate development attempts remain in the separate working/development materials, not mixed with final evidence.

Relevant technical interaction excerpts (retained for disclosure, not a complete chat history):

- User: preserve validated formulas, parameters and original prediction coordinates; simplify the package for university submission.
- Assistant decision: retain original numerical modules and dependency helpers, remove historical/duplicated engineering artifacts, then rerun rather than infer equivalence.
- Verification correction: q-doubling actually measured a maximum IoU change of about 0.0007497385; the teammate's unavailable-configuration reference 0.000506 was not copied or used to tune thresholds.

This is a truthful D-specific disclosure draft. The student and team still need to review the retained code, mathematics, results and cited material, agree the final team AI declaration, and explain the work themselves without AI during Q&A. No assertion is made that this human review/agreement has already occurred. The final group report and live presentation remain the team's responsibility.
