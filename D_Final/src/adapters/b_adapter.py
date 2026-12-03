"""Adapter for member B's delivery (``B_Delivery_to_D.zip`` or its extracted folder).

B ships, per reconstruction:

    outputs/curves/<sample_id>_m<m>.npy     (4096, 2) float64, (x, y), ORIGINAL IMAGE PIXELS
    outputs/curves/<sample_id>_m<m>.json    rich sidecar (method, coordinate_space,
                                            transform, validation{status,...}, ...)

which is NOT module D's exchange format (``<sample_id>__<method>__m<m>.npy`` + a sidecar
with D's exact field names). This adapter closes that gap **without asking B to change
anything and without re-running B's solver**:

* it reads the archive read-only (a ``.zip`` is never extracted, a directory is never
  written to), so B's delivered bytes are untouched;
* it parses ``sample_id`` and ``m`` out of B's filename and cross-checks them against the
  sidecar;
* it maps B's vocabulary onto D's (``method``, ``coordinate_space``,
  ``validation.status``, ``duplicate_endpoint``);
* it completes or verifies ``shape`` / ``dtype`` / ``q`` from the actual ``.npy``;
* it hands a :class:`~integration.PredictionRecord` to D, whose strict contract checks run
  unchanged — nothing here relaxes them, a record that cannot satisfy D's contract is
  reported as an error instead of being bent into shape;
* it copies the array *by value, unmodified*: the same float64 buffer, no coordinate
  transform, no clipping, no rounding, no endpoint surgery. ``verify_bitwise_identity()``
  and the adapter's own tests assert that.

B's own code (``src/periodic_spline.py``, ``tests/verify_b_core.py``, ``experiments/…``) is
deliberately never imported or executed: D only consumes the delivered curves.

Security note: only ``.npy`` (``allow_pickle=False``) and ``.json`` are read.
"""
from __future__ import annotations

import io
import json
import re
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

try:                                    # package-style import (D_module/src on the path)
    from ..pipeline import COORD_NORMALIZED, COORD_PIXEL
except ImportError:                     # flat import (src/ itself on sys.path)
    from pipeline import COORD_NORMALIZED, COORD_PIXEL

__all__ = ["B_SOURCE_DEFAULTS", "CoordinateSpaceError", "DeliveryError", "StatusError",
           "CurveEntry", "inspect_delivery", "iter_records", "load_b_predictions",
           "open_source", "parse_curve_stem", "record_from_entry",
           "verify_bitwise_identity", "export_d_format", "to_prediction_record"]

# --------------------------------------------------------------------------- #
# B's vocabulary -> D's vocabulary
# --------------------------------------------------------------------------- #:
#: closed synonym maps. Anything not listed is an ERROR, never a guess: a wrong
#: coordinate space would silently corrupt every metric.
COORDINATE_SPACE_MAP = {
    "pixel": COORD_PIXEL,
    "pix": COORD_PIXEL,
    "image": COORD_PIXEL,
    "image_pixels": COORD_PIXEL,
    "original_image_pixels": COORD_PIXEL,
    "original_image_pixel": COORD_PIXEL,
    "pixels": COORD_PIXEL,
    "normalized": COORD_NORMALIZED,
    "norm": COORD_NORMALIZED,
    "normalised": COORD_NORMALIZED,
    "unit_normalised": COORD_NORMALIZED,
}

STATUS_MAP = {"passed": "ok", "pass": "ok", "ok": "ok", "true": "ok",
              "failed": "failed", "fail": "failed", "error": "failed",
              "false": "failed"}

#: B's algorithm name -> D's official method identifier (rename only; the original string
#: is preserved in the record's notes).
METHOD_MAP = {"periodic_cubic_spline": "B_Periodic_Cubic_Spline"}

#: default identifier when B's sidecar names an unmapped method
FALLBACK_METHOD_ID = "B_Periodic_Cubic_Spline"

ACCEPTED_DTYPES = ("float64", "float32")

