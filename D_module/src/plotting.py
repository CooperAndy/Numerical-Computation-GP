"""Figures for module D's pilot report (Agg backend only, no GUI).

Everything is drawn from the same rows that go into ``vehicle_raw.csv``, so a figure and
the table can never disagree.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt                                # noqa: E402
import numpy as np                                             # noqa: E402
import pandas as pd                                            # noqa: E402

METHOD_SPLINE = "TEMP_SciPy_Periodic_Spline"
METHOD_LINEAR = "D_LIN_Periodic_Linear"
STYLE = {METHOD_SPLINE: dict(color="#1f4e79", marker="o"),
         METHOD_LINEAR: dict(color="#b03a2e", marker="s")}


def _save(fig, path: Path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)
    return path


def _ok(df, metric):
    return df[df[metric].notna()].copy()


def _aggregate(df, metric):
    d = _ok(df, metric)
    g = d.groupby(["method", "m"])[metric].agg(["mean", "std", "count"]).reset_index()
    g[f"{metric}_sem"] = g["std"] / np.sqrt(g["count"].clip(lower=1))
    g["std"] = g["std"].fillna(0.0)
    return g


def _curve_plot(ax, agg, metric, ylabel, title):
    for _, method in enumerate(sorted(agg["method"].unique())):
        g = agg[agg["method"] == method].sort_values("m")
        st = STYLE.get(method, dict(color="gray", marker="^"))
        ax.errorbar(g["m"], g["mean"], yerr=g[f"{metric}_sem"], capsize=3, ls="none",
                    color=st["color"], elinewidth=1.2, alpha=0.9,
                    label=f"{method} ± SD/sqrt(n)")
        lo, hi = g["mean"] - g["std"], g["mean"] + g["std"]
        ax.fill_between(g["m"], lo.clip(lower=0), hi, color=st["color"], alpha=0.12,
                        label=f"{method} ± 1 SD (across vehicles)")
        ax.plot(g["m"], g["mean"], "-", color=st["color"], marker=st["marker"], ms=5,
                lw=1.8, label=f"{method} (mean)")
    ax.set_xscale("log", base=2)
    ticks = sorted(agg["m"].unique())
    ax.set_xticks(ticks)
    ax.set_xticklabels([str(int(v)) for v in ticks])
    ax.set_xlabel("sampling density m (number of interpolation nodes)")
    ax.set_ylabel(ylabel)
    ax.set_title(title, fontsize=10)
    ax.grid(alpha=0.3, ls=":")
    ax.legend(fontsize=8)


def fig_mean_distance_vs_m(df, path):
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11.4, 4.4))
    _curve_plot(a1, _aggregate(df, "distance_normalized"), "distance_normalized",
                "E_sym / D  (dimensionless)",
                "Mean symmetric contour distance vs m\n(error bars = SD over the 10 vehicles)")
    _curve_plot(a2, _aggregate(df, "distance_px"), "distance_px", "E_sym  (pixels)",
                "Same metric, raw pixels")
    return _save(fig, path)


def fig_mean_iou_vs_m(df, path):
    fig, ax = plt.subplots(figsize=(6.4, 4.4))
    _curve_plot(ax, _aggregate(df, "iou"), "iou",
                "IoU (rasterised reconstruction vs mask_ext)",
                "Mean IoU vs m\n(error bars = SD over the 10 vehicles)")
    return _save(fig, path)


def _per_vehicle(df, metric, path, suptitle, ylabel):
    d = _ok(df, metric)
    ids = sorted(d["sample_id"].unique())
    ms = sorted(d["m"].unique())
    methods = [mth for mth in (METHOD_SPLINE, METHOD_LINEAR) if mth in set(d["method"])]
    methods += sorted(set(d["method"]) - set(methods))
    cmap = plt.get_cmap("tab10")
    fig, axes = plt.subplots(1, len(methods), figsize=(5.8 * len(methods), 4.4),
                             sharey=True, squeeze=False)
    for k, method in enumerate(methods):
        ax = axes[0][k]
        sub = d[d["method"] == method]
        for i, sid in enumerate(ids):
            g = sub[sub["sample_id"] == sid].sort_values("m")
            ax.plot(g["m"], g[metric], "-o", ms=3.4, lw=1.1, color=cmap(i % 10),
                    label=sid.replace("tud_", ""))
        ax.set_xscale("log", base=2)
        ax.set_xticks(ms); ax.set_xticklabels([str(int(v)) for v in ms])
        ax.set_title(method, fontsize=9)
        ax.set_xlabel("m")
        ax.grid(alpha=0.3, ls=":")
    axes[0][0].set_ylabel(ylabel)
    axes[0][-1].legend(fontsize=7, ncol=2)
    fig.suptitle(suptitle, fontsize=11)
    return _save(fig, path)


def fig_per_vehicle_distance(df, path):
    return _per_vehicle(df, "distance_normalized", path,
                        "Per-vehicle symmetric contour distance (one line per vehicle)",
                        "E_sym / D")


def fig_per_vehicle_iou(df, path):
    return _per_vehicle(df, "iou", path, "Per-vehicle IoU (one line per vehicle)", "IoU")


def fig_spline_vs_linear(df, path):
    ids = sorted(df["sample_id"].unique())
    ms = sorted(df["m"].unique())
    fig, axes = plt.subplots(1, 2, figsize=(11.8, 4.6))
    ax = axes[0]
    for m in ms:
        sub = df[(df["m"] == m) & df["distance_normalized"].notna()]
        s = sub[sub["method"] == METHOD_SPLINE].set_index("sample_id")["distance_normalized"]
        l = sub[sub["method"] == METHOD_LINEAR].set_index("sample_id")["distance_normalized"]
        common = s.index.intersection(l.index)
        ax.scatter(l.loc[common], s.loc[common], s=24, alpha=0.85, label=f"m={int(m)}")
    lo = min(ax.get_xlim()[0], ax.get_ylim()[0])
    hi = max(ax.get_xlim()[1], ax.get_ylim()[1])
    ax.plot([lo, hi], [lo, hi], "k:", lw=1, label="equal")
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlabel("linear prototype   E_sym / D")
    ax.set_ylabel("TEMP scipy spline   E_sym / D")
    ax.set_title("Paired per-vehicle comparison\n(below diagonal = spline error smaller)",
                 fontsize=10)
    ax.legend(fontsize=7); ax.grid(alpha=0.3, ls=":")
    ax = axes[1]
    delta = []
    for sid in ids:
        sub = df[(df["sample_id"] == sid) & df["distance_normalized"].notna()]
        s = sub[sub["method"] == METHOD_SPLINE]["distance_normalized"].mean()
        l = sub[sub["method"] == METHOD_LINEAR]["distance_normalized"].mean()
        delta.append((l - s) / l if l and np.isfinite(l) else np.nan)
    ax.barh([sid.replace("tud_", "") for sid in ids], delta,
            color=["#1f4e79" if (d is not None and d > 0) else "#b03a2e" for d in delta])
    ax.axvline(0, color="k", lw=1)
    ax.set_xlabel("relative reduction of E_sym/D by the spline prototype\n"
                  "(mean over m=16..256; positive = spline better)", fontsize=9)
    ax.set_title("Spline vs linear, per vehicle", fontsize=10)
    ax.grid(alpha=0.3, ls=":", axis="x")
    ax.invert_yaxis()
    return _save(fig, path)


def fig_accuracy_vs_density(df, path):
    """Log-log convergence with O(h^2) / O(h^4) guide slopes (h = 1/m)."""
    fig, axes = plt.subplots(1, 2, figsize=(11.4, 4.4))
    for ax, metric, lab in ((axes[0], "distance_normalized", "E_sym / D"),
                            (axes[1], "iou", "1 - IoU")):
        for method in sorted(df["method"].unique()):
            g = _aggregate(df, metric)
            g = g[g["method"] == method].sort_values("m")
            y = g["mean"].to_numpy() if metric != "iou" else 1.0 - g["mean"].to_numpy()
            y = np.clip(y, 1e-6, None)
            st = STYLE.get(method, dict(color="gray", marker="^"))
            ax.plot(g["m"], y, "-", color=st["color"], marker=st["marker"], lw=1.7,
                    ms=5, label=method)
        m0 = sorted(df["m"].unique())
        xs = np.array(m0, float)
        if len(xs) >= 2:
            g0 = _aggregate(df, metric)
            base = float(g0[g0["method"] == method]["mean"].iloc[0]) if len(g0) else 1.0
            for slope, ls, cname in ((-2, "--", "O(h²) slope"), (-4, ":", "O(h⁴) slope")):
                ys = base * (xs / xs[0]) ** slope
                ax.plot(xs, ys, ls, color="0.45", lw=1.1, label=cname)
        ax.set_xscale("log", base=2); ax.set_yscale("log")
        ax.set_xticks(m0); ax.set_xticklabels([str(int(v)) for v in m0])
        ax.set_xlabel("m (nodes)   —   h ∝ 1/m")
        ax.set_ylabel(lab)
        ax.set_title(f"accuracy vs sampling density: {lab}", fontsize=10)
        ax.grid(alpha=0.3, which="both", ls=":")
        ax.legend(fontsize=7)
    return _save(fig, path)


def fig_overlays(sample, curves_by_m, path, metric_by_m=None, ref_curve=None,
                 title=None):
    """curves_by_m: {m: (label, curve_xy_pixel)}; one panel per m over the image."""
    ms = sorted(curves_by_m)
    n = len(ms)
    ncols = min(5, n)
    nrows = int(np.ceil(n / ncols))
    fig, axes = plt.subplots(nrows, ncols, figsize=(3.3 * ncols, 2.5 * nrows),
                             squeeze=False)
    img = sample.image()
    ref = ref_curve if ref_curve is not None else sample.contour
    for k, m in enumerate(ms):
        ax = axes[k // ncols][k % ncols]
        if img is not None:
            ax.imshow(img)
        else:
            ax.imshow(sample.mask_ext, cmap="gray")
        ax.plot(np.append(ref[:, 0], ref[0, 0]), np.append(ref[:, 1], ref[0, 1]),
                color="lime", lw=1.3, label="reference")
        label, curve = curves_by_m[m]
        c = np.vstack([curve, curve[:1]])
        ax.plot(c[:, 0], c[:, 1], color="red", lw=1.1, label=label)
        xy, _ = sample.nodes(m)
        ax.plot(xy[:, 0], xy[:, 1], "k.", ms=4, alpha=0.8, label=f"nodes (m={m})")
        met = (metric_by_m or {}).get(m)
        ax.set_title(f"m={m}" + (f"\n{met}" if met else ""), fontsize=8)
        ax.set_xticks([]); ax.set_yticks([])
        if k == 0:
            ax.legend(fontsize=6, loc="lower left")
    for k in range(n, nrows * ncols):
        axes[k // ncols][k % ncols].axis("off")
    fig.suptitle(title or f"{sample.sample_id} — reconstruction overlays", fontsize=11)
    return _save(fig, path)


def fig_method_side_by_side(sample, curves, path, labels=None, annotation=None):
    """One row: reference, each method's curve, and the |error| heat strip."""
    from metrics import point_to_polyline_distance   # local import: optional dependency
    keys = list(curves)
    ncol = 2 + len(keys)
    fig, axes = plt.subplots(1, ncol, figsize=(3.1 * ncol, 3.4), squeeze=False)
    img = sample.image()
    for ax in axes[0]:
        if img is not None:
            ax.imshow(img)
        ax.set_xticks([]); ax.set_yticks([])
    ref = sample.contour
    axes[0][0].plot(np.append(ref[:, 0], ref[0, 0]), np.append(ref[:, 1], ref[0, 1]),
                    color="red", lw=1.4)
    axes[0][0].set_title("A reference contour", fontsize=9)
    for j, key in enumerate(keys):
        c = curves[key]
        cc = np.vstack([c, c[:1]])
        axes[0][j + 1].plot(cc[:, 0], cc[:, 1], color="#1f4e79", lw=1.2)
        m_node = int(key) if isinstance(key, (int, np.integer)) else None
        if m_node:
            try:
                xy, _t = sample.nodes(m_node)
                axes[0][j + 1].plot(xy[:, 0], xy[:, 1], "k.", ms=4)
            except (FileNotFoundError, ValueError):
                pass
        axes[0][j + 1].set_title((labels or {}).get(key, str(key)), fontsize=9)
        d = point_to_polyline_distance(c, ref, closed=True)
        hm = axes[0][j + 1].scatter(c[:, 0], c[:, 1], c=d, s=2, cmap="viridis",
                                    vmin=0, vmax=max(np.percentile(d, 99), 1e-9))
        # error strip in the last column for the first method only
    err = point_to_polyline_distance(curves[keys[0]], ref, closed=True)
    axes[0][-1].scatter(curves[keys[0]][:, 0], curves[keys[0]][:, 1], c=err, s=3,
                        cmap="inferno", vmin=0, vmax=max(np.percentile(err, 99), 1e-9))
    axes[0][-1].set_title(f"|error| px, {keys[0] if not isinstance(keys[0], tuple) else ''}"
                          f"\nmean={err.mean():.2f} max={err.max():.2f}", fontsize=9)
    fig.suptitle(annotation or f"{sample.sample_id} — reconstruction vs reference", fontsize=11)
    return _save(fig, path)


