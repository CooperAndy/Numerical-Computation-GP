"""Dataset access layer for module D.

Loads ONLY ``reference_v2/`` (the authoritative A delivery):

* ``contours/<key>_contour.npy``      ordered closed contour, (N, 2) float, pixel (x, y),
                                      first point duplicated at the end
* ``masks_ext/<key>_mask_ext.png``    filled external silhouette, 255 = vehicle, 0 = background
* ``nodes/<key>_nodes_xy_m{m}.npy``   (m, 2) equal-arc-length sampling nodes, pixel coords,
                                      endpoint NOT duplicated
* ``nodes/<key>_nodes_t_m{m}.npy``    (m,) parameters t in [0, 1)
* ``nodes/<key>_transform.json``      full-precision x_c, y_c, D, bbox, width, height
* ``../images/<file>.png``            original image (used for QA figures only, never modified)

The original dataset is opened read-only throughout; nothing here ever writes into it.
"""
from __future__ import annotations

import csv
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

import numpy as np
from PIL import Image

try:  # package-style import
    from .paths import MS_LIST, find_reference_root
except ImportError:  # flat import (tests / scripts run from experiments/)
    from paths import MS_LIST, find_reference_root

FOREGROUND_VALUE = 255
MASK_ROOT_NAME = "A_Delivery"


# --------------------------------------------------------------------------- #
# coordinate transforms
# --------------------------------------------------------------------------- #
def normalize(xy: np.ndarray, transform: dict) -> np.ndarray:
    """(x, y) pixel -> ((x-x_c)/D, (y-y_c)/D). Works for (2,) or (N, 2)."""
    xy = np.asarray(xy, dtype=np.float64)
    center = np.array([transform["x_c"], transform["y_c"]], dtype=np.float64)
    return (xy - center) / float(transform["D"])


def denormalize(xy_norm: np.ndarray, transform: dict) -> np.ndarray:
    """((x-x_c)/D, (y-y_c)/D) -> pixel (x, y)."""
    xy_norm = np.asarray(xy_norm, dtype=np.float64)
    center = np.array([transform["x_c"], transform["y_c"]], dtype=np.float64)
    return xy_norm * float(transform["D"]) + center


def bbox_of(points: np.ndarray) -> tuple[float, float, float, float]:
    p = np.asarray(points, dtype=np.float64)
    return (float(p[:, 0].min()), float(p[:, 1].min()),
            float(p[:, 0].max()), float(p[:, 1].max()))


def diag_of_bbox(bbox: Iterable[float]) -> float:
    x0, y0, x1, y1 = bbox
    return float(np.hypot(x1 - x0, y1 - y0))


def strip_duplicate_endpoint(curve: np.ndarray, tol: float = 1e-9) -> np.ndarray:
    """Drop the trailing point when it repeats the first one (closure duplicate)."""
    curve = np.asarray(curve, dtype=np.float64)
    if curve.shape[0] > 1 and np.max(np.abs(curve[0] - curve[-1])) <= tol:
        return curve[:-1].copy()
    return curve.copy()


def close_curve(curve: np.ndarray) -> np.ndarray:
    """Return a copy whose last point repeats the first (for plotting / shapely)."""
    curve = np.asarray(curve, dtype=np.float64)
    if curve.shape[0] and np.max(np.abs(curve[0] - curve[-1])) > 1e-12:
        return np.vstack([curve, curve[:1]])
    return curve.copy()


# --------------------------------------------------------------------------- #
# sample container
# --------------------------------------------------------------------------- #
@dataclass
class Sample:
    sample_id: str
    key: str                      # file stem used inside reference_v2
    root: Path
    contour: np.ndarray           # (N, 2) float64 pixel coords, closed (first == last)
    mask_ext: np.ndarray          # (H, W) bool, True = vehicle
    transform: dict
    manifest_row: dict = field(default_factory=dict)
    _nodes: dict = field(default_factory=dict)

    # ---- derived helpers -------------------------------------------------- #
    @property
    def image_shape(self) -> tuple[int, int]:
        """(height, width) of the original image / reference mask."""
        return self.mask_ext.shape

    @property
    def D(self) -> float:
        return float(self.transform["D"])

    @property
    def contour_open(self) -> np.ndarray:
        return strip_duplicate_endpoint(self.contour)

    def nodes(self, m: int) -> tuple[np.ndarray, np.ndarray]:
        """(nodes_xy (m,2), nodes_t (m,)) for sampling density ``m`` (cached)."""
        cache = self._nodes
        if m not in cache:
            r = self.root
            xy = np.load(r / "nodes" / f"{self.key}_nodes_xy_m{m}.npy")
            t = np.load(r / "nodes" / f"{self.key}_nodes_t_m{m}.npy")
            cache[m] = (np.asarray(xy, dtype=np.float64),
                        np.asarray(t, dtype=np.float64))
        return cache[m]

    def image(self):
        """Original RGB image if the sibling A_Delivery/images file exists, else None."""
        p = self.root.parent / "images" / f"{self.key}.png"
        return np.array(Image.open(p).convert("RGB")) if p.is_file() else None

    def mask_path(self) -> Path:
        return self.root / "masks_ext" / f"{self.key}_mask_ext.png"

    def contour_path(self) -> Path:
        return self.root / "contours" / f"{self.key}_contour.npy"