#: where B puts the curves, tried in order. B's original delivery uses
#: ``outputs/curves/``; re-running B's own ``experiments/reconstruct_for_d.py`` (whose
#: ``--output`` default is ``reproduced/``) writes ``curves/`` instead.
CURVES_SUBDIR_CANDIDATES = ("outputs/curves", "curves")
DEFAULT_CURVES_SUBDIR = CURVES_SUBDIR_CANDIDATES[0]
DEFAULT_ROOT_PREFIX = "B_Delivery_to_D"

#: candidate locations of the delivered archive/folder, searched in order
B_SOURCE_DEFAULTS = (
    "archive/fixtures/B_Delivery_to_D_predictions_only.zip", # historical tests only; final CLI uses explicit local predictions
    "B_Delivery_to_D.zip",                  # inside D_module/
    "../B_Delivery_to_D.zip",               # project root next to D_module/
    "B_Delivery_to_D",                      # already-extracted folder
    "../B_Delivery_to_D",
    # regenerated for the 20-vehicle dataset by B's own script:
    "results/official/B_Periodic_Cubic_Spline/delivery_20veh",
    "../B20_output",
)


class DeliveryError(ValueError):
    """The delivery is malformed, incomplete or ambiguous."""


class CoordinateSpaceError(DeliveryError):
    """B's declared coordinate space cannot be mapped onto D's enumeration."""


class StatusError(DeliveryError):
    """B's declared validation status cannot be mapped onto D's enumeration."""


# --------------------------------------------------------------------------- #
# read-only source: a zip archive or a directory
# --------------------------------------------------------------------------- #
class _Source:
    """Uniform read-only view over a directory or a zip archive."""

    kind = "unknown"

    def names(self) -> list[str]:
        raise NotImplementedError

    def read_bytes(self, name: str) -> bytes:
        raise NotImplementedError

    def exists(self, name: str) -> bool:
        return name in set(self.names())

    def close(self) -> None:
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False


class _DirSource(_Source):
    kind = "directory"

    def __init__(self, root: Path):
        self.root = Path(root)
        if not self.root.is_dir():
            raise DeliveryError(f"{self.root} is not a directory")

    def names(self) -> list[str]:
        return sorted(p.relative_to(self.root).as_posix() for p in self.root.rglob("*")
                      if p.is_file())

    def read_bytes(self, name: str) -> bytes:
        p = (self.root / name).resolve()
        if not str(p).startswith(str(self.root.resolve())):
            raise DeliveryError(f"{name}: path escapes the delivery root")
        return p.read_bytes()


class _ZipSource(_Source):
    kind = "zip"

    def __init__(self, path: Path):
        self.path = Path(path)
        try:
            self._z = zipfile.ZipFile(self.path)
        except (zipfile.BadZipFile, OSError) as exc:
            raise DeliveryError(f"{self.path}: cannot open as a zip archive: {exc}") from exc

    def names(self) -> list[str]:
        return sorted(i.filename for i in self._z.infolist()
                      if not i.filename.endswith("/") and i.file_size > 0)

    def read_bytes(self, name: str) -> bytes:
        if self._z.getinfo(name).file_size > 64 * 2**20:
            raise DeliveryError(f"{name}: refusing to read a >64 MiB member into memory")
        return self._z.read(name)

    def close(self) -> None:
        self._z.close()


def _as_source(x) -> tuple[_Source, Path, bool]:
    """Accept a path, a zip, a folder, or an already-opened source. Returns (src, origin, owned)."""
    if isinstance(x, _Source):
        return x, Path(getattr(x, "path", getattr(x, "root", "."))), False
    src, origin = open_source(x)
    return src, origin, True