def fig_failure_cases(rows, path, title="Reliability warnings / failures"):
    """Scatter of validity outcomes; empty case is drawn as an explicit 'none observed'."""
    df = pd.DataFrame(rows)
    fig, ax = plt.subplots(figsize=(7.2, 4.2))
    if df.empty:
        ax.text(0.5, 0.5, "no failure cases", ha="center", va="center")
        ax.set_axis_off()
        return _save(fig, path)
    flagged = df[df["validity_status"] != "valid"]
    counts = df.groupby(["method", "validity_status"]).size().unstack(fill_value=0)
    counts.plot.bar(ax=ax, colormap="viridis")
    ax.set_ylabel("number of settings")
    ax.set_title(f"{title}\nflagged settings: {len(flagged)} / {len(df)}", fontsize=10)
    ax.tick_params(axis="x", labelsize=8)
    ax.grid(alpha=0.3, axis="y", ls=":")
    return _save(fig, path)


def fig_stability(stab, path):
    """q-doubling and R-doubling sensitivity for the three selected vehicles."""
    df = pd.DataFrame(stab)
    fig, axes = plt.subplots(1, 2, figsize=(11.4, 4.3))
    for ax, col, lab in ((axes[0], "delta_distance_norm_abs", "|Δ(E_sym/D)|"),
                         (axes[1], "delta_iou_abs", "|Δ IoU|")):
        for kind, g in df.groupby("refinement"):
            piv = g.pivot_table(index=["sample_id", "m"], columns="method", values=col)
            for method in piv.columns:
                xs = np.arange(len(piv))
                ax.plot(xs, piv[method].to_numpy(), "-o", ms=4,
                        label=f"{kind} · {method.split('_')[0]}")
            if col == "delta_distance_norm_abs":
                thr = g["tol_distance"].max()
                ax.axhline(thr, color="k", ls="--", lw=1,
                           label=f"tolerance max(1e-4, 2%)")
            else:
                ax.axhline(g["tol_iou"].max(), color="k", ls="--", lw=1,
                           label="tolerance 1e-3")
        ax.set_yscale("log")
        ax.set_xticks(np.arange(df['sample_id'].nunique() * df['m'].nunique()))
        ax.set_xticklabels([f"{s.replace('tud_','')}\nm={int(m)}" for s, m in
                            df[["sample_id", "m"]].drop_duplicates().itertuples(index=False)],
                           fontsize=7)
        ax.set_ylabel(lab)
        ax.set_title(f"evaluation-density sensitivity: {lab}", fontsize=10)
        ax.grid(alpha=0.3, ls=":")
        ax.legend(fontsize=6.5)
    fig.suptitle("Numerical evaluation stability: doubling q, then doubling R", fontsize=11)
    return _save(fig, path)


