#!/usr/bin/env python3
"""Print / record / check the execution environment (see src/environment.py)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _bootstrap import ROOT, SRC            # noqa: E402
sys.path.insert(0, str(SRC))

import environment as E                     # noqa: E402
from paths import results_dir               # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--json", action="store_true",
                    help="write results/environment.json")
    ap.add_argument("--write-lock", action="store_true",
                    help="overwrite environment.lock.json with the current environment")
    ap.add_argument("--check", action="store_true",
                    help="exit 1 unless the current environment matches the lock file")
    args = ap.parse_args(argv)

    env = E.collect()
    print(E.format_table(env))
    if args.write_lock:
        p = E.write_lock(Path(ROOT) / "environment.lock.json")
        print(f"[env] wrote {p}")
    if args.json:
        out = results_dir() / "environment.json"
        out.write_text(json.dumps(env, indent=2) + "\n", encoding="utf-8")
        print(f"[env] wrote {out}")
    if args.check:
        lock = Path(ROOT) / "environment.lock.json"
        if not lock.is_file():
            print(f"[env] no lock file at {lock}", file=sys.stderr)
            return 2
        d = E.diff(env, E.read_lock(lock))
        if d:
            print("[env] DIFFERS from environment.lock.json:", file=sys.stderr)
            for line in d:
                print("   -", line, file=sys.stderr)
            print("[env] re-run the tests and the stability check before quoting numbers "
                  "from results/ on this machine.", file=sys.stderr)
            return 1
        print("[env] matches environment.lock.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
