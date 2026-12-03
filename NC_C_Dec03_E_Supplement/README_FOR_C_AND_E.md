# Today's C → E handoff: action list (3 December 2026)

These are **report/cross-review supplements** to the existing, already-running `GP/C` code. Do not replace C's actual experimental source or result folders with this archive.

## C owner: finish before sending

1. Copy `C_Error_Analysis_Report_DRAFT.md` and `C_D_Cross_Review.md` to `GP/C/docs/` after reading them. Confirm every quantitative claim against C results and D_Final official CSVs.
2. Check the cited periodic spline approximation theorem's **scope and conditions** using an actually accessed theorem source; R1 is a relevant scholarly reference, but only the metadata/abstract was available at drafting. Keep the O(h^4) rate as a qualitative conditional expectation unless you have verified the theorem from a full source. Never invent the constant.
3. Open C's `figures/analytic_convergence.png`; verify plot labels and match its numbers to `results/analytic_convergence.csv`. Confirm D comparison table numbers and counts.
4. Ask D to clarify whether `reports/tracing_artefacts.md` is historical (50 checked and no intersections) since the official flag CSV includes two self-intersections.
5. Run `python -m unittest discover -s C/tests -v` and `python C/run_all.py` once in the final team folder if the B core changed. Save results, run summary, and environment hashes. If B core did not change, a successful existing run can be preserved, but a clean final smoke test is useful.
6. Write your authentic contributions in 2–3 sentences: independent E0 validation, E1 analytic ellipse experiment, conditioning/error interpretation, D cross-review, and report editing. Coordinate full-team AI Use Declaration.
7. Give E your final `GP/C` code/results/figures plus this report draft and the cross-review note. Tell E which parts are final and which references still require verification.

## E editor: where it fits

- Insert sections 1–3 of the report into **Error Analysis / Numerical Reliability**, compress to the available page budget.
- Section 4 bridges D's **Real-vehicle Results**, do not duplicate all of D's methods/tables if D has already written them.
- Include `C/figures/analytic_convergence.png` (one main convergence chart). If space permits, one shared D comparison plot and the geometry failure example are more informative than multiple redundant tables.
- Preserve output file paths in captions or in a short reproducibility appendix/README, and describe the five B warnings accurately.
- Include the group's approved bibliography and truthful AI-use declaration.

**Important:** The report text is an editable draft, not evidence of personally completed peer review or personally consulted references. C's author must sign off the final claims.
