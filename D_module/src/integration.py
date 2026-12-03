"""Interface through which the group's OFFICIAL reconstructions are plugged into module D.

Expected official methods (identifiers are proposals, to be confirmed with each member):

* ``B_Periodic_Cubic_Spline`` — member B's self-implemented periodic cubic spline solver
  (its LU-based core; module D neither implements nor benchmarks it);
* ``E_Periodic_Linear`` — member E's periodic piecewise linear baseline (member E also owns
  the computational-cost analysis and integration/reproducibility).

Module D's own ``D_LIN_Periodic_Linear`` and ``TEMP_SciPy_Periodic_Spline`` are stand-ins that
exercise this interface only; they are not the group's baseline or spline and must not be
reported as such once B's and E's implementations exist.

Contract
--------
A reconstruction method is any callable

    fn(nodes_xy: (m, 2) float, nodes_t: (m,) float, q: int) -> curve_xy: (q, 2) float

receiving A's sampling nodes in ORIGINAL IMAGE PIXEL coordinates (``transform.json``
never applied), and returning ``q`` points of the closed loop with NO duplicated
endpoint. Coordinates may instead be normalised, but then the produced record must say
so via ``coordinate_system='normalized'``.

A prediction record (in-process or on disk) carries:

    sample_id, method, m, curve_xy, q, coordinate_system, status

On-disk format: ``<dir>/<sample_id>__<method>__m<m>.npy`` plus a sidecar
``...json`` with the metadata above. The coordinate system is never assumed.
"""
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from typing import ClassVar
from pathlib import Path

import numpy as np

try:
    from .pipeline import (COORD_PIXEL, COORD_NORMALIZED, DEFAULT_Q,
                           evaluate_reconstruction)
    from .prototype_methods import PROTOTYPE_METHODS, reconstruct as _prototype_reconstruct
except ImportError:
    from pipeline import (COORD_PIXEL, COORD_NORMALIZED, DEFAULT_Q,
                          evaluate_reconstruction)
    from prototype_methods import PROTOTYPE_METHODS, reconstruct as _prototype_reconstruct

VALID_STATUSES = ("ok", "failed")
COORDINATE_SYSTEMS = (COORD_PIXEL, COORD_NORMALIZED)

_REGISTRY: dict[str, object] = {}


def register_method(method_id: str, fn, *, replace: bool = False) -> str:
    """Register an official member-B / member-E implementation under ``method_id``."""
    if not callable(fn):
        raise TypeError(f"{method_id}: method must be callable(nodes_xy, nodes_t, q)")
    if method_id in _REGISTRY and not replace:
        raise KeyError(f"method '{method_id}' already registered (pass replace=True)")
    _REGISTRY[method_id] = fn
    return method_id


def unregister_method(method_id: str) -> None:
    _REGISTRY.pop(method_id, None)


def available_methods() -> list[str]:
    return sorted(list(_REGISTRY) + list(PROTOTYPE_METHODS))


def is_prototype(method_id: str) -> bool:
    return method_id in PROTOTYPE_METHODS


def reconstruct(method_id: str, nodes_xy, nodes_t, q: int = DEFAULT_Q) -> np.ndarray:
    """Run a registered official method, falling back to the prototypes."""
    if method_id in _REGISTRY:
        curve = _REGISTRY[method_id](np.asarray(nodes_xy, float),
                                     np.asarray(nodes_t, float), int(q))
    elif method_id in PROTOTYPE_METHODS:
        curve = _prototype_reconstruct(method_id, nodes_xy, nodes_t, q)
    else:
        raise KeyError(
            f"method '{method_id}' is not registered. Known: {available_methods()}. "
            "Register it with src.integration.register_method(id, fn).")
    curve = np.asarray(curve, dtype=np.float64)
    if curve.shape != (int(q), 2):
        raise ValueError(f"{method_id}: expected output (q, 2) = ({q}, 2), got {curve.shape}")
    return curve


