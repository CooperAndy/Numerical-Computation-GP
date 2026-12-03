"""Path resolution for the D module.

No machine-specific path is ever hardcoded. Resolution order:

1. an explicit ``reference_root`` argument,
2. the ``D_REFERENCE_ROOT`` environment variable,
3. a small set of locations relative to this repository
   (``<repo>/A_Delivery/reference_v2`` and ``<repo>/../A_Delivery/reference_v2``).
"""
from __future__ import annotations

import os
from pathlib import Path

# reference_v2 is the ONLY authoritative reference dataset for module D.
AUTHORITATIVE_DIRNAME = "reference_v2"
ENV_VAR = "D_REFERENCE_ROOT"
MS_LIST = (16, 32, 64, 128, 256)

#: A's delivery folders, most recent first. ``A_Delivery_updated`` is the authoritative
#: 20-vehicle delivery (A, 2026-11-14); ``A_Delivery`` is the earlier 10-vehicle drop, kept
#: only so an old checkout still resolves. A teammate's delivery must never supply the
#: reference data, so any root living under a ``*B_Delivery*`` / ``*E_Delivery*`` tree is
#: refused (see _is_teammate_embedded).
DELIVERY_DIR_CANDIDATES = ("A_Delivery_updated", "A_Delivery")
EMBEDDED_DENY_PARTS = ("B_Delivery", "E_Delivery", "D_Delivery")


def module_root() -> Path:
    """D_module/ directory."""
    return Path(__file__).resolve().parent.parent


def repo_root() -> Path:
    return module_root().parent


def results_dir() -> Path:
    return module_root() / "results"


def figures_dir() -> Path:
    return module_root() / "figures"


def reports_dir() -> Path:
    return module_root() / "reports"


def _is_teammate_embedded(path: Path) -> bool:
    """True when a candidate root sits inside another member's delivery package."""
    parts = {q for q in path.parts}
    return any(any(d in q for d in EMBEDDED_DENY_PARTS) for q in parts)


def candidates() -> list[Path]:
    out = []
    env = os.environ.get(ENV_VAR)
    if env:
        out.append(Path(env))
    for base in (module_root() / "data" / "reference", module_root(), repo_root(), repo_root().parent):
        for name in DELIVERY_DIR_CANDIDATES:
            out.append(base / name / AUTHORITATIVE_DIRNAME)
    return out


def find_reference_root(reference_root: str | os.PathLike | None = None,
                        must_exist: bool = True) -> Path:
    """Return the directory holding ``manifest.csv`` + ``contours/`` + ``nodes/``."""
    if reference_root is not None:
        root = Path(reference_root).expanduser().resolve()
    else:
        root = None
        for cand in candidates():
            if (cand / "manifest.csv").is_file() and (cand / "contours").is_dir():
                if _is_teammate_embedded(cand):
                    raise RuntimeError(
                        f"refusing to use {cand}: the reference dataset must come from A's "
                        "delivery, never from a copy embedded inside another member's "
                        "package. Set D_REFERENCE_ROOT or pass --reference-root.")
                root = cand.resolve()
                break
        if root is None:
            if not must_exist:
                root = (repo_root() / "A_Delivery" / AUTHORITATIVE_DIRNAME)
            else:
                tried = "\n  ".join(str(c) for c in candidates())
                raise FileNotFoundError(
                    "Could not locate the authoritative reference dataset "
                    f"'{AUTHORITATIVE_DIRNAME}'. Tried:\n  {tried}\n"
                    f"Set the {ENV_VAR} environment variable or pass --reference-root."
                )
    if must_exist:
        for sub in ("manifest.csv", "contours", "masks_ext", "nodes"):
            if not (root / sub).exists():
                raise FileNotFoundError(
                    f"Reference root {root} is missing required entry '{sub}'. "
                    "Module D expects the authoritative 'reference_v2' layout.")
        if _is_teammate_embedded(root):
            raise RuntimeError(
                f"refusing to use {root}: it is embedded in another member's delivery "
                "package; module D's reference data must come from A's delivery.")
    return root


def all_valid_roots() -> list[Path]:
    """Every discoverable reference tree, newest first (useful for provenance/tests)."""
    found = []
    for cand in candidates():
        if ((cand / "manifest.csv").is_file() and (cand / "contours").is_dir()
                and not _is_teammate_embedded(cand) and cand.resolve() not in found):
            found.append(cand.resolve())
    return found


def legacy_reference_dir() -> Path | None:
    """Directory of the deprecated ``reference/`` delivery, if present (never loaded)."""
    for base in (module_root() / "data" / "reference", module_root(), repo_root(), repo_root().parent):
        cand = base / "A_Delivery" / "reference"
        if cand.is_dir():
            return cand.resolve()
    return None
