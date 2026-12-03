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


def candidates() -> list[Path]:
    out = []
    env = os.environ.get(ENV_VAR)
    if env:
        out.append(Path(env))
    for base in (module_root(), repo_root(), repo_root().parent):
        out.append(base / "A_Delivery" / AUTHORITATIVE_DIRNAME)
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
    return root


def legacy_reference_dir() -> Path | None:
    """Directory of the deprecated ``reference/`` delivery, if present (never loaded)."""
    for base in (module_root(), repo_root(), repo_root().parent):
        cand = base / "A_Delivery" / "reference"
        if cand.is_dir():
            return cand.resolve()
    return None