def fig_flagged_cases(dataset, flagged_rows, curves, path, max_panels=6,
                      title="Reliability-flagged settings (metrics retained, nothing discarded)"):
    """One panel per flagged setting; points outside the image are marked with stars.

    `flagged_rows`: iterable of dicts/DataFrame rows with sample_id, method, m,
    distance_normalized, iou, val_bbox_expansion_px, out_of_bounds.
    `curves`: {(sample_id, method, m): (q, 2) pixel array}.
    """
    rows = [r for r in flagged_rows][:max_panels]
    if not rows:
        fig, ax = plt.subplots(figsize=(5, 2.2))
        ax.text(0.5, 0.5, "no flagged settings in this run", ha="center", va="center")
        ax.set_axis_off()
        return _save(fig, path)
    fig, axes = plt.subplots(1, len(rows), figsize=(4.3 * len(rows), 3.6), squeeze=False)
    for ax, r in zip(axes[0], rows):
        sid, method, m = r["sample_id"], r["method"], int(r["m"])
        s = dataset[sid]
        img = s.image()
        if img is not None:
            ax.imshow(img)
        else:
            ax.imshow(s.mask_ext, cmap="gray")
        ref = s.contour
        ax.plot(np.append(ref[:, 0], ref[0, 0]), np.append(ref[:, 1], ref[0, 1]),
                color="lime", lw=1.3, label="reference")
        curve = curves.get((sid, method, m))
        if curve is None:
            ax.set_title(f"{sid}\n{method} m={m} (curve not in memory)", fontsize=8)
            continue
        c = np.vstack([curve, curve[:1]])
        ax.plot(c[:, 0], c[:, 1], color="red", lw=1.0, label="reconstruction")
        xy, _ = s.nodes(m)
        ax.plot(xy[:, 0], xy[:, 1], "k.", ms=4, label="nodes")
        h, w = s.image_shape
        for v, axis in ((w - 1, "x"), (0, "x"), (h - 1, "y"), (0, "y")):
            (ax.axvline if axis == "x" else ax.axhline)(v, color="0.25", ls=":", lw=1.2)
        out = (curve[:, 0] > w - 1) | (curve[:, 0] < 0) | (curve[:, 1] > h - 1) | (curve[:, 1] < 0)
        if out.any():
            ax.plot(curve[out, 0], curve[out, 1], "b*", ms=10,
                    label=f"outside image ({int(out.sum())})")
        ax.set_title(f"{sid} · {method}\nm={m} · E/D={r['distance_normalized']:.5f} · "
                     f"IoU={r['iou']:.4f}\n"
                     f"bbox expansion {r.get('val_bbox_expansion_px', float('nan')):.2f}px",
                     fontsize=8)
        ax.legend(fontsize=6, loc="lower left")
        ax.set_xticks([])
        ax.set_yticks([])
    fig.suptitle(title, fontsize=10, y=0.99)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    return _save(fig, path)
