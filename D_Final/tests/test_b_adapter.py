"""Tests for the member-B delivery adapter (audit item: format compatibility only).

Two layers:

* the REAL delivery (`B_Delivery_to_D.zip`, auto-discovered) — read-only;
* synthetic mini-deliveries written into pytest's tmp_path, used to prove the strict
  rejection paths. B's own files are never touched.
"""
import io
import sys
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import environment as ENV
from adapters import b_adapter as B
from data_loader import Dataset
from integration import PredictionRecord
from pipeline import COORD_PIXEL, resolve_to_pixel


@pytest.fixture(scope="module")
def ds():
    return Dataset()


#: B's original 10-vehicle / 50-curve delivery, and the 20-vehicle / 100-curve output of
#: re-running B's own reconstruct_for_d.py against A's updated dataset.
ORIGINAL_ZIP_NAMES = ("archive/fixtures/B_Delivery_to_D_predictions_only.zip", "B_Delivery_to_D.zip", "../B_Delivery_to_D.zip")
REGEN_DIR_NAMES = ("results/official/B_Periodic_Cubic_Spline/delivery_20veh",
                   "../results/official/B_Periodic_Cubic_Spline/delivery_20veh")


def _first_existing(names):
    here = Path(__file__).resolve().parents[1]
    for n in names:
        for base in (here, Path.cwd(), here.parent):
            c = (base / n)
            if c.exists():
                return c
    return None


@pytest.fixture(scope="module")
def original_zip():
    path = _first_existing(ORIGINAL_ZIP_NAMES)
    if path is None:
        pytest.skip(f"member B's original delivery not found ({ORIGINAL_ZIP_NAMES})")
    src, origin = B.open_source(path)
    yield src, origin
    src.close()


@pytest.fixture(scope="module")
def regenerated():
    path = _first_existing(REGEN_DIR_NAMES)
    if path is None:
        pytest.skip("B's regenerated 20-vehicle output not found; run "
                    "experiments/run_official_evaluation.py after regenerating it")
    src, origin = B.open_source(path)
    yield src, origin
    src.close()


@pytest.fixture(scope="module")
def source(original_zip):
    """Auto-discovery must still find B's original zip first."""
    src, origin = B.open_source(None)
    try:
        yield src, origin
    finally:
        src.close()


def _make_delivery(tmp_path, *, sample_id, m, curve, meta_overrides=None, name=None,
                   with_sidecar=True, q=None):
    """Write a B-shaped mini delivery: outputs/curves/<sid>_m<m>.{npy,json}."""
    root = tmp_path / "B_Delivery_to_D"
    cur = root / "outputs" / "curves"
    cur.mkdir(parents=True, exist_ok=True)
    fname = name or f"{sample_id}_m{m}.npy"
    arr = np.asarray(curve, dtype=np.float64)
    np.save(cur / fname, arr)
    if with_sidecar:
        meta = {"sample_id": sample_id, "method": "periodic_cubic_spline", "m": m,
                "q": q if q is not None else int(arr.shape[0]),
                "curve_file": fname, "shape": list(arr.shape), "dtype": "float64",
                "coordinate_space": "original_image_pixels", "coordinate_order": ["x", "y"],
                "close_last_to_first": True, "duplicate_endpoint": bool(
                    arr.shape[0] > 1 and np.array_equal(arr[0], arr[-1])),
                "solver": "dense_palu_partial_pivot",
                "validation": {"status": "passed"}}
        meta.update(meta_overrides or {})
        (cur / fname).with_suffix(".json").write_text(json.dumps(meta), encoding="utf-8")
    return root


# --------------------------------------------------------------------------- #
# the real delivery
# --------------------------------------------------------------------------- #
def test_all_fifty_curves_read_into_d_records(original_zip, ds):
    src, origin = original_zip
    entries, info = B.discover(src)
    assert len(entries) == 50, f"expected 50 curves, found {len(entries)}"
    assert info["n_npy"] == info["n_json"] == 50 and info["unpaired"] == []
    recs = [r for r, _ in B.iter_records(src, dataset=ds)]
    assert len(recs) == 50
    assert all(isinstance(r, PredictionRecord) for r in recs)