def open_source(source: str | Path | None = None) -> tuple[_Source, Path]:
    """Open B's delivery read-only. Returns (source, resolved_origin_path)."""
    if source is None:
        here = Path(__file__).resolve()
        d_module = here.parents[1]                    # .../D_module
        base = Path.cwd()
        tried = []
        for rel in B_SOURCE_DEFAULTS:
            for root in (d_module, base, d_module.parent):
                cand = (root / rel)
                tried.append(str(cand))
                if cand.exists():
                    source = cand
                    break
            else:
                continue
            break
        else:
            raise DeliveryError(
                "could not find member B's delivery. Looked for "
                + ", ".join(B_SOURCE_DEFAULTS) + " near " + str(d_module)
                + " and " + str(base) + ". Pass --source /path/to/B_Delivery_to_D.zip.")
    path = Path(source).expanduser()
    if not path.exists():
        raise DeliveryError(f"B delivery not found: {path}")
    if path.is_file() and zipfile.is_zipfile(path):
        return _ZipSource(path), path.resolve()
    if path.is_dir():
        return _DirSource(path), path.resolve()
    raise DeliveryError(f"{path}: expected a .zip archive or a directory")


def _curve_members(names: list[str], curves_subdir: str | None,
                   source_kind: str) -> tuple[str, str, list[str]]:
    """Locate B's curve folder. Returns (root_prefix, curves_subdir, [member paths]).

    Handles every layout seen so far, and never returns an empty member list silently:

    * ``<B_Delivery_to_D>/outputs/curves/*.{npy,json}``   (B's original zip),
    * ``<any root>/curves/*.{npy,json}``                  (B's ``--output`` layout),
    * ``<dir>/{x}.npy`` paired with ``<dir>/{x}.json``    (flat fallback).

    A's reference folders (``nodes``, ``contours``, ``masks_ext``) are never candidates, and a
    copy of ``A_Delivery`` embedded in a teammate package is refused.
    """
    wanted = ((curves_subdir,) if curves_subdir else CURVES_SUBDIR_CANDIDATES)
    for sub in wanted:
        marker = sub + "/"
        groups: dict[str, list[str]] = {}
        for n in names:
            if not n.endswith((".npy", ".json")):
                continue
            i = n.find(marker)
            if i >= 0:
                groups.setdefault(n[:i], []).append(n)
        if len(groups) > 1:
            raise DeliveryError(
                "ambiguous delivery: several candidates hold a '%s' folder: %s. Point "
                "--source at one member-B output." % (sub, sorted(groups)))
        if groups:
            prefix = next(iter(groups))
            members = sorted(groups[prefix])
            if any(m.endswith(".npy") for m in members):
                return prefix, sub, members
    if curves_subdir:
        # the caller named a folder, so honour it instead of quietly guessing another one
        raise DeliveryError(
            f"no '{curves_subdir}' folder holding .npy files inside the {source_kind}. "
            f"Found: {sorted({n.rsplit('/', 1)[0] for n in names if n.endswith('.npy')})[:8]}"
            " ... (pass --curves-subdir with one of these, or omit it to auto-detect)")
    # flat fallback: the directory that pairs .npy with .json
    by_dir: dict[str, list[str]] = {}
    for n in names:
        if not n.endswith(".npy"):
            continue
        d = (n.rsplit("/", 1)[0] if "/" in n else "")
        if any(f"/{bad}/" in f"/{n}" for bad in ("nodes", "contours", "masks_ext")):
            continue
        by_dir.setdefault(d, []).append(n)
    paired = {d: f for d, f in by_dir.items()
              if any(x.endswith(".json") and (x.rsplit("/", 1)[0] if "/" in x else "") == d for x in names)}
    if len(paired) > 1:
        raise DeliveryError(
            "ambiguous delivery: several folders hold .npy+.json pairs: %s. Pass "
            "--curves-subdir to pick one." % sorted(paired))
    if not paired:
        raise DeliveryError(
            f"no curve folder ('{'/'.join(CURVES_SUBDIR_CANDIDATES)}' or a folder pairing "
            f".npy with .json) inside the {source_kind}. Expected B's layout: "
            "<root>/outputs/curves/<sample_id>_m<m>.npy + .json")
    d = next(iter(paired))
    prefix = d.rsplit("/", 1)[0] if "/" in d else ""
    sub = d.rsplit("/", 1)[-1]
    members = sorted(n for n in names if (n.rsplit("/", 1)[0] if "/" in n else "") == d
                     and n.endswith((".npy", ".json")))
    return prefix, sub, members