@dataclass
class PredictionRecord:
    """One reconstruction as exchanged between members, with its declared metadata.

    The metadata is part of the contract and is checked, not trusted:

    * ``q`` must equal the array's row count and ``shape`` must equal the array's shape;
    * ``dtype`` must match what the ``.npy`` actually holds;
    * the filename ``<sample_id>__<method>__m<m>.npy`` must not contradict the sidecar
      (a mislabelled file would silently score the wrong vehicle);
    * ``sample_id`` / ``method`` / ``m`` / ``status`` / ``coordinate_system`` are required
      and ``status`` and ``coordinate_system`` must come from the documented enumerations;
    * the ``q`` points must be UNIQUE on the periodic loop, i.e. the closing point may not
      be duplicated, because ``q`` is the declared number of evaluation points. A producer
      that insists on sending a closed array can be loaded with
      ``allow_endpoint_duplicate=True``, which strips the last point, reduces ``q`` by one
      and records that in ``notes``.

    A record whose producer reports ``status='failed'`` may carry unusable geometry and is
    scored as NA (with the producer's reason) instead of being dropped.
    """

    sample_id: str
    method: str
    m: int
    curve_xy: np.ndarray = field(repr=False)
    q: int = 0
    coordinate_system: str = COORD_PIXEL
    status: str = "ok"
    notes: str = ""

    #: contract: the q evaluation points must be unique on the loop
    REQUIRE_UNIQUE_POINTS: ClassVar[bool] = True
    REQUIRED_SIDECAR_FIELDS: ClassVar[tuple] = ("sample_id", "method", "m", "q",
                                                "coordinate_system", "status")

    def __post_init__(self):
        tag = f"{self.sample_id}/{self.method}/m{self.m}"
        curve = np.asarray(self.curve_xy, dtype=np.float64)
        if curve.ndim != 2 or curve.shape[1] != 2:
            raise ValueError(f"{tag}: curve_xy must be (q, 2), got {curve.shape}")
        if curve.shape[0] == 0:
            raise ValueError(f"{tag}: curve_xy is empty")
        self.curve_xy = curve
        self.m = int(self.m)
        self.q = int(self.q) if self.q else int(curve.shape[0])
        if self.q != int(curve.shape[0]):
            raise ValueError(f"{tag}: declared q={self.q} disagrees with the array length "
                             f"{curve.shape[0]}")
        if self.q < 3:
            raise ValueError(f"{tag}: a closed curve needs q >= 3 points, got q={self.q}")
        if not isinstance(self.sample_id, str) or not self.sample_id:
            raise ValueError(f"{tag}: sample_id must be a non-empty string")
        if not isinstance(self.method, str) or not self.method:
            raise ValueError(f"{tag}: method must be a non-empty string")
        cs = self.coordinate_system
        if not isinstance(cs, str) or cs not in COORDINATE_SYSTEMS:
            raise ValueError(
                f"{tag}: coordinate_system must be one of {COORDINATE_SYSTEMS}, got "
                f"{cs!r} (module D does not guess whether a curve is normalised).")
        if not isinstance(self.status, str) or self.status not in VALID_STATUSES:
            raise ValueError(f"{tag}: status must be one of {VALID_STATUSES}, got "
                             f"{self.status!r}")

        if self.status == "ok":
            if not np.isfinite(curve).all():
                nbad = int(np.count_nonzero(~np.isfinite(curve)))
                raise ValueError(
                    f"{tag}: {nbad} non-finite coordinates with status='ok'. If the solver "
                    "genuinely failed, send status='failed' with a note instead.")
            if self.REQUIRE_UNIQUE_POINTS and curve.shape[0] > 1 \
                    and np.array_equal(curve[0], curve[-1]):
                raise ValueError(
                    f"{tag}: the curve duplicates its endpoint (first == last), so it holds "
                    f"only {curve.shape[0] - 1} unique points on the loop while q={self.q}. "
                    "Drop the repeated point, or load with allow_endpoint_duplicate=True "
                    "(which strips it, reduces q by one and records a note).")

    # -- persistence -------------------------------------------------------- #
    @staticmethod
    def filename(sample_id: str, method: str, m: int) -> str:
        return f"{sample_id}__{method}__m{int(m)}.npy"

    @staticmethod
    def _parse_filename(name: str):
        mt = re.fullmatch(r"(.+)__(.+)__m(\d+)\.npy", name)
        return (mt.group(1), mt.group(2), int(mt.group(3))) if mt else None

    def metadata(self) -> dict:
        """The sidecar payload (everything except the geometry itself)."""
        meta = {k: v for k, v in asdict(self).items() if k != "curve_xy"}
        meta.update({"dtype": "float64", "shape": list(self.curve_xy.shape),
                     "n_points": int(self.curve_xy.shape[0]),
                     "endpoint_duplicated": False,
                     "points_are_unique_on_loop": not bool(
                         self.curve_xy.shape[0] > 1
                         and np.array_equal(self.curve_xy[0], self.curve_xy[-1]))})
        return meta

    def save(self, out_dir: str | Path) -> tuple[Path, Path]:
        out = Path(out_dir)
        out.mkdir(parents=True, exist_ok=True)
        npy = out / self.filename(self.sample_id, self.method, self.m)
        side = npy.with_suffix(".json")
        np.save(npy, self.curve_xy)
        side.write_text(json.dumps(self.metadata(), indent=2), encoding="utf-8")
        return npy, side

    @classmethod
    def load(cls, npy_path: str | Path, *,
             allow_endpoint_duplicate: bool = False) -> "PredictionRecord":
        """Load ``curve.npy`` + ``curve.json``, cross-checking metadata against the array."""
        npy = Path(npy_path)
        side = npy.with_suffix(".json")
        if not side.is_file():
            raise FileNotFoundError(
                f"{npy.name}: missing metadata sidecar {side.name}. A curve .npy alone is "
                "not enough — the coordinate system must be declared explicitly.")
        meta = json.loads(side.read_text(encoding="utf-8"))
        if not isinstance(meta, dict):
            raise ValueError(f"{side.name}: sidecar must be a JSON object, got "
                             f"{type(meta).__name__}")
        missing = [k for k in cls.REQUIRED_SIDECAR_FIELDS if k not in meta]
        if missing:
            raise KeyError(f"{side.name}: required field(s) absent: {missing}")

        curve = np.asarray(np.load(npy))
        tag = npy.name
        declared_dtype = str(meta.get("dtype", curve.dtype))
        if declared_dtype != str(curve.dtype):
            raise ValueError(f"{tag}: sidecar dtype='{declared_dtype}' but the .npy holds "
                             f"'{curve.dtype}'")
        if curve.ndim != 2 or curve.shape[1] != 2:
            raise ValueError(f"{tag}: expected a (q, 2) array on disk, got shape {curve.shape}")
        if meta.get("shape") is not None and list(meta["shape"]) != list(curve.shape):
            raise ValueError(f"{tag}: sidecar shape={list(meta['shape'])} but the .npy has "
                             f"shape {list(curve.shape)}")
        if meta.get("q") is not None and int(meta["q"]) != int(curve.shape[0]):
            raise ValueError(f"{tag}: sidecar q={int(meta['q'])} but the .npy has "
                             f"{int(curve.shape[0])} rows")
        parsed = cls._parse_filename(npy.name)
        if parsed is not None:
            fs_id, fs_method, fs_m = parsed
            for label, in_file, in_meta in (("sample_id", fs_id, str(meta["sample_id"])),
                                            ("method", fs_method, str(meta["method"])),
                                            ("m", fs_m, int(meta["m"]))):
                if in_file != in_meta:
                    raise ValueError(
                        f"{tag}: filename says {label}={in_file!r} but the sidecar says "
                        f"{label}={in_meta!r}; D would otherwise score the wrong vehicle.")

        notes = str(meta.get("notes", ""))
        declared_q = int(meta["q"])
        if (allow_endpoint_duplicate and curve.shape[0] > 2
                and np.isfinite(curve).all()
                and np.array_equal(curve[0], curve[-1])):
            curve = curve[:-1]
            declared_q -= 1          # q counts UNIQUE evaluation points
            notes = (notes + "; " if notes else "") + \
                "endpoint_duplicate_stripped_by_module_D (q reduced by 1)"
        return cls(sample_id=str(meta["sample_id"]), method=str(meta["method"]),
                   m=int(meta["m"]), curve_xy=np.asarray(curve, dtype=np.float64),
                   q=declared_q, coordinate_system=str(meta["coordinate_system"]),
                   status=str(meta["status"]), notes=notes)

    # -- evaluation --------------------------------------------------------- #
    def evaluate(self, dataset, R: int = 2048) -> dict:
        """Score this prediction, or record why it cannot be scored."""
        if self.sample_id not in dataset.by_id:
            raise KeyError(f"{self.method}: unknown sample_id '{self.sample_id}'. Available: "
                           f"{sorted(dataset.by_id)}")
        sample = dataset[self.sample_id]
        if self.status != "ok":
            return {"sample_id": self.sample_id, "method": self.method, "m": self.m,
                    "q": self.q, "R": int(R), "evaluated_in": COORD_PIXEL,
                    "coordinate_system": self.coordinate_system,
                    "validity_status": "invalid", "metrics_status": "NA",
                    "self_intersection": None, "out_of_bounds": None,
                    "reliability_warning": True,
                    "warnings": ["producer_reported_failure"],
                    "failure_reason": f"producer_status={self.status}"
                                      + (f" ({self.notes})" if self.notes else ""),
                    "distance_px": None, "distance_normalized": None, "iou": None}
        return evaluate_reconstruction(sample, self.curve_xy, method=self.method,
                                       m=self.m, q=self.q, R=R,
                                       coordinate_system=self.coordinate_system)


