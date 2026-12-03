"""End-to-end pipeline + B/E integration tests (spec sections 8, 11, 12)."""
import json

import numpy as np
import pytest

import paths
from data_loader import Dataset, normalize
from integration import (PredictionRecord, available_methods, evaluate_predictions,
                         load_prediction_dir, register_method, reconstruct,
                         unregister_method, SCHEMA_DOC)
from metrics import calculate_iou, symmetric_contour_distance
from pipeline import evaluate_reconstruction, resolve_to_pixel
from prototype_methods import METHOD_LINEAR, METHOD_TEMP_SPLINE, PROTOTYPE_METHODS
from rasterization import rasterize_curve


# --------------------------------------------------------------------------- #
def test_perfect_reconstruction_scores_ideally(sample):
    """Feeding A's own contour back through the pipeline must give IoU 1, distance 0."""
    row = evaluate_reconstruction(sample, sample.contour, method="SELF_TEST", m=16,
                                  q=sample.contour.shape[0], R=2048)
    assert row["iou"] == pytest.approx(1.0)
    assert row["distance_px"] == pytest.approx(0.0, abs=1e-12)
    assert row["distance_normalized"] == pytest.approx(0.0, abs=1e-12)
    assert row["validity_status"] == "valid"
    assert row["metrics_status"] == "ok"
    assert row["q"] == sample.contour.shape[0]


def test_coordinate_system_is_respected_not_assumed(sample):
    xy, t = sample.nodes(32)
    from prototype_methods import reconstruct as pre
    curve = pre(METHOD_TEMP_SPLINE, xy, t, q=1024)
    pixel = evaluate_reconstruction(sample, curve, "M", 32, q=1024, R=1024)
    norm = evaluate_reconstruction(sample, normalize(curve, sample.transform), "M", 32,
                                  q=1024, R=1024, coordinate_system="normalized")
    assert pixel["distance_normalized"] == pytest.approx(norm["distance_normalized"],
                                                        rel=1e-12)
    assert pixel["iou"] == pytest.approx(norm["iou"], rel=1e-9)
    with pytest.raises(ValueError, match="does not guess"):
        resolve_to_pixel(curve, "unknown", sample.transform)
    with pytest.raises(ValueError, match="does not guess"):
        resolve_to_pixel(curve, "pixel_or_normalized_maybe", sample.transform)


def test_broken_curve_is_recorded_as_na_not_dropped(sample):
    bad = sample.contour.copy()
    bad[10, 0] = np.nan
    row = evaluate_reconstruction(sample, bad, "M", 32, q=bad.shape[0], R=512)
    assert row["metrics_status"] == "NA"
    assert row["validity_status"] == "invalid"
    assert row["distance_px"] is None and row["iou"] is None
    assert row["failure_reason"].startswith("non_finite_coordinates")
    # and a curve that is measurable but unreliable keeps its numbers
    wiggly = sample.contour + np.random.default_rng(0).normal(0, 0.4,
                                                             sample.contour.shape)
    row2 = evaluate_reconstruction(sample, wiggly, "M", 32, q=len(wiggly), R=512)
    assert row2["metrics_status"] == "ok"
    assert row2["distance_px"] is not None and row2["iou"] is not None


def test_evaluation_is_deterministic(dataset):
    s = dataset.samples[1]
    xy, t = s.nodes(64)
    from prototype_methods import reconstruct as pre
    outs = []
    for _ in range(2):
        c = pre(METHOD_TEMP_SPLINE, xy, t, q=4096)
        outs.append(evaluate_reconstruction(s, c, "M", 64, q=4096, R=2048))
    assert outs[0]["distance_px"] == outs[1]["distance_px"]
    assert outs[0]["iou"] == outs[1]["iou"]
    assert np.array_equal(outs[0]["_curve_pixel"], outs[1]["_curve_pixel"])