# --------------------------------------------------------------------------- #
# filename parsing
# --------------------------------------------------------------------------- #
_B_STEM = re.compile(r"^(?P<sample_id>.+?)_m(?P<m>\d+)$")
_D_STEM = re.compile(r"^(?P<sample_id>.+)__(?P<method>.+)__m(?P<m>\d+)$")


def parse_curve_stem(stem: str) -> tuple[str, int]:
    """Recover ``(sample_id, m)`` from a curve filename stem.

    Handles B's ``tud_car-pic109-sml_m128`` (sample ids contain underscores and hyphens, so
    the ``_m<digits>`` suffix is matched at the END and the id is taken greedily) and D's own
    ``<sample_id>__<method>__m<m>`` form.
    """
    m = _D_STEM.match(stem)
    if m:
        return m.group("sample_id"), int(m.group("m"))
    m = _B_STEM.match(stem)
    if m:
        return m.group("sample_id"), int(m.group("m"))
    raise DeliveryError(
        f"cannot parse sample_id/m from '{stem}'. Expected B's '<sample_id>_m<m>' "
        "(sample id may contain '_' and '-') or D's '<sample_id>__<method>__m<m>'.")


# --------------------------------------------------------------------------- #
# discovery
# --------------------------------------------------------------------------- #
@dataclass
class CurveEntry:
    """One delivered reconstruction: the ``.npy`` member plus its sidecar member."""
    name: str                       # relative path of the .npy inside the source
    sidecar: str                    # relative path of the .json
    sample_id: str                  # parsed from the filename
    m: int                          # parsed from the filename
    meta: dict = field(default_factory=dict, repr=False)

    @property
    def label(self) -> str:
        return f"{self.sample_id} m={self.m}"


def discover(source: _Source, curves_subdir: str | None = None,
             require_pairing: bool = True) -> tuple[list[CurveEntry], dict]:
    """List every ``*.npy`` plus its sidecar under B's curve folder, sorted by id/density."""
    names = source.names()
    prefix, sub, members = _curve_members(names, curves_subdir, source.kind)
    npys = sorted(n for n in members if n.endswith(".npy"))
    jsons = {n[:-5]: n for n in members if n.endswith(".json")}
    npy_stems = {n[:-4] for n in npys}
    orphans = sorted(jsons[k] for k in set(jsons) - npy_stems)
    entries: list[CurveEntry] = []
    for n in npys:
        side = jsons.get(n[:-4])
        if side is None:
            orphans.append(n + "  (curve without sidecar)")
            if require_pairing:
                raise DeliveryError(f"{n}: no sidecar .json next to the curve")
            continue
        stem = n.rsplit("/", 1)[-1][:-4]
        sid, m = parse_curve_stem(stem)
        entries.append(CurveEntry(name=n, sidecar=side, sample_id=sid, m=m))
    if require_pairing and orphans:
        raise DeliveryError(f"unpaired curve/sidecar members: {orphans}")
    entries.sort(key=lambda e: (e.sample_id, e.m))
    return entries, {"prefix": prefix, "curves_subdir": sub, "n_npy": len(npys),
                     "n_json": len(jsons), "unpaired": orphans}


def _load_npy(source: _Source, name: str) -> np.ndarray:
    arr = np.load(io.BytesIO(source.read_bytes(name)), allow_pickle=False)
    return arr


def _load_json(source: _Source, name: str) -> dict:
    meta = json.loads(source.read_bytes(name).decode("utf-8"))
    if not isinstance(meta, dict):
        raise DeliveryError(f"{name}: sidecar must be a JSON object")
    return meta


