# C owner checklist — fill in only after doing each step yourself

- [ ] Confirm all files are under `GP/C` and `GP/B_Delivery_to_D_updated/src` exists.
- [ ] Run `python3 -m unittest discover -s C/tests -v`; record Python version.
- [ ] Run `python3 C/run_all.py` on your own machine; keep the console transcript and generated CSV/figures.
- [ ] Check the independent periodic system rows and 4-node diamond hand calculation.
- [ ] Explain why `C(0)=C(1)` does not by itself prove correct C1/C2 seam continuity.
- [ ] Verify the four-order theorem assumptions and cite a real source you have read.
- [ ] Explain why the q/2q experiment estimates a **finite-grid maximum**, not the true supremum.
- [ ] Verify each conditioning bound and distinguish residual, backward error, forward error, interpolation error, and image/data error.
- [ ] Cross-review D's **final integrated** vehicle results; do not cite D's prototype-only outputs as final.
- [ ] Review/report the use of AI assistance with the full team; record your actual edits.
- [ ] Write the C contribution paragraph, report section, and presentation text using findings you personally checked.

Suggested C handoff to B / D / E:

- `C/results/analytic_convergence.csv`
- `C/results/grid_refinement.csv`
- `C/results/e0_independent_checks.csv`
- `C/results/conditioning.csv`
- `C/figures/analytic_convergence.png`
- `C/reports/run_summary.md`
- `C/docs/method_notes.md` (notes, not automatically a final polished report)
