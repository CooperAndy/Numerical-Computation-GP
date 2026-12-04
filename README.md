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
| `D_module/` | Earlier evaluation implementation |
| `Part_E/E_module/` | Linear interpolation baseline and computational cost experiments |
| `NC_C_Dec03_E_Supplement/` | Error analysis report drafts and cross-module review documentation |

`D_Final/` contains the final real-vehicle evaluation package. Earlier versions and archived results are retained for development history and provenance.

## Reproducibility

Clone the repository:

```bash
git clone https://github.com/CooperAndy/Numerical-Computation-GP.git
cd Numerical-Computation-GP
```

The project is implemented in Python. Module-specific dependencies, validation procedures and execution commands are documented in their respective README files.

- [Module A — Data Preparation](A_Delivery_updated/README.md)
- [Module B — Numerical Core](B_Delivery_to_D_updated/README.md)
- [Module C — Error Analysis](C/README.md)
- [Module D — Final Evaluation](D_Final/README.md)
- [Module E — Baseline and Cost Analysis](Part_E/E_module/README.md)

## Course Connections

The project applies concepts from Numerical Computation, particularly:

- Interpolation and approximation errors
- Cubic spline construction
- Systems of linear equations
- LU factorization and partial pivoting
- Condition numbers and numerical stability
- Computational complexity and operation counts

## Dataset and References

The vehicle images and annotations originate from the TU Darmstadt Database distributed through the PASCAL Object Recognition Database Collection.

Dataset provenance and sample selection criteria are documented in `A_Delivery_updated/`.

**Reference**

B. Leibe, A. Leonardis, and B. Schiele. Combined Object Categorization and Segmentation with an Implicit Shape Model. Workshop on Statistical Learning in Computer Vision, 2004.

## AI Use

Module-level AI assistance is documented in the corresponding source files and supporting documents where applicable. The final project report will include the team-approved AI Use Declaration in accordance with the course requirements.

---

Developed as part of the 2026 Numerical Computation Group Project at Beijing Normal–Hong Kong Baptist University.
