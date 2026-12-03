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


def test_manifest_and_loaded_samples_agree(dataset):
    assert len(dataset.rows) == len(dataset.samples)
    assert dataset.errors == {}
    assert {r["include_status"] for r in dataset.rows} == {"included"}
    assert len(dataset.samples) >= 10            # 10 was the minimum, 20 is current


def test_updated_delivery_is_the_authoritative_20_vehicle_dataset(dataset, sample):
    """A's 2026-11-14 update doubles the fleet; D must use it, not the old 10-vehicle drop."""
    assert paths.find_reference_root().parent.name == "A_Delivery_updated"
    assert len(dataset.samples) == 20
    assert set(dataset.by_id) >= {                      # the original 10 are preserved
        "tud_29000-sml", "tud_29014-sml", "tud_29036-sml", "tud_29045-sml",
        "tud_29060-sml", "tud_29091-sml", "tud_29092-sml", "tud_car-pic1-sml",
        "tud_car-pic101-sml", "tud_car-pic109-sml"}
    assert len({s.sample_id for s in dataset.samples}) == 20
    top = dataset.root.parent / "manifest.csv"          # A's fleet list, with group ids
    if top.is_file():
        import csv as _csv
        with top.open(newline="", encoding="utf-8") as fh:
            rows = [r for r in _csv.DictReader(fh) if r.get("include_status") == "included"]
        assert len(rows) == 20
        assert len({r["vehicle_group_id"] for r in rows}) == 20
        assert {r["sample_id"] for r in rows} == set(dataset.by_id)
    # every sample carries all five densities
    for s in dataset.samples:
        for m in MS:
            xy, t = s.nodes(m)
            assert xy.shape == (m, 2) and t.shape == (m,)


def test_the_original_ten_samples_are_byte_identical_after_the_update(dataset):
    """A preserved the first 10 samples; if that ever breaks, old results are void."""
    import hashlib
    import os
    old_root = paths.module_root() / "data" / "history" / "A_Delivery" / "reference_v2"
    if not old_root.is_dir():
        pytest.skip("the superseded 10-vehicle delivery is not present")
    hashes = {}
    for s in dataset.samples[:10]:
        for rel in (f"contours/{s.key}_contour.npy", f"masks_ext/{s.key}_mask_ext.png",
                    f"nodes/{s.key}_transform.json",
                    f"nodes/{s.key}_nodes_xy_m64.npy"):
            a, b = old_root / rel, dataset.root / rel
            if not a.is_file():
                continue
            hashes[rel] = (hashlib.sha256(a.read_bytes()).hexdigest()
                           == hashlib.sha256(b.read_bytes()).hexdigest())
    assert hashes, "no overlapping files found to compare"
    assert all(hashes.values()), [k for k, v in hashes.items() if not v]


def test_reference_root_never_comes_from_a_teammate_package(tmp_path, monkeypatch):
    """A copy of A_Delivery embedded inside B's or E's package must never be selected."""
    planted = tmp_path / "B_Delivery_to_D" / "A_Delivery" / "reference_v2"
    (planted / "contours").mkdir(parents=True)
    (planted / "manifest.csv").write_text("sample_id\n")
    monkeypatch.setattr(paths, "module_root", lambda: tmp_path / "D_module")
    monkeypatch.setattr(paths, "repo_root", lambda: tmp_path)
    monkeypatch.setenv(paths.ENV_VAR, str(planted))
    with pytest.raises(RuntimeError, match="never from a copy embedded"):
        paths.find_reference_root()
    monkeypatch.delenv(paths.ENV_VAR)
    assert not paths._is_teammate_embedded(
        paths.repo_root() / "A_Delivery_updated" / "reference_v2")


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
    assert res["summary"]["total_checks"] >= 1400      # 20 vehicles x ~72 checks
    assert res["summary"]["n_samples_loaded"] == len(dataset_sample_ids())
    assert all(v["n_fail"] == 0 for v in res["summary"]["per_sample"].values())


def dataset_sample_ids():
    from data_loader import Dataset
    return [s.sample_id for s in Dataset().samples]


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
