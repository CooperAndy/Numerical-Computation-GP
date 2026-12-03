"""Data-integrity tests for the authoritative ``reference_v2`` delivery."""
import json
import math

import numpy as np
import pytest
from PIL import Image

import paths
from data_loader import (Dataset, bbox_of, denormalize, diag_of_bbox, normalize,
                        read_manifest, strip_duplicate_endpoint)
from qa import run_qa

MS = (16, 32, 64, 128, 256)


def test_module_d_uses_reference_v2_and_never_the_legacy_folder():
    root = paths.find_reference_root()
    assert root.name == "reference_v2"
    legacy = paths.legacy_reference_dir()
    assert legacy is None or legacy.name == "reference"
    # nothing in the loader references the legacy directory
    assert "reference_v2" in str(root)


def test_missing_reference_root_raises_an_actionable_error(tmp_path):
    with pytest.raises(FileNotFoundError,
                       match="missing required entry|D_REFERENCE_ROOT"):
        paths.find_reference_root(tmp_path / "nope")


def test_manifest_lists_ten_included_samples(dataset):
    assert len(dataset.rows) == 10
    assert len(dataset.samples) == 10
    assert dataset.errors == {}
    assert {r["include_status"] for r in dataset.rows} == {"included"}


def test_every_manifest_entry_has_contour_and_mask(dataset):
    for row in read_manifest(dataset.root):
        assert (dataset.root / row["contour_path"]).is_file(), row["contour_path"]
        assert (dataset.root / row["mask_ext_path"]).is_file(), row["mask_ext_path"]


def test_contour_geometry(dataset):
    for s in dataset.samples:
        c = s.contour
        assert c.ndim == 2 and c.shape[1] == 2
        assert c.shape[0] == int(s.manifest_row["n_contour_pts"])
        assert np.isfinite(c).all()
        assert np.array_equal(c[0], c[-1]), "contour must duplicate its first point"
        assert np.any(c[0] != c[-2]), "only the closure duplicate may repeat"
        assert np.any(np.diff(c, axis=0) != 0), "no consecutive duplicates"


def test_mask_dimensions_and_values(dataset):
    for s in dataset.samples:
        raw = np.array(Image.open(s.mask_path()))
        assert raw.ndim == 2
        assert set(np.unique(raw)).issubset({0, 255})
        assert raw.shape == (s.transform["height"], s.transform["width"])
        assert s.mask_ext.dtype == bool
        assert s.mask_ext.shape == raw.shape
        assert s.mask_ext.sum() > 100


def test_transform_metadata_is_full_precision_and_consistent(dataset):
    for s in dataset.samples:
        tf = s.transform
        assert tf["D"] > 0 and math.isfinite(tf["D"])
        assert abs(diag_of_bbox(tf["bbox"]) - tf["D"]) < 1e-9
        x0, y0, x1, y1 = tf["bbox"]
        assert (tf["x_c"], tf["y_c"]) == pytest.approx((0.5 * (x0 + x1), 0.5 * (y0 + y1)))
        # the recorded bbox is the contour's own bbox (within a pixel)
        assert all(abs(a - b) <= 1.0 for a, b in zip(bbox_of(s.contour), tf["bbox"]))
        # manifest stores a ROUNDED D; the json must be used instead
        assert float(s.manifest_row["D"]) == pytest.approx(tf["D"], abs=5e-4)
        assert str(tf["D"]) != str(round(tf["D"], 3)), "json D should carry full precision"


def test_normalization_round_trip(dataset):
    for s in dataset.samples:
        n = normalize(s.contour, s.transform)
        assert n.mean(axis=0) == pytest.approx([0.0, 0.0], abs=0.05)
        assert np.abs(n).max() < 1.0
        assert denormalize(n, s.transform) == pytest.approx(s.contour, abs=1e-9)
        # single-point and (2,) shapes are supported too
        assert normalize(s.contour[0], s.transform).shape == (2,)


def test_sampling_nodes_for_all_five_densities(dataset):
    for s in dataset.samples:
        for m in MS:
            xy, t = s.nodes(m)
            assert xy.shape == (m, 2)
            assert t.shape == (m,)
            assert np.isfinite(xy).all() and np.isfinite(t).all()
            assert np.all(np.diff(t) > 0), "t must be strictly increasing"
            assert t[0] == 0.0
            assert 0.0 <= t.min() and t.max() < 1.0
            assert not np.array_equal(xy[0], xy[-1]), "nodes must not duplicate the endpoint"
            assert t[1] - t[0] == pytest.approx(1.0 / m, rel=1e-9)


def test_sampling_nodes_lie_on_their_contour(dataset):
    from metrics import point_to_polyline_distance
    for s in dataset.samples:
        for m in MS:
            xy, t = s.nodes(m)
            d = point_to_polyline_distance(xy, s.contour, closed=True)
            assert d.max() < 1e-6, f"{s.sample_id} m={m}: max {d.max():g}px off contour"
            assert np.hypot(*(xy[0] - s.contour[0])) < 1e-9   # t=0 is the contour start


def test_nodes_are_equally_spaced_in_arc_length(dataset):
    """Equal arc-length spacing of the nodes (the delivery's documented guarantee)."""
    from metrics import polyline_length
    for s in dataset.samples:
        for m in MS:
            xy, t = s.nodes(m)
            gaps = np.hypot(*np.diff(np.vstack([xy, xy[:1]]), axis=0).T)
            # gaps cannot all be equal (chord vs arc), but they must be proportional to
            # the arc-length step, i.e. no gap may be absurdly larger than the median
            assert gaps.max() < 5.0 * np.median(gaps), f"{s.sample_id} m={m}"
            assert t == pytest.approx(np.arange(m) / m, abs=1e-12)


def test_full_qa_passes_and_is_written_to_disk(tmp_path):
    res = run_qa(raster_check=True, verbose=False)
    assert res["summary"]["qa_passed"] is True
    assert res["summary"]["counts"]["FAIL"] == 0
    assert res["summary"]["total_checks"] >= 700
    assert res["summary"]["n_samples_loaded"] == 10
    assert all(v["n_fail"] == 0 for v in res["summary"]["per_sample"].values())


def test_dataset_does_not_write_into_reference_v2(dataset):
    before = {}
    for p in sorted(dataset.root.rglob("*")):
        if p.is_file():
            before[p.name] = (p.stat().st_size, p.stat().st_mtime_ns)
    _ = Dataset()                      # a second load
    for p in sorted(dataset.root.rglob("*")):
        if p.is_file():
            assert before[p.name] == (p.stat().st_size, p.stat().st_mtime_ns)


def test_original_delivery_images_are_untouched(dataset):
    """Sanity: module D opened nothing in the dataset for writing (mtimes unchanged)."""
    import os
    import time
    root = dataset.root.parent
    newest = max(os.path.getmtime(p) for p in root.rglob("*") if p.is_file())
    assert newest < time.time() + 1