def test_both_methods_share_nodes_grid_rasterisation(dataset):
    """Same nodes, same q, same R, same rasteriser — only the interpolant differs."""
    from prototype_methods import reconstruct as pre
    for s in dataset.samples[:3]:
        xy, t = s.nodes(32)
        curves = {m: pre(m, xy, t, q=2048) for m in PROTOTYPE_METHODS}
        masks = {m: rasterize_curve(c, s.image_shape) for m, c in curves.items()}
        for m, c in curves.items():
            assert c.shape == (2048, 2)
            assert masks[m].shape == s.mask_ext.shape
            row = evaluate_reconstruction(s, c, m, 32, q=2048, R=1024)
            assert row["q"] == 2048 and row["R"] == 1024
            assert row["coordinate_system"] == "pixel"


# --------------------------------------------------------------------------- #
class _ToyMethod:
    calls = 0

    def __call__(self, nodes_xy, nodes_t, q):
        type(self).calls += 1
        xy = np.asarray(nodes_xy, float)
        ts = np.linspace(0, 1, q, endpoint=False)
        return np.column_stack([np.interp(ts, np.append(nodes_t, 1.0),
                                          np.append(xy[:, 0], xy[0, 0])),
                                np.interp(ts, np.append(nodes_t, 1.0),
                                          np.append(xy[:, 1], xy[0, 1]))])


def test_official_method_registration_flow(dataset):
    s = dataset.samples[0]
    xy, t = s.nodes(16)
    mid = register_method("B_Periodic_Cubic_Spline", _ToyMethod())
    try:
        assert mid == "B_Periodic_Cubic_Spline"
        assert "B_Periodic_Cubic_Spline" in available_methods()
        with pytest.raises(KeyError, match="already registered"):
            register_method("B_Periodic_Cubic_Spline", _ToyMethod())
        c = reconstruct("B_Periodic_Cubic_Spline", xy, t, q=512)
        assert c.shape == (512, 2) and _ToyMethod.calls == 1
        row = evaluate_reconstruction(s, c, "B_Periodic_Cubic_Spline", 16, q=512, R=512)
        assert row["method"] == "B_Periodic_Cubic_Spline"
        assert row["iou"] is not None
    finally:
        unregister_method("B_Periodic_Cubic_Spline")
    assert "B_Periodic_Cubic_Spline" not in available_methods()


def test_registered_method_must_return_q_by_2(dataset):
    xy, t = dataset.samples[0].nodes(16)
    register_method("BAD_SHAPE", lambda a, b, q: np.zeros((q - 1, 2)), replace=True)
    try:
        with pytest.raises(ValueError, match=r"expected output \(q, 2\)"):
            reconstruct("BAD_SHAPE", xy, t, q=64)
    finally:
        unregister_method("BAD_SHAPE")
    with pytest.raises(TypeError):
        register_method("NOT_CALLABLE", "nope")


def test_prediction_record_round_trip_and_enforcement(dataset, tmp_path):
    s = dataset.samples[2]
    xy, t = s.nodes(64)
    from prototype_methods import reconstruct as pre
    curve = pre(METHOD_TEMP_SPLINE, xy, t, q=1024)
    rec = PredictionRecord(s.sample_id, METHOD_TEMP_SPLINE, 64, curve, 1024, "pixel", "ok")
    npy, side = rec.save(tmp_path)
    assert npy.is_file() and side.is_file()
    meta = json.loads(side.read_text())
    assert meta["sample_id"] == s.sample_id and meta["q"] == 1024
    assert meta["coordinate_system"] == "pixel" and meta["status"] == "ok"
    assert meta["endpoint_duplicated"] is False
    back = PredictionRecord.load(npy)
    assert np.array_equal(back.curve_xy, curve)
    row = back.evaluate(dataset, R=1024)
    assert row["sample_id"] == s.sample_id and row["iou"] is not None
    # sidecar is mandatory
    side.unlink()
    with pytest.raises(FileNotFoundError, match="coordinate system must be declared"):
        PredictionRecord.load(npy)
    # bogus coordinate system / status / shape are rejected at construction
    with pytest.raises(ValueError, match="coordinate_system must be one of"):
        PredictionRecord(s.sample_id, "M", 64, curve, 1024, "who_knows")
    with pytest.raises(ValueError, match="status must be"):
        PredictionRecord(s.sample_id, "M", 64, curve, 1024, "pixel", "maybe")
    with pytest.raises(ValueError, match=r"curve_xy must be \(q, 2\)"):
        PredictionRecord(s.sample_id, "M", 64, curve[:, :1], 1024, "pixel")


