# Member E module

This module contains the periodic piecewise-linear baseline, B/E prediction adapters,
operation-count analysis, and timing experiments for the vehicle-contour project.

## Inputs used

- A: the updated 20-vehicle `reference_v2` delivery.
- B: the self-implemented dense partial-pivoted LU and periodic cubic spline.
- D: the documented `.npy` plus `.json` prediction interface.

The source packages are read-only inputs. This module does not modify A, B, or D.

## Validate E

```bash
python run.py validate
```

## Generate all 200 predictions

```bash
python run.py predictions \
  --a-root /path/to/A_Delivery_updated \
  --b-root /path/to/B_Delivery_to_D \
  --output results/predictions
```

Expected result: 20 samples x 5 node counts x 2 methods = 200 `.npy` files and
200 D-compatible JSON sidecars.

## Evaluate the predictions through D

```bash
python run.py evaluate \
  --d-root /path/to/D_module \
  --reference-root /path/to/A_Delivery_updated/reference_v2 \
  --predictions results/predictions \
  --output results/official \
  --R 2048
```

This calls D's `Dataset`, `PredictionRecord`, reliability checks, symmetric
distance, rasterisation, and IoU implementations. It writes one inspectable row for each
of the 200 settings.

Summarise the official table with:

```bash
python run.py summarize --raw results/official/vehicle_raw.csv \
  --output results/official
```

## Run cost experiments

```bash
python run.py cost \
  --b-root /path/to/B_Delivery_to_D \
  --output results/raw
```

Outputs include every raw repetition, median/IQR summaries, operation-count rows,
and the captured execution environment. Core timings exclude disk I/O, plotting, SciPy
validation, and D's geometric metrics.

## Controlled accuracy and figures

```bash
python run.py analytic --b-root /path/to/B_Delivery_to_D
python run.py figures --output results/figures
```

The analytic experiment uses a half-step evaluation grid on the ellipse and repeats
the maximum-error calculation with doubled `q`. Figures are rebuilt exclusively from the
saved CSV evidence; the plotting code contains no hard-coded result values.
