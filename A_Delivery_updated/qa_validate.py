"""Validate the complete delivery and print a machine-readable QA summary."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np
from PIL import Image

from contour import load_binary_mask, prepare_outer_mask, trace_outer_contour
from sampling import equal_arc_length_nodes, inverse_xy, normalize_xy, transform_from_contour

ROOT = Path(__file__).resolve().parent
M_VALUES = (16, 32, 64, 128, 256)
EXPECTED_TRANSFORM_KEYS = {"x_c", "y_c", "D", "width", "height", "bbox", "note"}


def main() -> None:
    rows = list(csv.DictReader((ROOT / "manifest.csv").open(encoding="utf-8")))
    refs = list(csv.DictReader((ROOT / "reference_v2" / "manifest.csv").open(encoding="utf-8")))
    assert len(rows) == 20 == len(refs)
    assert [r["sample_id"] for r in rows] == [r["sample_id"] for r in refs]
    assert len({r["sample_id"] for r in rows}) == 20
    assert len({r["vehicle_group_id"] for r in rows}) == 20
    max_inverse_error = 0.0
    max_regeneration_error = 0.0
    for row, ref in zip(rows, refs):
        base = Path(row["image_path"]).stem
        image = Image.open(ROOT / row["image_path"])
        mask_image = Image.open(ROOT / row["mask_path"]).convert("L")
        mask_values = set(np.unique(np.asarray(mask_image)).tolist())
        assert mask_values <= {0, 255} and 255 in mask_values
        assert image.size == mask_image.size == (int(row["width"]), int(row["height"]))
        assert Image.open(ROOT / row["overlay_path"]).size == image.size
        combo_size = Image.open(ROOT / "combos" / f"{base}_combo.png").size
        # Historical previews include labels/margins; new previews are exactly 3 panels.
        assert combo_size[0] >= 3 * image.width and combo_size[1] >= image.height
        outer = prepare_outer_mask(load_binary_mask(ROOT / row["mask_path"]))
        contour = np.load(ROOT / "reference_v2" / ref["contour_path"])
        regenerated = trace_outer_contour(outer)
        assert np.array_equal(contour, regenerated)
        assert contour.dtype == np.float64 and contour.shape == (int(ref["n_contour_pts"]), 2)
        assert np.array_equal(contour[0], contour[-1])
        steps = np.linalg.norm(np.diff(contour, axis=0), axis=1)
        assert np.all((steps > 0) & (steps <= np.sqrt(2.0)))
        ext = np.asarray(Image.open(ROOT / "reference_v2" / ref["mask_ext_path"]).convert("L")) > 0
        assert np.array_equal(ext, outer)
        tf_path = ROOT / "reference_v2" / "nodes" / f"{base}_transform.json"
        tf = json.loads(tf_path.read_text(encoding="utf-8"))
        assert set(tf) == EXPECTED_TRANSFORM_KEYS
        expected_tf = transform_from_contour(contour, image.width, image.height)
        for key in ("x_c", "y_c", "D"):
            assert abs(float(tf[key]) - float(expected_tf[key])) < 1e-12
        recovered = inverse_xy(normalize_xy(contour, tf), tf)
        max_inverse_error = max(max_inverse_error, float(np.max(np.abs(recovered - contour))))
        for m in M_VALUES:
            xy = np.load(ROOT / "reference_v2" / "nodes" / f"{base}_nodes_xy_m{m}.npy")
            t = np.load(ROOT / "reference_v2" / "nodes" / f"{base}_nodes_t_m{m}.npy")
            assert xy.shape == (m, 2) and t.shape == (m,)
            assert np.array_equal(t, np.arange(m, dtype=np.float64) / m)
            xy_expected, t_expected = equal_arc_length_nodes(contour, m)
            assert np.array_equal(t, t_expected)
            # Historical v2 nodes were rounded to about 1e-9; retain them byte-for-byte.
            error = float(np.max(np.abs(xy - xy_expected)))
            max_regeneration_error = max(max_regeneration_error, error)
            assert error <= 1.1e-9
    print(json.dumps({
        "status": "PASS", "samples": len(rows), "m_values": list(M_VALUES),
        "max_inverse_error_px": max_inverse_error,
        "max_node_regeneration_error_px": max_regeneration_error,
        "interfaces": "manifest/reference_v2 paths, IDs, filenames and transform keys validated",
    }, indent=2))


if __name__ == "__main__":
    main()