def test_sample_id_m_and_method_all_match(original_zip, ds):
    src, _ = original_zip
    entries, _ = B.discover(src)
    recs = [r for r, _ in B.iter_records(src, dataset=ds)]
    # filename <-> record
    assert {(e.sample_id, e.m) for e in entries} == {(r.sample_id, r.m) for r in recs}
    # every id resolves to a real sample in A's authoritative dataset. B's ORIGINAL zip
    # predates A's 20-vehicle update, so it must be a subset - never a superset.
    fleet = {s.sample_id for s in ds.samples}
    ids = {r.sample_id for r in recs}
    assert ids <= fleet, f"B references unknown samples: {sorted(ids - fleet)}"
    assert len(ids) == 10 and len(ds.samples) == 20
    assert {r.m for r in recs} == set(ds.ms) == {16, 32, 64, 128, 256}
    # sidecar agreed with the filename (checked inside record_from_entry -> no warnings)
    for r in recs:
        assert r.method == "B_Periodic_Cubic_Spline"
        assert r.status == "ok"
        assert r.q == 4096 == r.curve_xy.shape[0]
    ids_from_names = {B.parse_curve_stem(e.name.rsplit("/", 1)[-1][:-4]) for e in entries}
    assert ("tud_car-pic109-sml", 128) in ids_from_names       # ids contain '_' and '-'


def test_pixel_coordinates_are_not_re_transformed(source, ds):
    """B delivers pixels; the adapter must not invert, clip, round or shift anything."""
    src, _ = source
    for rec, rep in B.iter_records(src, dataset=ds):
        raw = B._load_npy(src, rep["npy"])
        assert rec.coordinate_system == COORD_PIXEL
        # mapping is the identity in pixel space
        assert np.array_equal(resolve_to_pixel(rec.curve_xy, "pixel", ds[rec.sample_id].transform),
                              rec.curve_xy)
        # and the values are exactly B's, bit for bit
        assert rec.curve_xy.tobytes() == np.ascontiguousarray(raw).tobytes()
        assert rep["bitwise_identical"] is True
        assert rep["checks"]["shape"]["ok"] and rep["checks"]["dtype"]["ok"]
        assert rep["checks"]["q"]["ok"] and rep["checks"]["transform_matches_A"]["ok"]


def test_bitwise_identity_report_covers_every_curve(original_zip):
    _, origin = original_zip
    ident = B.verify_bitwise_identity(origin)
    assert ident["n_curves"] == 50
    assert ident["n_identical"] == 50 and ident["mismatching"] == []
    assert all(v["identical"] for v in ident["arrays"].values())
    assert all(v["dtype"] == "float64" and v["shape"] == [4096, 2]
               and v["declared_dtype"] == "float64" for v in ident["arrays"].values())


def test_distance_iou_and_reliability_run_on_every_curve(original_zip, ds):
    src, _ = original_zip
    n_finite = 0
    for rec, _rep in B.iter_records(src, dataset=ds):
        row = rec.evaluate(ds, R=512)
        assert row["metrics_status"] == "ok", row.get("failure_reason")
        assert np.isfinite(row["distance_normalized"]) and 0.0 <= row["iou"] <= 1.0
        assert row["validity_status"] in ("valid", "valid_with_warnings", "invalid")
        assert row["evaluated_in"] == "pixel"
        assert row["R"] == 512 and row["q"] == 4096
        if row["distance_normalized"] > 0:
            n_finite += 1
    assert n_finite == 50


def test_reliability_flags_survive_the_adapter(source, ds):
    """Anomalies must reach D's reliability module untouched (no warning laundering)."""
    src, _ = source
    flagged = []
    for rec, _ in B.iter_records(src, dataset=ds):
        row = rec.evaluate(ds, R=512)
        if row["validity_status"] != "valid":
            flagged.append((rec.sample_id, rec.m, tuple(row["warnings"]),
                            row["out_of_bounds"], row["val_bbox_expansion_px"]))
    assert flagged, "B's delivery is expected to carry some overshoot flags"
    for sid, m, warns, oob, expansion in flagged:
        assert warns and oob is True and expansion > 0.0
    # and the same curve, measured without any adapter, gives the identical verdict
    from curve_validation import validate_curve
    s = ds[flagged[0][0]]
    rec = [r for r, _ in B.iter_records(src, dataset=ds)
           if (r.sample_id, r.m) == (flagged[0][0], flagged[0][1])][0]
    direct = validate_curve(rec.curve_xy, image_shape=s.image_shape,
                            reference_curve=s.contour, D=s.D)
    assert direct.out_of_bounds is True
    assert direct.bbox_expansion_px == pytest.approx(rec.evaluate(ds, R=512)
                                                     ["val_bbox_expansion_px"])


