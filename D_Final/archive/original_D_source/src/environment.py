"""The one place that states what environment the numbers were produced in.

`requirements.txt` pins the versions that were ACTUALLY imported while producing
`results/`. That is a record, not a promise that another machine has them, so the
environment is captured mechanically:

    python experiments/report_environment.py            # human-readable table
    python experiments/report_environment.py --json     # write results/environment.json
    python experiments/report_environment.py --check    # diff against environment.lock.json

`--check` exits non-zero when any package (or Python itself) differs from the lock file, so
"the reported results were produced by this code in this environment" stays verifiable
instead of being asserted in prose.
"""
from __future__ import annotations

import importlib
import importlib.metadata as md
import json
import platform
import sys
from pathlib import Path

#: (import name, distribution name) — everything the pipeline actually needs at runtime
PACKAGES = (
    ("numpy", "numpy"),
    ("scipy", "scipy"),
    ("matplotlib", "matplotlib"),
    ("pandas", "pandas"),
    ("PIL", "Pillow"),
    ("shapely", "shapely"),
    ("pytest", "pytest"),
)
#: packages that change results if absent (pytest only gates the test suite)
OPTIONAL = {"pytest"}

RUNTIME_PACKAGES = ("numpy", "matplotlib", "pandas", "PIL", "shapely")


def module_version(import_name: str, dist_name: str | None = None) -> str | None:
    """Import version if the module exposes one, else the distribution metadata."""
    try:
        mod = importlib.import_module(import_name)
    except Exception:
        mod = None
    if mod is not None and getattr(mod, "__version__", None):
        return str(mod.__version__)
    for name in (dist_name, import_name):
        if not name:
            continue
        try:
            return md.version(name)
        except Exception:
            continue
    return None


def collect() -> dict:
    """Versions actually in use, plus interpreter and OS identity."""
    return {
        "python": platform.python_version(),
        "implementation": platform.python_implementation(),
        "platform": platform.platform(),
        "system": {"os": platform.system(), "release": platform.release(),
                   "machine": platform.machine()},
        "executable": sys.executable,
        "packages": {dist: module_version(imp, dist) for imp, dist in PACKAGES},
    }


def diff(ours: dict, baseline: dict) -> list[str]:
    out = []
    if ours["python"] != baseline["python"]:
        out.append(f"python {baseline['python']} -> {ours['python']}")
    for dist, want in baseline.get("packages", {}).items():
        got = ours["packages"].get(dist)
        if got != want:
            tag = "optional " if dist in OPTIONAL else ""
            out.append(f"{tag}{dist}: locked {want} -> present {got}")
    for dist, got in ours["packages"].items():
        if dist not in baseline.get("packages", {}):
            out.append(f"{dist}: present {got}, absent from the lock file")
    return out


def write_lock(path: Path) -> Path:
    path.write_text(json.dumps(collect(), indent=2) + "\n", encoding="utf-8")
    return path


def read_lock(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def format_table(env: dict) -> str:
    lines = [f"python     {env['python']} ({env['implementation']})",
             f"platform   {env['platform']}",
             f"executable {env['executable']}",
             "packages"]
    for dist, ver in env["packages"].items():
        lines.append(f"  {dist:<12} {ver or 'NOT INSTALLED'}")
    return "\n".join(lines)


def module_dependencies_ok(strict: bool = True) -> list[str]:
    """Names of runtime packages that are missing (scipy only gates the TEMP prototype)."""
    by_dist = dict((imp, dist) for imp, dist in PACKAGES)
    rev = {d: i for i, d in by_dist.items()}
    missing = [d for d in ("numpy", "matplotlib", "pandas", "Pillow", "shapely")
               if module_version(rev[d], d) is None]
    if strict and missing:
        raise RuntimeError("missing required packages: " + ", ".join(missing)
                           + " — see requirements.txt")
    return missing