# --------------------------------------------------------------------------- #
# mapping
# --------------------------------------------------------------------------- #
def map_coordinate_space(raw) -> tuple[str, dict]:
    """B's ``coordinate_space`` (+ ``coordinate_order``) -> D's ``coordinate_system``."""
    if raw is None:
        raise CoordinateSpaceError(
            "sidecar declares no coordinate_space. D will not guess whether a curve is in "
            "pixels or normalised units.")
    key = str(raw).strip().lower().replace("-", "_").replace(" ", "_")
    if key not in COORDINATE_SPACE_MAP:
        raise CoordinateSpaceError(
            f"unknown coordinate_space {raw!r}. Known: "
            f"{sorted(COORDINATE_SPACE_MAP)}. (No guessing: the space decides whether the "
            "curve is inverted through transform.json.)")
    order = ["x", "y"]
    rep = {"declared": str(raw), "mapped_to": COORDINATE_SPACE_MAP[key]}
    return COORDINATE_SPACE_MAP[key], rep


def _check_order(meta: dict) -> None:
    order = meta.get("coordinate_order")
    if order is not None and [str(o).strip().lower() for o in order] != ["x", "y"]:
        raise DeliveryError(f"coordinate_order {order} is not (x, y); D would read the "
                            "columns transposed and silently swap the axes.")


def map_status(raw) -> str:
    if raw is None:
        raise StatusError("sidecar declares no validation.status")
    key = str(raw).strip().lower()
    if key not in STATUS_MAP:
        raise StatusError(f"unknown validation.status {raw!r}. Known: {sorted(STATUS_MAP)}")
    return STATUS_MAP[key]


def map_method(raw) -> tuple[str, str]:
    """-> (D method id, note). Unknown names keep B's string, prefixed, so nothing is lost."""
    s = str(raw or "").strip()
    if s in METHOD_MAP:
        return METHOD_MAP[s], f"B method '{s}' -> D id '{METHOD_MAP[s]}'"
    if not s:
        return FALLBACK_METHOD_ID, f"B method missing; used D default '{FALLBACK_METHOD_ID}'"
    return s, f"B method '{s}' kept verbatim (no D alias registered)"