def test_load_and_evaluate_a_prediction_directory(dataset, tmp_path):
    from prototype_methods import reconstruct as pre
    for s in dataset.samples[:2]:
        for m in (16, 32):
            xy, t = s.nodes(m)
            PredictionRecord(s.sample_id, METHOD_TEMP_SPLINE, m,
                             pre(METHOD_TEMP_SPLINE, xy, t, q=512), 512, "pixel",
                             "ok").save(tmp_path)
    recs = load_prediction_dir(tmp_path)
    assert len(recs) == 4
    rows = evaluate_predictions(tmp_path, dataset, R=512)
    assert len(rows) == 4
    assert all(r["metrics_status"] == "ok" for r in rows)
    # a half-written prediction must fail loudly, not be skipped
    (tmp_path / "orphan.npy").write_bytes(np.zeros((8, 2), dtype=np.float64).tobytes())
    with pytest.raises(ValueError, match="invalid prediction files"):
        load_prediction_dir(tmp_path)


def test_schema_documentation_lists_the_contract_fields():
    assert set(SCHEMA_DOC["input"]) >= {"sample_id", "m", "nodes_xy", "nodes_t", "q",
                                       "transform"}
    assert set(SCHEMA_DOC["output"]) >= {"sample_id", "method", "m", "curve_xy", "q",
                                         "coordinate_system", "status"}


def test_paths_are_not_hardcoded():
    root = paths.find_reference_root()
    assert root.is_absolute() and root.name == "reference_v2"
    assert paths.module_root() == __import__("pathlib").Path(__file__).resolve().parents[1]
    assert (paths.results_dir() / "pilot").parent == paths.results_dir()
    # no drive letters or user home directories in shipped code (src/ + experiments/)
    tokens = ("E:\\", "C:\\", "D:\\", "Users", "/home/", "AppData", "\\\\")
    checked = 0
    for sub in ("src", "experiments"):
        for p in sorted((paths.module_root() / sub).glob("*.py")):
            text = p.read_text(encoding="utf-8")
            checked += 1
            for token in tokens:
                assert token not in text, f"{sub}/{p.name} hardcodes {token!r}"
    assert checked >= 12


def test_pilot_output_paths_keep_prototypes_separate():
    out = paths.results_dir() / "pilot" / "prototype_only"
    assert out.name == "prototype_only"
    assert (out.parent / "official").resolve() != out.resolve()


# --------------------------------------------------------------------------- #
# regression: everything must be measured in pixel space (audit item 1)
# --------------------------------------------------------------------------- #
# Fields that would silently disagree if a normalised curve were validated against the
# pixel-space reference / image size before being inverted.
_DIAGNOSTIC_FIELDS = ("val_area_px2", "val_signed_area_px2", "val_bbox_expansion_px",
                      "val_closure_gap_px", "val_closing_edge_px",
                      "val_max_deviation_px", "val_min_segment_px", "bbox_xmin",
                      "bbox_ymin", "bbox_xmax", "bbox_ymax")


def _assert_rows_equal(a: dict, b: dict, what: str) -> None:
    assert a["validity_status"] == b["validity_status"], (what, "status")
    assert a["self_intersection"] == b["self_intersection"], (what, "self_intersection")
    assert a["out_of_bounds"] == b["out_of_bounds"], (what, "out_of_bounds")
    assert a["warnings"] == b["warnings"], (what, a["warnings"], b["warnings"])
    assert a["failure_reason"] == b["failure_reason"], (what, "failure_reason")
    assert a["distance_px"] == pytest.approx(b["distance_px"], rel=1e-12, abs=1e-15)
    assert a["distance_normalized"] == pytest.approx(b["distance_normalized"], rel=1e-12)
    assert a["iou"] == pytest.approx(b["iou"], rel=1e-12)
    assert a["raster_area"] == b["raster_area"]
    for key in ("area_px2", "signed_area_px2", "bbox_expansion_px", "closure_gap_px",
                "closing_edge_px", "max_deviation_px", "min_segment_px",
                "area_ratio_vs_reference"):
        va, vb = a[f"val_{key}"], b[f"val_{key}"]
        if isinstance(va, (int, float)) and va is not None:
            assert va == pytest.approx(vb, rel=1e-9, abs=1e-12), (key, va, vb)
        else:
            assert va == vb, (key, va, vb)
    for key in ("bbox_xmin", "bbox_ymin", "bbox_xmax", "bbox_ymax"):
        assert a[f"val_{key}"] == pytest.approx(b[f"val_{key}"], abs=1e-9), key