def test_source_is_opened_read_only_and_the_zip_is_unchanged(original_zip):
    _, origin = original_zip
    if not origin.is_file():
        pytest.skip("extracted folder, no archive to checksum")
    import hashlib
    before = hashlib.sha256(origin.read_bytes()).hexdigest()
    src, _ = B.open_source(origin)
    list(B.iter_records(src, dataset=None))
    src.close()
    assert hashlib.sha256(origin.read_bytes()).hexdigest() == before
    assert not list(origin.parent.glob("B_Delivery_to_D*extracted*"))


def test_export_d_format_writes_byte_identical_copies(original_zip, ds, tmp_path):
    _, origin = original_zip
    written = B.export_d_format(origin, tmp_path / "d_layout", dataset=ds,
                                curves_subdir="outputs/curves")
    assert len(written) == 50
    assert all(p.name.endswith(".npy") and p.with_suffix(".json").is_file() for p in written)
    for p in written:                                   # D's own loader accepts them
        rec = PredictionRecord.load(p)
        assert rec.method == "B_Periodic_Cubic_Spline"
    # names follow D's convention: <sample_id>__<method>__m<m>.npy
    assert (tmp_path / "d_layout" /
            "tud_29000-sml__B_Periodic_Cubic_Spline__m16.npy").is_file()


# --------------------------------------------------------------------------- #
# strictness: the adapter maps, it does not relax
# --------------------------------------------------------------------------- #
def _square_curve(n=64):
    t = np.linspace(0, 1, n, endpoint=False)
    return np.column_stack([40 + 30 * np.cos(2 * np.pi * t), 40 + 30 * np.sin(2 * np.pi * t)])


@pytest.mark.parametrize("overrides,err", [
    ({"coordinate_space": "centimetres"}, B.CoordinateSpaceError),
    ({"coordinate_space": None}, B.CoordinateSpaceError),
    ({"coordinate_order": ["y", "x"]}, B.DeliveryError),
    ({"validation": {"status": "maybe"}}, B.StatusError),
    ({"validation": {}}, B.StatusError),
    ({"dtype": "float32"}, B.DeliveryError),          # sidecar lies about dtype
    ({"shape": [1, 2]}, B.DeliveryError),             # sidecar lies about shape
    ({"q": 999}, B.DeliveryError),                    # sidecar lies about q
    ({"m": 64}, B.DeliveryError),                     # sidecar contradicts the filename
    ({"sample_id": "tud_other-sml"}, B.DeliveryError),
    ({"duplicate_endpoint": True}, B.DeliveryError),  # sidecar claims a seam it doesn't have
])
def test_bad_metadata_is_rejected_not_silently_repaired(tmp_path, overrides, err):
    """Mapping is not laundering: a sidecar that disagrees with its own .npy is refused."""
    root = _make_delivery(tmp_path, sample_id="tud_x-sml", m=16, curve=_square_curve(),
                          meta_overrides=overrides)
    src, _ = B.open_source(root)
    entries, _ = B.discover(src)
    with pytest.raises(err):
        B.record_from_entry(src, entries[0])
    src.close()


def test_metadata_mismatch_can_be_downgraded_to_a_warning(tmp_path):
    root = _make_delivery(tmp_path, sample_id="tud_x-sml", m=16, curve=_square_curve(),
                          meta_overrides={"q": 999})
    src, _ = B.open_source(root)
    entries, _ = B.discover(src)
    rec, rep = B.record_from_entry(src, entries[0], strict_metadata=False)
    assert rec.q == 64 == rec.curve_xy.shape[0]          # q always comes from the array
    assert any(w.startswith("q: sidecar") for w in rep["warnings"])
    assert rep["checks"]["q"]["ok"] is False


def test_transform_disagreement_is_a_warning_and_never_a_re_transformation(tmp_path, ds):
    sid = ds.samples[0].sample_id
    xy, _t = ds.samples[0].nodes(16)
    curve = _square_curve() + np.array([xy[0][0], 0.0])   # arbitrary pixel geometry
    root = _make_delivery(tmp_path, sample_id=sid, m=16, curve=curve,
                          meta_overrides={"transform": {"x_c": 1.0, "y_c": 2.0, "D": 3.0}})
    src, _ = B.open_source(root)
    entries, _ = B.discover(src)
    rec, rep = B.record_from_entry(src, entries[0], dataset=ds)
    assert rep["checks"]["transform_matches_A"]["ok"] is False
    assert any("transform" in w for w in rep["warnings"])
    assert rec.curve_xy.tobytes() == np.ascontiguousarray(curve).tobytes()   # untouched
    src.close()