def record_from_entry(source: _Source, entry: CurveEntry, *,
                      method_id: str | None = None, dataset=None,
                      strict_metadata: bool = True) -> tuple["PredictionRecord", dict]:
    """Build a D ``PredictionRecord`` from one of B's curve files.

    Geometry is passed through unmodified; ``shape``/``dtype``/``q`` are taken from the
    actual array and cross-checked against B's sidecar; the transform block is compared with
    A's authoritative ``transform.json`` when a dataset is supplied (a difference is
    reported, never corrected by re-transforming the curve).
    """
    from integration import PredictionRecord            # late import: avoids a cycle

    arr = _load_npy(source, entry.name)
    meta = _load_json(source, entry.sidecar)
    report = {"label": entry.label, "npy": entry.name, "sidecar": entry.sidecar,
              "checks": {}, "warnings": []}

    if arr.ndim != 2 or arr.shape[1] != 2:
        raise DeliveryError(f"{entry.name}: expected (q, 2) on disk, got shape {arr.shape}")
    if str(arr.dtype) not in ACCEPTED_DTYPES:
        raise DeliveryError(f"{entry.name}: dtype {arr.dtype} is not one of "
                            f"{ACCEPTED_DTYPES}; D would have to convert values.")
    q = int(arr.shape[0])
    _check_order(meta)

    # --- field mapping ------------------------------------------------------ #
    cs, cs_report = map_coordinate_space(meta.get("coordinate_space"))
    status = map_status((meta.get("validation") or {}).get("status")
                        if isinstance(meta.get("validation"), dict)
                        else meta.get("status"))
    mid, mid_note = map_method(meta.get("method"))
    if method_id:
        mid, mid_note = method_id, f"overridden to '{method_id}' (B said {meta.get('method')!r})"

    # --- metadata completion / cross-check ---------------------------------- #
    def _cross(field, declared, actual, *, hard=True):
        """Compare a sidecar claim with the delivered bytes.

        Structure/metadata disagreements (shape, dtype, q, sample_id, m) are hard errors:
        D must not evaluate something whose description does not match its content. A
        provenance disagreement (B's copy of the transform block) is a warning only, since
        it does not change how the geometry is read.
        """
        ok = (declared is None) or (declared == actual)
        report["checks"][field] = {"declared": declared, "actual": actual, "ok": bool(ok)}
        if not ok:
            msg = (f"{field}: sidecar says {declared!r} but the delivered .npy has "
                   f"{actual!r}")
            if hard and strict_metadata:
                raise DeliveryError(msg)
            report["warnings"].append(msg)
        return bool(ok)

    _cross("shape", meta.get("shape"), list(arr.shape))
    _cross("dtype", meta.get("dtype"), str(arr.dtype))
    _cross("q", meta.get("q"), q)
    _cross("m", meta.get("m"), entry.m)
    _cross("sample_id", meta.get("sample_id"), entry.sample_id)
    dup_actual = bool(q > 1 and np.array_equal(arr[0], arr[-1]))
    _cross("duplicate_endpoint", meta.get("duplicate_endpoint"), dup_actual)
    # declared file name is cosmetic, but a mismatch is worth surfacing
    _cross("curve_file", meta.get("curve_file"), entry.name.rsplit("/", 1)[-1], hard=False)

    # --- transform provenance (never used to move the geometry) -------------- #
    if dataset is not None and entry.sample_id in getattr(dataset, "by_id", {}):
        a_tf = dataset[entry.sample_id].transform
        b_tf = meta.get("transform") or {}
        keys = [k for k in ("x_c", "y_c", "D", "width", "height")
                if k in b_tf and k in a_tf]
        agree = bool(keys) and all(abs(float(b_tf[k]) - float(a_tf[k])) < 1e-9 for k in keys)
        report["checks"]["transform_matches_A"] = {
            "ok": agree, "compared_keys": keys,
            "B": {k: b_tf.get(k) for k in keys}, "A": {k: a_tf.get(k) for k in keys}}
        if not agree:
            report["warnings"].append(
                f"sidecar transform {report['checks']['transform_matches_A']['B']} differs "
                "from A's reference_v2 transform.json; the curve is still taken exactly as "
                "delivered in pixel coordinates (module D does not re-transform it)")

    notes = "; ".join(filter(None, [
        f"adapted from member B delivery ({source.kind}: "
        f"{getattr(source, 'path', getattr(source, 'root', ''))})",
        f"curve file {entry.name}",
        f"solver {meta.get('solver')}",
        mid_note,
        f"declared coordinate_space '{cs_report['declared']}'",
        f"B validation.status "
        f"'{(meta.get('validation') or {}).get('status') if isinstance(meta.get('validation'), dict) else meta.get('status')}'",
        "query grid " + json.dumps(meta.get("query_grid"), sort_keys=True)
        if meta.get("query_grid") else "",
        "close_last_to_first=" + str(meta.get("close_last_to_first")),
    ]))

    # values pass through untouched: for float64 np.asarray is a no-op view, for float32 it
    # is a lossless upcast that is recorded in notes.
    curve = np.asarray(arr, dtype=np.float64)
    if str(arr.dtype) != "float64":
        notes += "; dtype upcast float32 -> float64 (values unchanged)"
    if meta.get("m") is None:
        report["warnings"].append("sidecar has no 'm'; taken from the filename")

    rec = PredictionRecord(sample_id=entry.sample_id, method=mid, m=entry.m,
                           curve_xy=curve, q=q, coordinate_system=cs, status=status,
                           notes=notes)
    report["mapping"] = {"method": mid, "coordinate_system": cs, "status": status,
                         "q": q, "m": entry.m, "sample_id": entry.sample_id}
    report["bitwise_identical"] = bool(np.array_equal(curve, arr)
                                       and curve.tobytes() == arr.tobytes())
    return rec, report


def iter_records(source_path: str | Path | None = None, *, dataset=None,
                 curves_subdir: str | None = None,
                 method_id: str | None = None, strict: bool = True,
                 source: _Source | None = None):
    """Yield ``(PredictionRecord, report)`` for every curve in B's delivery.

    With ``strict=True`` the first malformed record raises; otherwise failures are yielded
    as ``(None, {"error": ...})`` so an inspection run can list them all.
    """
    src, _origin, owned = (source, None, False) if source is not None else _as_source(source_path)
    try:
        entries, _info = discover(src, curves_subdir)
        for e in entries:
            try:
                yield record_from_entry(src, e, method_id=method_id, dataset=dataset)
            except Exception as exc:
                if strict:
                    raise DeliveryError(f"{e.name}: {type(exc).__name__}: {exc}") from exc
                yield None, {"label": e.label, "npy": e.name,
                             "error": f"{type(exc).__name__}: {exc}"}
    finally:
        if owned:
            src.close()