@pytest.mark.parametrize("sample_index", [0, 4, 9])
def test_pixel_and_normalized_inputs_agree_on_every_field(dataset, sample_index):
    """Same geometry, two declared spaces -> identical validation and metrics.

    Before the fix, validate_curve() saw the NORMALISED array while being handed a
    pixel-space reference contour, mask and image size, so area, bbox expansion,
    max deviation and the out-of-bounds flag were computed in mixed units.
    """
    s = dataset.samples[sample_index]
    base = evaluate_reconstruction(s, s.contour, "M", 64, q=len(s.contour), R=1024,
                                   coordinate_system="pixel")
    nrm = evaluate_reconstruction(s, normalize(s.contour, s.transform), "M", 64,
                                  q=len(s.contour), R=1024,
                                  coordinate_system="normalized")
    _assert_rows_equal(base, nrm, s.sample_id)
    # a perfect reconstruction must still be perfect from the normalised side
    assert nrm["iou"] == pytest.approx(1.0)
    assert nrm["distance_px"] == pytest.approx(0.0, abs=1e-12)
    assert nrm["val_area_px2"] == pytest.approx(float(s.mask_ext.sum()), rel=0.05)
    assert nrm["evaluated_in"] == "pixel"


def test_unresolved_normalised_curve_would_have_been_mislabelled_valid(dataset):
    """The bug's signature: a pixel-sized area is only possible after inversion."""
    s = dataset.samples[3]
    nrm = normalize(s.contour, s.transform)
    # area of the raw normalised array is ~1/D^2 of the true pixel area (~0.02 px^2)
    from curve_validation import signed_area
    assert abs(signed_area(strip_dup(nrm))) < 1.0 < s.transform["D"] ** 2
    row = evaluate_reconstruction(s, nrm, "M", 64, q=len(nrm), R=512,
                                  coordinate_system="normalized")
    assert row["val_area_px2"] > 1000.0          # measured in pixels, not in 1/D^2 units


def strip_dup(curve):
    from data_loader import strip_duplicate_endpoint
    return strip_duplicate_endpoint(curve)


def test_normalised_reconstruction_matches_its_pixel_twin(dataset):
    """Same check with a real reconstruction (not a copy of the reference) as input."""
    from prototype_methods import METHOD_TEMP_SPLINE, reconstruct
    s = dataset.samples[7]
    xy, t = s.nodes(32)
    curve = reconstruct(METHOD_TEMP_SPLINE, xy, t, q=2048)
    a = evaluate_reconstruction(s, curve, "M", 32, q=2048, R=1024,
                                coordinate_system="pixel")
    b = evaluate_reconstruction(s, normalize(curve, s.transform), "M", 32, q=2048, R=1024,
                                coordinate_system="normalized")
    _assert_rows_equal(a, b, "reconstruction")
    assert 0.0 < b["iou"] < 1.0 and b["distance_px"] > 0.0


def test_bad_structure_and_unresolvable_space_are_na_not_silently_valid(dataset):
    s = dataset.samples[0]
    bad_shape = evaluate_reconstruction(s, np.zeros((10, 3)), "M", 16, q=10)
    assert bad_shape["metrics_status"] == "NA"
    assert bad_shape["validity_status"] == "invalid"
    assert "curve_xy must be" in bad_shape["failure_reason"]
    bad_space = evaluate_reconstruction(s, s.contour, "M", 16, q=len(s.contour),
                                        coordinate_system="metres")
    assert bad_space["metrics_status"] == "NA"
    assert "coordinate_resolution_failed" in bad_space["failure_reason"]
    nan_norm = normalize(s.contour, s.transform).copy()
    nan_norm[3, 0] = np.nan
    bad_fin = evaluate_reconstruction(s, nan_norm, "M", 16, q=len(nan_norm),
                                      coordinate_system="normalized")
    assert bad_fin["failure_reason"] == "non_finite_coordinates:1"
    assert bad_fin["metrics_status"] == "NA"


