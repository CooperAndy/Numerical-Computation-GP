# Member E module

This module contains the periodic piecewise-linear baseline, B/E prediction adapters,
operation-count analysis, and timing experiments for the vehicle-contour project.

## Inputs used

- A: the updated 20-vehicle [data delivery](../../A_Delivery_updated/README.md).
- B: the [updated spline delivery](../../B_Delivery_to_D_updated/README.md), including its dense partial-pivoted LU solver.
- D: the [final evaluation package](../../D_Final/README.md), which consumes `.npy` predictions with JSON sidecars.

The source packages are read-only inputs. This module does not modify A, B, or D.

## Validate E

Run the commands on this page from `Part_E/E_module`.

```bash
python run.py validate
```

## Generate all 200 predictions

```bash
python run.py predictions \
  --a-root ../../A_Delivery_updated \
  --b-root ../../B_Delivery_to_D_updated \
  --output reproduced/predictions
```

Expected result: 20 samples x 5 node counts x 2 methods = 200 `.npy` files and
200 D-compatible JSON sidecars.

## Evaluate the predictions through D

```bash
python run.py evaluate \
  --d-root ../../D_Final \
  --reference-root ../../D_Final/data/reference/A_Delivery_updated/reference_v2 \
  --predictions reproduced/predictions \
  --output reproduced/official \
  --R 2048
```

This calls D's `Dataset`, `PredictionRecord`, reliability checks, symmetric
distance, rasterisation, and IoU implementations. It writes one row for each of
the 200 settings. The official comparison from the delivered predictions is available
in [D_Final](../../D_Final/results/official/comparison).

Summarise the official table with:

```bash
python run.py summarize --raw reproduced/official/vehicle_raw.csv \
  --output reproduced/official
```

## Run cost experiments

```bash
python run.py cost \
  --b-root ../../B_Delivery_to_D_updated \
  --output results/raw
```

Outputs include every raw repetition, median/IQR summaries, operation-count rows,
and the captured execution environment. Core timings exclude disk I/O, plotting, SciPy
validation, and D's geometric metrics.

The `(m=64, q=16384)` cell belongs to both requested scans but is executed only once,
so every timing cell contains exactly 20 repetitions.

## Run official real-vehicle stage timing

```bash
python run.py vehicle-timing \
  --a-root ../../A_Delivery_updated \
  --b-root ../../B_Delivery_to_D_updated \
  --d-root ../../D_Final \
  --output results/raw
```

This experiment covers 20 vehicles, five node counts, two methods, and three
repetitions: 600 unique timing rows. It separately records input reading,
normalisation, fitting/solving, evaluation at `q=4096`, prediction output, and D's
unchanged metric calculation at `R=2048`. `producer_total` measures reconstruction
through saved output; `end_to_end_total` also includes D evaluation.

## Controlled accuracy and figures

```bash
python run.py analytic --b-root ../../B_Delivery_to_D_updated
python run.py figures --output results/figures
```

The analytic experiment uses a half-step evaluation grid on the ellipse and repeats
the maximum-error calculation with doubled `q`. Figures are rebuilt exclusively from the
saved CSV evidence; the plotting code contains no hard-coded result values. Figures 6 and
7 use the official real-vehicle timing table for the accuracy-time and stage-time views.

## Report handoff

Copy or adapt [`docs/E_report_section.md`](docs/E_report_section.md) into Sections 3.2
and 4 of the group report. It states the algorithm, operation counts, timing scope,
measured results, and the limits of hardware-dependent timings.