def test_unparseable_coordinate_space_raises_its_own_type(tmp_path):
    root = _make_delivery(tmp_path, sample_id="tud_x-sml", m=16, curve=_square_curve(),
                          meta_overrides={"coordinate_space": "screen_units"})
    src, _ = B.open_source(root)
    entries, _ = B.discover(src)
    with pytest.raises(B.CoordinateSpaceError):
        B.record_from_entry(src, entries[0])


def test_endpoint_duplicate_from_b_is_still_rejected(tmp_path):
    """The adapter must not smuggle a duplicated seam past D's contract."""
    c = np.vstack([_square_curve(), _square_curve()[:1]])
    root = _make_delivery(tmp_path, sample_id="tud_x-sml", m=32, curve=c,
                          meta_overrides={"duplicate_endpoint": True})
    src, _ = B.open_source(root)
    entries, _ = B.discover(src)
    with pytest.raises(ValueError, match="duplicates its endpoint"):
        B.record_from_entry(src, entries[0])


def test_filename_parsing_edge_cases():
    assert B.parse_curve_stem("tud_car-pic109-sml_m128") == ("tud_car-pic109-sml", 128)
    assert B.parse_curve_stem("tud_29000-sml_m16") == ("tud_29000-sml", 16)
    assert B.parse_curve_stem("m_car_m256") == ("m_car", 256)
    assert B.parse_curve_stem("tud_x__B_Periodic_Cubic_Spline__m64") == ("tud_x", 64)
    for bad in ("curve", "tud_x_m", "tud_x_mNaN", "tud_x_m16_extra"):
        with pytest.raises(B.DeliveryError, match="cannot parse sample_id/m"):
            B.parse_curve_stem(bad)


def test_discovery_rejects_unpaired_and_ambiguous_sources(tmp_path):
    root = _make_delivery(tmp_path, sample_id="tud_a-sml", m=16, curve=_square_curve())
    # an orphan sidecar
    (root / "outputs" / "curves" / "tud_ghost-sml_m32.json").write_text("{}")
    src, _ = B.open_source(root)
    entries, info = B.discover(src, require_pairing=False)
    assert len(entries) == 1 and len(info["unpaired"]) == 1
    with pytest.raises(B.DeliveryError, match="unpaired curve/sidecar"):
        B.discover(src)
    src.close()


def test_curve_array_must_be_2d_and_floating(tmp_path):
    root = _make_delivery(tmp_path, sample_id="tud_x-sml", m=16,
                          curve=np.zeros((10, 3), dtype=np.float64))
    src, _ = B.open_source(root)
    entries, _ = B.discover(src)
    with pytest.raises(B.DeliveryError, match=r"expected \(q, 2\) on disk"):
        B.record_from_entry(src, entries[0])
    src.close()
    root2 = _make_delivery(tmp_path / "alt", sample_id="tud_y-sml", m=16,
                           curve=_square_curve())
    npy = next((root2 / "outputs" / "curves").glob("*.npy"))
    np.save(npy, np.zeros((16, 2), dtype=np.int32))
    src2, _ = B.open_source(root2)
    e2, _ = B.discover(src2)
    with pytest.raises(B.DeliveryError, match="int32"):
        B.record_from_entry(src2, e2[0])
    src2.close()


def test_missing_source_is_actionable(tmp_path):
    not_a_zip = tmp_path / "notes.txt"
    not_a_zip.write_text("hello")
    with pytest.raises(B.DeliveryError, match=r"expected a \.zip archive or a directory"):
        B.open_source(not_a_zip)
    with pytest.raises(B.DeliveryError, match="not found"):
        B.open_source(tmp_path / "nowhere.zip")


def test_status_failed_from_b_becomes_na_row(tmp_path, ds):
    c = _square_curve()
    root = _make_delivery(tmp_path, sample_id=ds.samples[0].sample_id, m=16, curve=c,
                          meta_overrides={"validation": {"status": "failed"}})
    src, _ = B.open_source(root)
    entries, _ = B.discover(src)
    rec, _rep = B.record_from_entry(src, entries[0])
    assert rec.status == "failed"
    row = rec.evaluate(ds, R=256)
    assert row["metrics_status"] == "NA" and "producer_status=failed" in row["failure_reason"]