# --------------------------------------------------------------------------- #
# audit item 3: PredictionRecord must check its metadata, not trust it
# --------------------------------------------------------------------------- #
def _write_record(tmp_path, s, method=METHOD_TEMP_SPLINE, m=16, q=64, curve=None,
                  coordinate_system="pixel", status="ok", dtype="float64", shape=None,
                  declared_q=None, sample_id=None, filename=None,
                  declared_dtype=None):
    from prototype_methods import reconstruct
    xy, t = s.nodes(m)
    curve = reconstruct(METHOD_TEMP_SPLINE, xy, t, q=q) if curve is None else curve
    arr = np.asarray(curve, dtype=dtype)
    npy = tmp_path / (filename or PredictionRecord.filename(s.sample_id, method, m))
    np.save(npy, arr)
    meta = {"sample_id": sample_id or s.sample_id, "method": method, "m": m,
            "q": declared_q if declared_q is not None else int(arr.shape[0]),
            "coordinate_system": coordinate_system, "status": status,
            "dtype": declared_dtype or dtype, "shape": list(shape or arr.shape),
            "notes": ""}
    npy.with_suffix(".json").write_text(json.dumps(meta), encoding="utf-8")
    return s.sample_id, npy


def test_sidecar_q_must_match_the_array_length(dataset, tmp_path):
    s = dataset.samples[0]
    _, npy = _write_record(tmp_path, s, q=64, declared_q=999)
    with pytest.raises(ValueError, match=r"sidecar q=999 but the \.npy has 64 rows"):
        PredictionRecord.load(npy)


def test_sidecar_shape_and_dtype_must_match_the_file(dataset, tmp_path):
    s = dataset.samples[0]
    _, npy = _write_record(tmp_path, s, q=32, shape=[64, 2])
    with pytest.raises(ValueError, match=r"sidecar shape=\[64, 2\]"):
        PredictionRecord.load(npy)
    _, npy2 = _write_record(tmp_path, s, q=32, dtype="float64", declared_dtype="float32")
    with pytest.raises(ValueError, match=r"dtype='float32' but the \.npy holds"):
        PredictionRecord.load(npy2)


def test_array_on_disk_must_be_q_by_2(dataset, tmp_path):
    s = dataset.samples[0]
    _, npy = _write_record(tmp_path, s, q=32, curve=np.zeros((32, 3)), shape=[32, 3])
    with pytest.raises(ValueError, match=r"expected a \(q, 2\) array on disk"):
        PredictionRecord.load(npy)


def test_filename_and_metadata_must_agree(dataset, tmp_path):
    s = dataset.samples[0]
    _, npy = _write_record(tmp_path, s, q=32, filename="tud_29014-sml__X__m32.npy",
                           sample_id=s.sample_id)
    with pytest.raises(ValueError, match="D would otherwise score the wrong vehicle"):
        PredictionRecord.load(npy)


def test_endpoint_duplicated_output_is_rejected_then_opt_in_strips_it(dataset, tmp_path):
    """The contract is q UNIQUE points; a closed array would double-weight the seam."""
    s = dataset.samples[0]
    from prototype_methods import reconstruct
    xy, t = s.nodes(32)
    open_curve = reconstruct(METHOD_TEMP_SPLINE, xy, t, q=64)
    closed = np.vstack([open_curve, open_curve[:1]])
    _, npy = _write_record(tmp_path, s, q=65, curve=closed)
    with pytest.raises(ValueError, match="duplicates its endpoint"):
        PredictionRecord.load(npy)
    rec = PredictionRecord.load(npy, allow_endpoint_duplicate=True)
    assert rec.q == 64 and rec.curve_xy.shape == (64, 2)
    assert "endpoint_duplicate_stripped_by_module_D" in rec.notes
    # constructing such a record in-process is refused the same way
    with pytest.raises(ValueError, match="duplicates its endpoint"):
        PredictionRecord(s.sample_id, "X", 32, closed, 65, "pixel", "ok")
    # and D's own prototype outputs never trip this rule
    ok = PredictionRecord(s.sample_id, METHOD_TEMP_SPLINE, 32, open_curve, 64, "pixel", "ok")
    assert ok.metadata()["points_are_unique_on_loop"] is True


