# Vehicle Contour Reconstruction Using Periodic Cubic Splines

*Numerical Accuracy, Computational Cost and Reliability Analysis*

**Numerical Computation (1001) — Group Project 2026**

Beijing Normal–Hong Kong Baptist University (BNBU)

---

## Project Overview

This project investigates the reconstruction of two-dimensional vehicle contours from discrete boundary samples using periodic cubic spline interpolation. Periodic piecewise-linear interpolation serves as a baseline for evaluating reconstruction accuracy and computational cost.

The study combines mathematical analysis, numerical algorithm implementation, controlled experiments on analytic curves, and evaluation on real vehicle contours.

## Numerical Methods

- Closed-contour extraction and equal-arclength sampling
- Periodic cubic spline interpolation
- Gaussian elimination with partial pivoting and PA = LU factorization
- Periodic piecewise-linear interpolation
- Numerical convergence and condition number analysis
- Operation counting and computational complexity analysis

The periodic cubic spline and linear-system solver are implemented directly. Library-based solutions are used for independent numerical verification.

## Project Workflow

| Module | Responsibility |
|---|---|
| A | Dataset preparation, contour extraction and sampling |
| B | Periodic cubic spline implementation and numerical core validation |
| C | Error theory, analytic convergence experiments, independent validation and conditioning analysis |
| D | Real-vehicle evaluation, geometric metrics and numerical reliability |
| E | Periodic linear baseline, computational cost analysis and method comparison |

## Experimental Design

The real-vehicle evaluation consists of:

- **20** vehicle contours
- **5** sampling densities: m = 16, 32, 64, 128, 256
- **2** reconstruction methods
- **200** method–vehicle–density settings
- **4,096** reconstructed points per predicted contour

Evaluation includes symmetric contour distance, Intersection over Union (IoU), numerical residuals, backward errors, periodic continuity and computational cost.

Controlled analytic experiments complement the real-vehicle evaluation by examining convergence behaviour and numerical reliability against known reference curves.

## Repository Structure

| Directory | Description |
|---|---|
| `A_Delivery_updated/` | Vehicle dataset, reference contours, sampling and data provenance |
| `B_Delivery_to_D_updated/` | Periodic cubic spline solver, validation and reconstructed contours |
| `C/` | Independent validation, convergence experiments and error analysis |
| `D_Final/` | Final real-vehicle evaluation, reliability analysis and comparison figures |
| `Part_E/E_module/` | Linear interpolation baseline and computational cost experiments |
| `NC_C_Dec03_E_Supplement/` | Error analysis report drafts and cross-module review documentation |

## Setup

Use Python 3.11.

```bash
git -c core.autocrlf=false clone https://github.com/CooperAndy/Numerical-Computation-GP.git
cd Numerical-Computation-GP
python -m venv .venv
```

Activate the environment:

```powershell
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
```

```bash
# macOS / Linux
source .venv/bin/activate
```

Install the shared dependencies for the commands below:

```bash
python -m pip install -r D_Final/requirements.txt
```

## Run the Modules

Start each block from the repository root with the virtual environment activated. Data and saved predictions are already included.

### A: Data preparation and sampling

```bash
python A_Delivery_updated/qa_validate.py
```

Checks the 20 images, masks, contours, transforms and sampling nodes. Data source and preparation details: [A README](A_Delivery_updated/README.md).

### B: Spline reconstruction and core validation

```bash
cd B_Delivery_to_D_updated
python -m tests.verify_b_core
python -m experiments.reconstruct_for_d --a-delivery ../A_Delivery_updated --output reproduced
cd ..
```

Writes regenerated curves and validation records to `B_Delivery_to_D_updated/reproduced/`. Details: [B README](B_Delivery_to_D_updated/README.md).

### C: Analytic convergence and conditioning

```bash
python -m unittest discover -s C/tests -v
python C/run_all.py
```

Writes tables, figures and the run summary to `C/results/`, `C/figures/` and `C/reports/`. Details: [C README](C/README.md).

### D: Vehicle evaluation and reliability

```bash
cd D_Final
python -m pytest
python run.py
cd ..
```

Evaluates the included predictions for 20 vehicles, five knot counts and two methods (200 settings), then regenerates statistics, geometry diagnostics and figures.

Outputs are saved in `D_Final/results/`, `D_Final/reports/` and `D_Final/figures/`. For optional q/R stability reruns, see the [evaluation instructions](D_Final/README.md#stability-experiments).

### E: Linear baseline and computational cost

```bash
cd Part_E/E_module
python run.py validate
python run.py cost --b-root ../../B_Delivery_to_D_updated
python run.py analytic --b-root ../../B_Delivery_to_D_updated
python run.py vehicle-timing --a-root ../../A_Delivery_updated --b-root ../../B_Delivery_to_D_updated --d-root ../../D_Final
python run.py figures
cd ../..
```

Writes timing and accuracy tables to `Part_E/E_module/results/raw/` and figures to `results/figures/` within that module. For fresh linear predictions and evaluation, see the [E README](Part_E/E_module/README.md).

## Course Connections

The project applies concepts from Numerical Computation, particularly:

- Interpolation and approximation errors
- Cubic spline construction
- Systems of linear equations
- LU factorization and partial pivoting
- Condition numbers and numerical stability
- Computational complexity and operation counts

## Data and AI Use

Dataset: TU Darmstadt Database, distributed through PASCAL. Acquisition and citation details: [source provenance](A_Delivery_updated/SOURCE_PROVENANCE.md).

AI assistance is documented in source comments and module READMEs, with separate [D](D_Final/AI_USE.md) and [E](Part_E/E_module/AI_USE.md) declarations.