def load_b_predictions(source_path: str | Path | None = None, *, dataset=None,
                       curves_subdir: str | None = None,
                       method_id: str | None = None) -> list:
    """All of B's curves as D records (50 for the current delivery)."""
    recs = [r for r, _ in iter_records(source_path, dataset=dataset,
                                       curves_subdir=curves_subdir, method_id=method_id,
                                       strict=True)]
    return recs


# --------------------------------------------------------------------------- #
# verification helpers
# --------------------------------------------------------------------------- #
def verify_bitwise_identity(source_path: str | Path | None = None, *,
                            curves_subdir: str | None = None) -> dict:
    """Prove the adapter does not alter coordinates: raw file bytes vs adapted array."""
    src, origin, owned = _as_source(source_path)
    try:
        entries, _ = discover(src, curves_subdir)
        bad, hashes = [], {}
        for e in entries:
            raw = _load_npy(src, e.name)
            meta = _load_json(src, e.sidecar)
            adapted = np.asarray(raw, dtype=np.float64)
            same = adapted.tobytes() == np.ascontiguousarray(raw).tobytes()
            if not same:
                bad.append(e.name)
            import hashlib
            hashes[e.name.rsplit("/", 1)[-1]] = {
                "sha256": hashlib.sha256(np.ascontiguousarray(raw).tobytes()).hexdigest(),
                "dtype": str(raw.dtype), "shape": list(raw.shape),
                "declared_dtype": meta.get("dtype"), "declared_shape": meta.get("shape"),
                "identical": bool(same)}
        return {"source": str(origin), "kind": src.kind, "n_curves": len(entries),
                "n_identical": len(entries) - len(bad), "mismatching": bad,
                "arrays": hashes}
    finally:
        if owned:
            src.close()


def inspect_delivery(source_path: str | Path | None = None, *, dataset=None,
                     curves_subdir: str | None = None,
                     method_map: dict | None = None) -> dict:
    """Read-only health report of B's delivery, in D's terms (counts + cross-checks)."""
    src, origin, owned = _as_source(source_path)
    try:
        entries, info = discover(src, curves_subdir, require_pairing=False)
        seen = {"methods": {}, "coordinate_spaces": {}, "statuses": {}, "dtypes": {},
                "shapes": {}, "q": {}, "orders": {}, "solver": {}}
        warnings, errors = [], []
        for e in entries:
            try:
                rec, rep = record_from_entry(src, e, dataset=dataset)
            except Exception as exc:
                errors.append({"file": e.name, "error": f"{type(exc).__name__}: {exc}"})
                continue
            seen["methods"][rec.method] = seen["methods"].get(rec.method, 0) + 1
            seen["coordinate_spaces"][rec.coordinate_system] = \
                seen["coordinate_spaces"].get(rec.coordinate_system, 0) + 1
            seen["statuses"][rec.status] = seen["statuses"].get(rec.status, 0) + 1
            meta = _load_json(src, e.sidecar)
            arr = _load_npy(src, e.name)
            seen["dtypes"][str(arr.dtype)] = seen["dtypes"].get(str(arr.dtype), 0) + 1
            key = tuple(arr.shape)
            seen["shapes"][str(key)] = seen["shapes"].get(str(key), 0) + 1
            seen["q"][int(arr.shape[0])] = seen["q"].get(int(arr.shape[0]), 0) + 1
            seen["orders"][str(meta.get("coordinate_order"))] = \
                seen["orders"].get(str(meta.get("coordinate_order")), 0) + 1
            seen["solver"][str(meta.get("solver"))] = seen["solver"].get(str(meta.get("solver")), 0) + 1
            warnings += [f"{e.label}: {w}" for w in rep["warnings"]]
        ids = sorted({e.sample_id for e in entries})
        ms = sorted({e.m for e in entries})
        grid = {(e.sample_id, e.m) for e in entries}
        missing = []
        if dataset is not None:
            for s in dataset.samples:
                for m in dataset.ms:
                    if (s.sample_id, m) not in grid:
                        missing.append(f"{s.sample_id}/m{m}")
            unknown_ids = [i for i in ids if i not in dataset.by_id]
        else:
            unknown_ids = []
        counts = {}
        for e in entries:
            counts[(e.sample_id, e.m)] = counts.get((e.sample_id, e.m), 0) + 1
        duplicated = sorted(str(k) for k, v in counts.items() if v > 1)
        return {
            "source": str(origin), "source_kind": src.kind,
            "curves_subdir": info["curves_subdir"], "prefix": info["prefix"],
            "n_npy_members": info["n_npy"], "n_json_members": info["n_json"],
            "n_unpaired": len(info["unpaired"]), "unpaired": info["unpaired"],
            "n_records_built": len(entries) - len(errors),
            "n_errors": len(errors), "errors": errors,
            "n_warnings": len(warnings), "warnings": warnings,
            "vocabulary_observed": {k: v for k, v in seen.items()},
            "sample_ids": ids, "m_values": ms,
            "n_samples": len(ids), "n_settings": len(entries),
            "complete_grid": (not missing) if dataset is not None else None,
            "missing_settings": missing,
            "unknown_sample_ids": unknown_ids, "duplicated_settings": duplicated,
            "producer_validation_summary": _producer_summary(src, info["prefix"],
                                                             info["curves_subdir"]),
        }
    finally:
        src.close()