def test_unknown_sample_id_from_b_is_reported(tmp_path):
    c = _square_curve()
    root = _make_delivery(tmp_path, sample_id="tud_not_in_manifest", m=16, curve=c)
    src, _ = B.open_source(root)
    entries, _ = B.discover(src)
    rec, _ = B.record_from_entry(src, entries[0])
    with pytest.raises(KeyError, match="unknown sample_id"):
        rec.evaluate(Dataset())


def test_method_alias_is_overridable_for_renaming(tmp_path):
    """If B prefers a different id, D can rename it at the adapter boundary only."""
    root = _make_delivery(tmp_path, sample_id="tud_x-sml", m=16, curve=_square_curve())
    src, _ = B.open_source(root)
    entries, _ = B.discover(src)
    rec, rep = B.record_from_entry(src, entries[0], method_id="B_MY_NAME")
    assert rec.method == "B_MY_NAME"
    assert "overridden" in rep["mapping"]["method"] or "overridden" in rec.notes


# --------------------------------------------------------------------------- #
# the regenerated 20-vehicle / 100-curve output of B's own script
# --------------------------------------------------------------------------- #
def test_regenerated_directory_is_discovered_without_a_subdir_hint(regenerated, ds):
    """B's --output layout is <root>/curves/, not <root>/outputs/curves/."""
    src, origin = regenerated
    entries, info = B.discover(src)
    assert info["curves_subdir"] == "curves"
    assert len(entries) == 100
    inspection = B.inspect_delivery(origin, dataset=ds)
    assert inspection["n_records_built"] == 100 and inspection["n_errors"] == 0
    assert inspection["complete_grid"] is True
    assert len(inspection["sample_ids"]) == 20
    # B's own verdicts are surfaced, not silently trusted
    vs = inspection["producer_validation_summary"]
    assert vs["case_count"] == 100 and vs["statuses"] == ["passed"]


def test_all_hundred_records_are_pixel_float64_q4096(regenerated, ds):
    src, _ = regenerated
    recs = [r for r, _ in B.iter_records(src, dataset=ds)]
    assert len(recs) == 100
    assert {r.method for r in recs} == {"B_Periodic_Cubic_Spline"}
    assert {r.coordinate_system for r in recs} == {"pixel"}
    assert {r.status for r in recs} == {"ok"}
    assert {r.q for r in recs} == {4096}
    assert all(r.curve_xy.shape == (4096, 2) and r.curve_xy.dtype == np.float64
               for r in recs)
    assert {(r.sample_id, r.m) for r in recs} == {
        (s.sample_id, m) for s in ds.samples for m in ds.ms}


def test_regenerated_curves_do_not_touch_the_original_fifty(original_zip, regenerated):
    """Deterministic regeneration check: the 50 overlapping curves are bit-for-bit equal."""
    _, zorigin = original_zip
    _, rorigin = regenerated
    old = {Path(n).name: n for n in B.open_source(zorigin)[0].names()
           if "/outputs/curves/" in n and n.endswith(".npy")}
    zsrc, _ = B.open_source(zorigin)
    rsrc, _ = B.open_source(rorigin)
    compared = 0
    for e in B.discover(rsrc)[0]:
        name = Path(e.name).name
        if name not in old:
            continue
        a = np.load(io.BytesIO(zsrc.read_bytes(old[name])), allow_pickle=False)
        b = rsrc.read_bytes(e.name)
        assert np.asarray(np.load(io.BytesIO(b), allow_pickle=False)).tobytes() \
            == np.ascontiguousarray(a).tobytes(), name
        # and the geometry-bearing metadata agrees too
        mo = json.loads(zsrc.read_bytes(old[name][:-4] + ".json"))
        mn = json.loads(rsrc.read_bytes(e.sidecar))
        assert {k: mo[k] for k in ("sample_id", "m", "q", "shape", "dtype",
                                   "coordinate_space", "coordinate_order")} == \
               {k: mn[k] for k in ("sample_id", "m", "q", "shape", "dtype",
                                   "coordinate_space", "coordinate_order")}, name
        compared += 1
    assert compared == 50, f"only {compared} of B's original 50 curves were checked"
    zsrc.close(); rsrc.close()


def test_adapter_on_the_20_vehicle_output_is_bitwise_clean(regenerated):
    _, origin = regenerated
    ident = B.verify_bitwise_identity(origin)
    assert ident["n_curves"] == 100 and ident["n_identical"] == 100
    assert ident["mismatching"] == []


