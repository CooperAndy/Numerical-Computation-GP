# QA report — A delivery update

Date: 2026-11-14 (Asia/Shanghai)  
Result: **PASS**  
Included samples: **20 total (10 preserved + 10 added)**

## Preservation and interface checks

- The original ZIP was copied and hashed before modification.
- All original `sample_id` values, `vehicle_group_id` values, filenames, directory
  names used in the retained v2 interface, manifest column names, and transform
  keys were preserved.
- The original 10 `reference_v2` contour, mask, node, parameter, and transform
  files were retained byte-for-byte after audit.
- The old `reference/` v1 tree is intentionally omitted from the updated ZIP, as
  requested. `reference_v2/` keeps its existing name and is the only reference tree.
- `manifest.csv` and `reference_v2/manifest.csv` retain their original schemas and
  first 10 identifiers, then add 10 rows in matching order.
- All manifest and reference paths resolve. IDs and vehicle groups are unique.

## Image and mask checks

- Every image has a same-sized mask and overlay; all 20 manifest dimensions match
  the decoded PNG dimensions.
- Masks contain only 0 and 255. The earlier README statement “0/1” was corrected;
  consumers should treat any nonzero value as foreground.
- Each new source image and source mask is a name-matched pair from the same
  official archive. Source-member SHA-256 values are recorded in `provenance.csv`.
- The 10 new overlays were visually inspected; mask placement follows the vehicle
  in each image.

## Contour and transform checks

- Each `*_contour.npy` is `(N, 2)` float64 in `(x, y)` pixel coordinates.
- Every contour is ordered and closed (`first == last`). Consecutive contour steps
  are nonzero and at most `sqrt(2)` pixels, consistent with 8-neighbour tracing.
- Every external mask equals the result of keeping the largest 8-connected source
  component and filling holes from the image boundary.
- Transform keys remain exactly: `x_c`, `y_c`, `D`, `width`, `height`, `bbox`,
  `note`. `D` is the bounding-box diagonal.
- Maximum normalize/inverse round-trip error: `7.105427357601002e-15` pixels.

## Equal-arc-length sampling checks

- For every sample, node files exist for `m = 16, 32, 64, 128, 256`.
- `nodes_t` has shape `(m,)` and exactly equals `arange(m) / m`, so values are in
  `[0, 1)` without duplicating the periodic endpoint.
- `nodes_xy` has shape `(m, 2)` and was checked against cumulative closed-polyline
  arc-length interpolation at the corresponding targets.
- Maximum regeneration difference: `9.993854632739385e-10` pixels. This is the
  historical v2 rounding scale; newly generated files use full float64 values.

## B/D/E compatibility conclusion

The package is compatible with consumers that use the existing manifest fields,
`reference_v2` path layout, `(x, y)` coordinates, periodic `t` convention, and
transform/inverse-transform keys. No downstream-facing name or key was renamed.

Re-run from the package root with:

```bash
python qa_validate.py
```

Runtime requirements: Python 3, NumPy, and Pillow.