def _producer_summary(src: _Source, prefix: str, curves_subdir: str) -> dict | None:
    """B writes validation_summary.json next to its curves; surface its own verdicts."""
    cand = [f"{prefix}/validation_summary.json" if prefix else "validation_summary.json",
            f"{prefix}/outputs/validation_summary.json" if prefix
            else "outputs/validation_summary.json"]
    for name in cand:
        if name in set(src.names()):
            try:
                vs = json.loads(src.read_bytes(name).decode("utf-8"))
            except Exception as exc:                       # never fail on provenance
                return {"path": name, "error": f"{type(exc).__name__}: {exc}"}
            cases = vs.get("cases", [])
            return {"path": name, "sample_count": vs.get("sample_count"),
                    "case_count": vs.get("case_count"), "query_count": vs.get("query_count"),
                    "node_counts": vs.get("node_counts"),
                    "n_cases": len(cases),
                    "statuses": sorted({c.get("validation", {}).get("status",
                                                                    "unknown")
                                        if isinstance(c.get("validation"), dict)
                                        else c.get("status", "unknown") for c in cases}),
                    "producer_python": vs.get("python_version"),
                    "producer_numpy": vs.get("numpy_version")}
    return None


def export_d_format(source_path: str | Path | None = None, out_dir: str | Path = None,
                    *, dataset=None, overwrite: bool = False,
                    curves_subdir: str | None = None) -> list:
    """Optionally re-emit B's curves in D's own exchange layout (B's files untouched).

    Writes ``<out>/<sample_id>__<method>__m<m>.npy`` + sidecar so D's generic
    ``evaluate_predictions()`` works on B's data too. The written array is verified
    byte-identical to what was read.
    """
    if out_dir is None:
        raise ValueError("out_dir is required")
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for rec, rep in iter_records(source_path, dataset=dataset, strict=True,
                                 curves_subdir=curves_subdir):
        npy, side = rec.save(out)
        if not overwrite and npy.exists() and npy.stat().st_size == 0:
            raise DeliveryError(f"{npy}: empty and overwrite=False")
        back = np.load(npy, allow_pickle=False)
        if back.tobytes() != rec.curve_xy.tobytes():
            raise DeliveryError(f"{npy}: exported bytes differ from B's delivered bytes")
        written.append(npy)
    return written