def test_evaluation_covers_100_settings(regenerated, ds):
    src, _ = regenerated
    n_ok = 0
    for rec, _rep in B.iter_records(src, dataset=ds):
        row = rec.evaluate(ds, R=512)
        assert row["metrics_status"] == "ok"
        assert np.isfinite(row["distance_normalized"]) and 0.0 < row["iou"] < 1.0
        n_ok += 1
    assert n_ok == 100


def test_explicit_curves_subdir_overrides_discovery(regenerated):
    src, _ = regenerated
    entries, info = B.discover(src, curves_subdir="curves")
    assert len(entries) == 100 and info["curves_subdir"] == "curves"
    with pytest.raises(B.DeliveryError, match=r"no 'does_not_exist' folder holding"):
        B.discover(src, curves_subdir="does_not_exist")


def test_ambiguous_source_is_refused(tmp_path):
    for sub in ("one", "two"):
        root = _make_delivery(tmp_path / sub, sample_id="tud_x-sml", m=16,
                              curve=_square_curve())
        assert root.is_dir()
    src, _ = B.open_source(tmp_path)
    with pytest.raises(B.DeliveryError, match="ambiguous delivery"):
        B.discover(src)
    src.close()


# --------------------------------------------------------------------------- #
# the group comparison must refuse to run without member E
# --------------------------------------------------------------------------- #
def test_method_comparison_refuses_to_invent_a_missing_method(tmp_path):
    import run_method_comparison as C
    b_dir = tmp_path / "official" / "B_Periodic_Cubic_Spline"
    b_dir.mkdir(parents=True)
    pd.DataFrame({"sample_id": ["tud_x"], "method": ["B_Periodic_Cubic_Spline"], "m": [16],
                  "q": [4096], "R": [2048], "distance_normalized": [0.001],
                  "distance_px": [0.2], "iou": [0.99], "max_deviation_px": [1.0],
                  "validity_status": ["valid"], "metrics_status": ["ok"]}).to_csv(
        b_dir / "official_raw.csv", index=False)
    rc = C.main(["--root", str(tmp_path / "official"),
                 "--methods", "B_Periodic_Cubic_Spline,E_Periodic_Linear",
                 "--figures-dir", str(tmp_path / "figs"),
                 "--report", str(tmp_path / "rep.md")])
    assert rc == 2                                     # explicit refusal, not a fake run
    assert not (tmp_path / "official" / "comparison").exists()


def test_method_comparison_runs_when_both_methods_exist(tmp_path):
    import run_method_comparison as C
    root = tmp_path / "official"
    for method in ("B_Periodic_Cubic_Spline", "E_Periodic_Linear"):
        d = root / method
        d.mkdir(parents=True)
        rows = [{"sample_id": f"tud_{i}-sml", "method": method, "m": m, "q": 4096, "R": 2048,
                 "distance_normalized": 0.002 + (0.0004 if method.startswith("E") else 0) + i * 1e-5,
                 "distance_px": 0.5, "iou": 0.98 - (0.002 if method.startswith("E") else 0),
                 "max_deviation_px": 2.0, "validity_status": "valid",
                 "metrics_status": "ok"}
                for i in range(3) for m in (16, 32)]
        pd.DataFrame(rows).to_csv(d / "official_raw.csv", index=False)
        (d / "run_metadata.json").write_text(json.dumps({"R": 2048, "q_observed": [4096]}))
    rc = C.main(["--root", str(root),
                 "--methods", "B_Periodic_Cubic_Spline,E_Periodic_Linear",
                 "--figures-dir", str(tmp_path / "figs"),
                 "--report", str(tmp_path / "rep.md")])
    assert rc == 0
    out = root / "comparison"
    for f in ("method_comparison_paired.csv", "method_comparison_raw.csv",
              "method_comparison_per_vehicle.csv", "method_comparison_summary.csv",
              "method_comparison_stats.json"):
        assert (out / f).is_file(), f
    stats = json.loads((out / "method_comparison_stats.json").read_text())
    assert stats["n_vehicles"] == 3 and stats["n_paired_cells"] == 6
    assert stats["n_method_settings"] == 12 and stats["n_densities"] == 2
    assert stats["n_vehicle_B_Periodic_Cubic_Spline_better_on_distance"] == 3
    assert stats["n_vehicle_E_Periodic_Linear_better_on_distance"] == 0
    assert stats["q_R_identical_across_methods"] is True
    assert (tmp_path / "rep.md").is_file()
