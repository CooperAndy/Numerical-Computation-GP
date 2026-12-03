"""Controlled ellipse accuracy for official B/E methods."""

from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path

import numpy as np

from src.adapters import METHOD_B, METHOD_E, load_b_api
from src.baseline import fit_periodic_linear


def exact_ellipse(t):
    angle = 2.0 * np.pi * np.asarray(t, dtype=np.float64)
    return np.column_stack((2.0 * np.cos(angle), np.sin(angle)))


def max_error(fitted, query):
    return float(np.max(np.linalg.norm(fitted.evaluate(query) - exact_ellipse(query), axis=1)))


def run(config_path: Path, b_root: Path, output: Path):
    config = json.loads(config_path.read_text(encoding="utf-8"))
    q = int(config["analytic_q"])
    b_api = load_b_api(b_root)
    rows = []
    previous = {}
    for m in config["m_values"]:
        m = int(m)
        knots = np.arange(m, dtype=np.float64) / float(m)
        points = exact_ellipse(knots)
        # A half-step grid avoids measuring only at interpolation nodes.
        query = (np.arange(q, dtype=np.float64) + 0.5) / float(q)
        query2 = (np.arange(2 * q, dtype=np.float64) + 0.5) / float(2 * q)
        fits = {
            METHOD_B: b_api.fit_periodic_spline(knots, points),
            METHOD_E: fit_periodic_linear(knots, points),
        }
        for method, fitted in fits.items():
            error = max_error(fitted, query)
            error_q2 = max_error(fitted, query2)
            order = None
            if method in previous:
                order = math.log(previous[method] / error, 2.0)
            rows.append({
                "method": method,
                "m": m,
                "q": q,
                "max_position_error": error,
                "max_position_error_q_doubled": error_q2,
                "q_doubling_absolute_change": abs(error_q2 - error),
                "observed_order": "" if order is None else order,
            })
            previous[method] = error
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--b-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    rows = run(args.config, args.b_root, args.output)
    print(f"wrote {len(rows)} controlled accuracy rows to {args.output}")


if __name__ == "__main__":
    main()
