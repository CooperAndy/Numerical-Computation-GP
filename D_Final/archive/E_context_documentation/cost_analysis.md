# Member E computational-cost notes

Size variables: `P=H*W` pixels, `N` ordered reference-contour points, `m`
interpolation nodes, `q` reconstructed output points, and `R` metric-resampling points.

## Costs that match the current code

- A sampling currently uses `searchsorted`: `O(N + m log N)` after cumulative lengths.
- Dense matrix zero-initialisation and storage: `O(m^2)`.
- B elimination arithmetic:
  `2m^3/3 - m^2/2 - m/6` divisions, multiplications, and subtractions under the
  documented counting convention.
- Pivot search: `m(m-1)/2` comparisons, with row exchanges separately reported.
- Forward and backward substitution for two coordinate right-hand sides:
  `4m^2 - 2m` arithmetic operations.
- Sorted spline evaluation: `O(m + q)` interval scanning plus constant Horner work per point.
- E periodic-linear preparation/evaluation: `O(m + q)` time and `O(m + q)` output-inclusive space.
- D's current symmetric-distance implementation resamples both loops to `R` points and
  compares `R` points to `R` segments in each direction: `O(N + q + R^2)`, not the
  earlier planned `O(R(N+q))` model.

These statements must be rechecked if any final loop or metric implementation changes.