# --------------------------------------------------------------------------- #
# loading
# --------------------------------------------------------------------------- #
def read_manifest(root: Path) -> list[dict]:
    with open(root / "manifest.csv", newline="", encoding="utf-8") as fh:
        rows = [r for r in csv.DictReader(fh) if r.get("sample_id")]
    return rows


def key_from_contour_path(contour_path: str) -> str:
    """'contours/29000-sml_contour.npy' -> '29000-sml'."""
    name = Path(contour_path).name
    if name.endswith("_contour.npy"):
        return name[: -len("_contour.npy")]
    return Path(name).stem


def load_sample(root: Path, row: dict) -> Sample:
    key = key_from_contour_path(row["contour_path"])
    cpath = (root / row["contour_path"]).resolve()
    mpath = (root / row["mask_ext_path"]).resolve()
    tpath = root / "nodes" / f"{key}_transform.json"
    for p, what in ((cpath, "contour .npy"), (mpath, "mask_ext .png"),
                    (tpath, "transform .json")):
        if not p.is_file():
            raise FileNotFoundError(f"[{row['sample_id']}] missing {what}: {p}")
    contour = np.asarray(np.load(cpath), dtype=np.float64)
    mask_img = np.array(Image.open(mpath))
    if mask_img.ndim != 2:
        raise ValueError(f"[{row['sample_id']}] mask_ext is not single channel: {mask_img.shape}")
    mask = mask_img == FOREGROUND_VALUE
    with open(tpath, encoding="utf-8") as fh:
        transform = json.load(fh)          # full precision, NOT the rounded manifest values
    return Sample(sample_id=row["sample_id"], key=key, root=root, contour=contour,
                  mask_ext=mask, transform=transform, manifest_row=row)


class Dataset:
    """Read-only handle over ``reference_v2``."""

    def __init__(self, reference_root: str | Path | None = None,
                 ms: tuple[int, ...] = MS_LIST, require_all_nodes: bool = True):
        self.root = find_reference_root(reference_root)
        self.ms = tuple(ms)
        self.rows = read_manifest(self.root)
        self.samples: list[Sample] = []
        self.errors: dict[str, str] = {}
        for row in self.rows:
            try:
                s = load_sample(self.root, row)
            except Exception as exc:                      # surfaced by QA, never hidden
                self.errors[row["sample_id"]] = f"{type(exc).__name__}: {exc}"
                continue
            if require_all_nodes:
                missing = [m for m in self.ms
                           if not (self.root / "nodes" /
                                   f"{s.key}_nodes_xy_m{m}.npy").is_file()]
                if missing:
                    self.errors[s.sample_id] = f"missing nodes for m={missing}"
                    continue
            self.samples.append(s)
        self.by_id = {s.sample_id: s for s in self.samples}

    def __getitem__(self, sample_id: str) -> Sample:
        return self.by_id[sample_id]

    def __iter__(self):
        return iter(self.samples)

    def __len__(self):
        return len(self.samples)

    def summary(self) -> dict:
        return {
            "reference_root": str(self.root),
            "n_manifest_rows": len(self.rows),
            "n_samples_loaded": len(self.samples),
            "n_samples_failed": len(self.errors),
            "sample_ids": [s.sample_id for s in self.samples],
            "densities": list(self.ms),
            "contour_points": {s.sample_id: int(s.contour.shape[0]) for s in self.samples},
            "image_shapes": {s.sample_id: list(s.image_shape) for s in self.samples},
            "D": {s.sample_id: s.D for s in self.samples},
        }


def load_curve_npy(path: str | Path) -> np.ndarray:
    """Load an externally produced reconstruction (member B / E) as (q, 2) float64."""
    arr = np.asarray(np.load(path), dtype=np.float64)
    if arr.ndim != 2 or arr.shape[1] != 2:
        raise ValueError(f"{path}: expected curve of shape (q, 2), got {arr.shape}")
    return arr


def load_external_curve(path: str | Path,
                        sidecar: str | Path | None = None) -> tuple[np.ndarray, dict]:
    """Load ``curve.npy`` plus its metadata.

    Metadata comes from ``<stem>.json`` next to the file unless ``sidecar`` is given.
    Missing metadata is an error, never a silent guess: module D must not assume a
    coordinate system without explicit metadata.
    """
    path = Path(path)
    curve = load_curve_npy(path)
    sidecar = Path(sidecar) if sidecar is not None else path.with_suffix(".json")
    if not sidecar.is_file():
        raise FileNotFoundError(
            f"{path.name}: no coordinate metadata at {sidecar}. External curves must ship "
            "with {'coordinate_system': 'pixel'|'normalized', ...} — module D does not guess.")
    with open(sidecar, encoding="utf-8") as fh:
        meta = json.load(fh)
    if "coordinate_system" not in meta:
        raise KeyError(f"{sidecar}: metadata must declare 'coordinate_system' "
                       "as 'pixel' or 'normalized'.")
    return curve, meta