def load_prediction_dir(directory: str | Path) -> list[PredictionRecord]:
    out, errs = [], []
    for npy in sorted(Path(directory).glob("*.npy")):
        try:
            out.append(PredictionRecord.load(npy))
        except Exception as exc:
            errs.append(f"{npy.name}: {exc}")
    if errs:
        raise ValueError("invalid prediction files:\n  " + "\n  ".join(errs))
    return out


def evaluate_predictions(directory: str | Path, dataset, R: int = 2048) -> list[dict]:
    """Score externally generated ``.npy`` + sidecar outputs (member B / E)."""
    return [rec.evaluate(dataset, R=R) for rec in load_prediction_dir(directory)]


SCHEMA_DOC = {
    "input": {
        "sample_id": "str — matches reference_v2/manifest.csv",
        "m": "int — sampling density in {16, 32, 64, 128, 256}",
        "nodes_xy": "(m, 2) float64 — A's equal-arc-length sampling nodes, PIXEL (x, y)",
        "nodes_t": "(m,) float64 — strictly increasing, t in [0, 1), t[0] == 0",
        "q": "int — number of output points (pilot uses 4096, endpoint NOT duplicated)",
        "transform": "dict — x_c, y_c, D, bbox, width, height from nodes/<key>_transform.json",
    },
    "output": {
        "sample_id": "str", "method": "str (unique id, e.g. B_Periodic_Cubic_Spline)",
        "m": "int", "curve_xy": "(q, 2) float64", "q": "int",
        "coordinate_system": "'pixel' | 'normalized' (REQUIRED, never assumed)",
        "status": "'ok' | 'failed'",
    },
}