def test_failed_status_is_scored_as_na_with_the_producer_reason(dataset):
    s = dataset.samples[0]
    assert s is not None
    rec = PredictionRecord(s.sample_id, "B_Periodic_Cubic_Spline", 16,
                           np.full((4096, 2), np.nan), 4096, "pixel", "failed",
                           notes="LU factorisation singular at m=16")
    row = rec.evaluate(dataset, R=512)
    assert row["metrics_status"] == "NA"
    assert row["validity_status"] == "invalid"
    assert row["distance_px"] is None and row["iou"] is None
    assert "producer_status=failed" in row["failure_reason"]
    assert "singular" in row["failure_reason"]
    with pytest.raises(ValueError, match="non-finite coordinates with status='ok'"):
        PredictionRecord(s.sample_id, "X", 16, np.full((8, 2), np.inf), 8, "pixel", "ok")


def test_unknown_sample_id_is_reported_loudly(dataset):
    from prototype_methods import reconstruct
    s = dataset.samples[0]
    rec = PredictionRecord("tud_does_not_exist", "X", 16,
                           reconstruct(METHOD_LINEAR, *s.nodes(16), q=64), 64, "pixel")
    with pytest.raises(KeyError, match="unknown sample_id"):
        rec.evaluate(dataset)


def test_required_sidecar_fields_are_enforced(dataset, tmp_path):
    s = dataset.samples[0]
    _, npy = _write_record(tmp_path, s, q=32)
    meta = json.loads(npy.with_suffix(".json").read_text())
    del meta["status"]
    npy.with_suffix(".json").write_text(json.dumps(meta))
    with pytest.raises(KeyError, match=r"required field\(s\) absent: \['status'\]"):
        PredictionRecord.load(npy)
    npy.with_suffix(".json").write_text("[1, 2, 3]")
    with pytest.raises(ValueError, match="must be a JSON object"):
        PredictionRecord.load(npy)


def test_record_construction_checks(dataset):
    from prototype_methods import reconstruct
    s = dataset.samples[0]
    good = reconstruct(METHOD_TEMP_SPLINE, *s.nodes(16), q=64)
    with pytest.raises(ValueError, match=r"declared q=9 disagrees"):
        PredictionRecord(s.sample_id, "X", 16, good, 9, "pixel", "ok")
    with pytest.raises(ValueError, match="needs q >= 3 points"):
        PredictionRecord(s.sample_id, "X", 16, good[:2], 2, "pixel", "ok")
    with pytest.raises(ValueError, match="coordinate_system must be one of"):
        PredictionRecord(s.sample_id, "X", 16, good, 64, None, "ok")
    with pytest.raises(ValueError, match="status must be one of"):
        PredictionRecord(s.sample_id, "X", 16, good, 64, "pixel", "maybe")
    with pytest.raises(ValueError, match="method must be a non-empty string"):
        PredictionRecord(s.sample_id, "", 16, good, 64, "pixel", "ok")


def test_saved_records_still_round_trip_after_hardening(dataset, tmp_path):
    s = dataset.samples[1]
    from prototype_methods import reconstruct
    curve = reconstruct(METHOD_TEMP_SPLINE, *s.nodes(64), q=128)
    rec = PredictionRecord(s.sample_id, METHOD_TEMP_SPLINE, 64, curve, 128, "pixel", "ok")
    npy, side = rec.save(tmp_path)
    meta = json.loads(side.read_text())
    assert meta["q"] == 128 == meta["n_points"] and meta["shape"] == [128, 2]
    back = PredictionRecord.load(npy)
    assert np.array_equal(back.curve_xy, curve) and back.q == 128
    assert back.evaluate(dataset, R=512)["metrics_status"] == "ok"
