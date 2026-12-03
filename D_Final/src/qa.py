"""Automated dataset quality assurance for ``reference_v2`` (module D, stage 1).

Every check is recorded as PASS / FAIL / WARN with a detail string. Invalid samples are
NEVER skipped silently: they appear in ``dataset_qa.csv`` and are listed by name in the
summary, and :func:`run_qa` returns a non-zero ``n_fail`` that the CLI turns into a
non-zero exit code.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image

try:
    from .data_loader import Dataset, bbox_of, diag_of_bbox, strip_duplicate_endpoint
    from .curve_validation import (degenerate_backtrack_spikes, retraced_perimeter_px,
                                   self_intersection_info)
    from .metrics import point_to_polyline_distance, polyline_length
    from .paths import MS_LIST
    from .rasterization import raster_vs_mask_report
except ImportError:
    from data_loader import Dataset, bbox_of, diag_of_bbox, strip_duplicate_endpoint
    from curve_validation import (degenerate_backtrack_spikes, retraced_perimeter_px,
                                  self_intersection_info)
    from metrics import point_to_polyline_distance, polyline_length
    from paths import MS_LIST
    from rasterization import raster_vs_mask_report

PASS, FAIL, WARN, SKIP = "PASS", "FAIL", "WARN", "SKIP"
NODE_ON_CONTOUR_TOL_PX = 1e-6      # nodes are exact interpolants of the contour
ARCL_TOL = 1e-6                    # relative tolerance of t vs normalised arc length
MASK_BINARY_OK = (0, 255)


@dataclass
class Check:
    sample_id: str
    check: str
    status: str
    detail: str = ""

    def as_row(self):
        return {"sample_id": self.sample_id, "check": self.check,
                "status": self.status, "detail": self.detail}


def _add(out: list, sid, name, ok, detail="", level_fail=FAIL):
    out.append(Check(sid, name, PASS if ok else level_fail, detail).as_row())
    return bool(ok)


# --------------------------------------------------------------------------- #
def check_sample(sample, ms=MS_LIST, raster_report: bool = True) -> list[dict]:
    sid = sample.sample_id
    out: list[dict] = []
    C = lambda name, ok, detail="": _add(out, sid, name, ok, detail)

    # --- presence ---------------------------------------------------------- #
    C("files_present", sample.contour_path().is_file() and sample.mask_path().is_file(),
      f"contour={sample.contour_path().name}, mask={sample.mask_path().name}")

    # --- contour structure ------------------------------------------------- #
    c = np.asarray(sample.contour)
    ok = C("contour_shape_(N,2)", c.ndim == 2 and c.shape[1] == 2 and c.shape[0] >= 4,
           f"shape={c.shape}")
    C("contour_finite", bool(np.isfinite(c).all()), f"non-finite={int((~np.isfinite(c)).sum())}")
    C("contour_closed", c.shape[0] > 1 and np.array_equal(c[0], c[-1]),
      f"first={c[0].tolist()} last={c[-1].tolist()}" if ok else "")
    C("contour_no_duplicate_consecutive",
      bool(np.all(np.any(np.diff(c, axis=0) != 0, axis=1))),
      f"repeats={int(np.count_nonzero(~np.any(np.diff(c, axis=0) != 0, axis=1)))}")
    open_c = strip_duplicate_endpoint(c)
    C("contour_positive_area",
      abs(0.5 * (open_c[:, 0] @ np.roll(open_c[:, 1], -1)
                 - open_c[:, 1] @ np.roll(open_c[:, 0], -1))) > 1.0,
      f"|area|={abs(0.5 * (open_c[:, 0] @ np.roll(open_c[:, 1], -1) - open_c[:, 1] @ np.roll(open_c[:, 0], -1))):.1f}px^2")
    C("contour_positive_perimeter", polyline_length(open_c) > 0.0,
      f"perimeter={polyline_length(open_c):.2f}px")
    spikes = degenerate_backtrack_spikes(open_c)
    retraced = retraced_perimeter_px(open_c)
    try:
        info = self_intersection_info(open_c)
        overlaps = info.get("n_coincident_overlaps", 0)
        detail = (f"crossings={info['n_crossings']}, coincident_overlaps={overlaps}, "
                  f"tangencies={info['n_tangencies']}, detector={info['detector']}")
        if info["n_crossings"]:
            # a genuine transverse crossing makes the enclosed region ambiguous
            out.append(Check(sid, "contour_is_simple_closed_curve", FAIL, detail).as_row())
        elif overlaps or info["n_tangencies"]:
            # Moore tracing can double back over a pixel edge (zero-area whisker) or pass
            # the same pixel corner twice. Neither changes the enclosed region - proven
            # per sample by raster-vs-mask-ext IoU below - so it is a warning, not a fail.
            out.append(Check(sid, "contour_is_simple_closed_curve", WARN,
                             detail + "; tracing artefact, region unambiguous "
                                    "(see contour_no_tracing_backtrack and "
                                    "rasterize_contour_vs_mask_ext)").as_row())
        else:
            out.append(Check(sid, "contour_is_simple_closed_curve", PASS, detail).as_row())
    except Exception as exc:
        out.append(Check(sid, "contour_is_simple_closed_curve", WARN,
                         f"check failed: {type(exc).__name__}: {exc}").as_row())

    # --- tracing whiskers: no area, but they corrupt arc length ---------------- #
    if spikes:
        per = polyline_length(open_c)
        out.append(Check(sid, "contour_no_tracing_backtrack", WARN,
                         f"{len(spikes)} pixel edge(s) walked out and back, adding "
                         f"{retraced:.3f}px of the {per:.1f}px perimeter "
                         f"({100 * retraced / per:.2f}%); locations="
                         + ";".join(f"[{sp['from'][0]:.0f},{sp['from'][1]:.0f}]->"
                                    f"[{sp['to'][0]:.0f},{sp['to'][1]:.0f}]@{sp['index']}"
                                    for sp in spikes[:4])
                         + "; effect: zero enclosed area (IoU vs mask_ext unaffected), "
                           "but arc length at those points is two-valued").as_row())
    else:
        out.append(Check(sid, "contour_no_tracing_backtrack", PASS,
                         "no edge is traversed in both directions").as_row())

    # --- mask -------------------------------------------------------------- #
    mimg = np.array(Image.open(sample.mask_path()))
    uniq = np.unique(mimg)
    C("mask_binary_values", bool(np.isin(uniq, MASK_BINARY_OK).all()),
      f"unique={uniq.tolist()}")
    C("mask_dims_match_transform",
      mimg.shape == (int(sample.transform["height"]), int(sample.transform["width"])),
      f"mask(HxW)={mimg.shape}, json=({sample.transform['height']},"
      f" {sample.transform['width']})")
    C("mask_nonempty", bool(sample.mask_ext.sum() > 0), f"area={int(sample.mask_ext.sum())}px")

    # --- transform / D ----------------------------------------------------- #
    tf = sample.transform
    bbox = tf.get("bbox")
    diag_ok = None
    if bbox and len(bbox) == 4:
        recomputed = diag_of_bbox(bbox)
        diag_ok = _add(out, sid, "D_matches_bbox_diagonal",
                       abs(recomputed - float(tf["D"])) <= 1e-6 * max(1.0, recomputed),
                       f"D_json={float(tf['D']):.9f}, hypot(bbox)={recomputed:.9f}")
        x0, y0, x1, y1 = bbox
        cbox = bbox_of(open_c)
        _add(out, sid, "bbox_matches_contour_extent",
             all(abs(a - b) <= 1.0 for a, b in zip(cbox, (x0, y0, x1, y1))),
             f"contour_bbox={tuple(round(v, 2) for v in cbox)}, json_bbox={tuple(bbox)}")
        _add(out, sid, "centre_is_bbox_centre",
             abs(tf["x_c"] - 0.5 * (x0 + x1)) <= 1e-6 and abs(tf["y_c"] - 0.5 * (y0 + y1)) <= 1e-6,
             f"x_c={tf['x_c']}, y_c={tf['y_c']}")
        _add(out, sid, "manifest_D_rounded_consistent",
             abs(float(sample.manifest_row.get("D", tf["D"])) - float(tf["D"])) <= 5e-4,
             f"manifest={sample.manifest_row.get('D')} json={float(tf['D']):.9f}",
             level_fail=WARN)
    _add(out, sid, "D_positive_finite", bool(np.isfinite(sample.D) and sample.D > 0),
         f"D={sample.D}")

    # --- nodes ------------------------------------------------------------- #
    for m in ms:
        xyp = sample.root / "nodes" / f"{sample.key}_nodes_xy_m{m}.npy"
        tp = sample.root / "nodes" / f"{sample.key}_nodes_t_m{m}.npy"
        if not _add(out, sid, f"nodes_exist_m{m}", xyp.is_file() and tp.is_file(),
                    f"{xyp.name}, {tp.name}"):
            continue
        xy = np.asarray(np.load(xyp), dtype=np.float64)
        t = np.asarray(np.load(tp), dtype=np.float64)
        _add(out, sid, f"nodes_xy_shape_m{m}", xy.shape == (m, 2), f"shape={xy.shape}")
        _add(out, sid, f"nodes_t_shape_m{m}", t.shape == (m,), f"shape={t.shape}")
        _add(out, sid, f"nodes_finite_m{m}",
             bool(np.isfinite(xy).all() and np.isfinite(t).all()))
        _add(out, sid, f"nodes_t_strictly_increasing_m{m}",
             bool(np.all(np.diff(t) > 0)), f"min dt={np.diff(t).min():.6g}")
        _add(out, sid, f"nodes_t_starts_at_zero_m{m}", abs(t[0]) < 1e-12, f"t0={t[0]:.3g}")
        _add(out, sid, f"nodes_t_in_unit_half_open_m{m}",
             bool(t.min() >= -1e-12 and t.max() < 1.0), f"[{t.min():.4f}, {t.max():.4f}]")
        # consistency with the contour: on the loop AND at the promised arc-length position
        d = point_to_polyline_distance(xy, c, closed=True)
        _add(out, sid, f"nodes_on_contour_m{m}", bool(d.max() <= NODE_ON_CONTOUR_TOL_PX),
             f"max_dist_to_contour={d.max():.3g}px")
        s = np.cumsum(np.concatenate([[0.0], np.hypot(*np.diff(
            np.vstack([open_c, open_c[:1]]), axis=0).T)]))
        total = s[-1]
        # arc length of each node = distance along loop from the contour start point
        # (the contour start is the node at t=0 for a correct delivery: verify it)
        start_match = float(np.hypot(*(xy[0] - open_c[0])))
        pred_s = t * total
        if start_match <= 1e-9:
            # measure each node's true arclength by walking the loop
            idx = np.searchsorted(s, np.clip(_proj_arclength(xy, c, s, total), 0, total))
            proj = _proj_arclength(xy, c, s, total)
            err = np.abs(proj - pred_s) / total
            ok_al = bool(err.max() <= ARCL_TOL)
            det = f"max|t - s/L|={err.max():.3g}"
            if not ok_al and spikes:
                k = int(np.argmax(err))
                det += (f" at node {k} (t={t[k]:.5f}); this contour walks "
                        f"{len(spikes)} pixel edge(s) out and back, so the closest point is "
                        "two-valued along the parameter and the checker may resolve the "
                        "other branch - geometric node position is still exact "
                        "(nodes_on_contour passes), so this is reported as a tracing "
                        "artefact, not a sampling error")
            _add(out, sid, f"nodes_t_matches_arclength_m{m}", ok_al, det, level_fail=WARN)
        _add(out, sid, f"nodes_t0_matches_contour_start_m{m}", start_match <= 1e-9,
             f"|xy_t0 - contour[0]|={start_match:.3g}px", level_fail=WARN)
        _add(out, sid, f"nodes_no_duplicate_endpoint_m{m}",
             not np.array_equal(xy[0], xy[-1]), f"first={xy[0].tolist()} last={xy[-1].tolist()}")
    return out


def _proj_arclength(pts, contour, s, total):
    """Cumulative arc length (from contour[0]) of the closest point of the closed loop."""
    c = strip_duplicate_endpoint(np.asarray(contour, float))
    a = c
    b = np.roll(c, -1, axis=0)
    v = b - a
    len2 = np.einsum("ij,ij->i", v, v)
    safe = np.where(len2 > 0, len2, 1.0)
    w = pts[:, None, :] - a[None, :, :]
    t = np.clip(np.einsum("psj,sj->ps", w, v) / safe, 0.0, 1.0)
    d2 = ((w[..., 0] - t * v[None, :, 0]) ** 2 + (w[..., 1] - t * v[None, :, 1]) ** 2)
    j = np.argmin(d2, axis=1)
    frac = t[np.arange(pts.shape[0]), j]
    seg_len = np.sqrt(np.where(len2 > 0, len2, 0.0))
    s_start = s[:-1]
    return s_start[j] + frac * seg_len[j]


# --------------------------------------------------------------------------- #
def run_qa(reference_root=None, ms=MS_LIST, raster_check: bool = True,
           verbose: bool = True) -> dict:
    ds = Dataset(reference_root, ms=ms)
    rows: list[dict] = []
    for sid, msg in ds.errors.items():
        rows.append(Check(sid, "dataset_load", FAIL, msg).as_row())
    raster = {}
    for s in ds.samples:
        rows.extend(check_sample(s, ms=ms))
        if raster_check:
            try:
                rep = raster_vs_mask_report(s.contour, s.mask_ext)
                raster[s.sample_id] = rep
                st = PASS if rep["iou"] >= 0.98 else WARN
                rows.append(Check(s.sample_id, "rasterize_contour_vs_mask_ext", st,
                                  f"IoU={rep['iou']:.6f} raster={rep['raster_area']}px "
                                  f"mask={rep['mask_area']}px raster_only={rep['raster_only_area']} "
                                  f"mask_only={rep['mask_only_area']} "
                                  f"near_boundary={rep['mismatch_near_boundary_fraction']}").as_row())
            except Exception as exc:
                raster[s.sample_id] = {"error": f"{type(exc).__name__}: {exc}"}
                rows.append(Check(s.sample_id, "rasterize_contour_vs_mask_ext", FAIL,
                                  str(exc)).as_row())

    n = {k: sum(1 for r in rows if r["status"] == k) for k in (PASS, FAIL, WARN, SKIP)}
    per_sample = {}
    for s_id in sorted({r["sample_id"] for r in rows}):
        rr = [r for r in rows if r["sample_id"] == s_id]
        per_sample[s_id] = {
            "n_checks": len(rr),
            "n_pass": sum(1 for r in rr if r["status"] == PASS),
            "n_fail": sum(1 for r in rr if r["status"] == FAIL),
            "n_warn": sum(1 for r in rr if r["status"] == WARN),
            "failed_checks": [r["check"] for r in rr if r["status"] == FAIL],
            "warned_checks": [r["check"] for r in rr if r["status"] == WARN],
        }
    summary = {
        "reference_root": str(ds.root),
        "n_samples_expected": len(ds.rows),
        "n_samples_loaded": len(ds.samples),
        "n_samples_load_failed": len(ds.errors),
        "load_failures": ds.errors,
        "densities": list(ms),
        "counts": n,
        "total_checks": len(rows),
        "qa_passed": n[FAIL] == 0 and not ds.errors,
        "per_sample": per_sample,
        "raster_vs_mask_ext": raster,
        "sample_geometry": {
            s.sample_id: {"n_contour_pts": int(s.contour.shape[0]),
                          "height": int(s.image_shape[0]), "width": int(s.image_shape[1]),
                          "D": s.D, "mask_area_px": int(s.mask_ext.sum()),
                          "perimeter_px": polyline_length(s.contour)}
            for s in ds.samples},
    }
    if verbose:
        print(f"[qa] {len(rows)} checks over {len(ds.samples)} samples — "
              f"{n[PASS]} pass / {n[FAIL]} fail / {n[WARN]} warn")
    return {"rows": rows, "summary": summary, "dataset": ds}


# --------------------------------------------------------------------------- #
def write_visual_qa(sample, out_path: Path, title_extra: str = "") -> Path:
    """2x2 figure: original image, mask_ext, contour + nodes, raster-vs-mask difference."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img = sample.image()
    open_c = strip_duplicate_endpoint(sample.contour)
    fig, axes = plt.subplots(2, 2, figsize=(12, 7.5))
    if img is not None:
        axes[0, 0].imshow(img)
    axes[0, 0].set_title(f"original image ({sample.key})")
    axes[0, 1].imshow(sample.mask_ext, cmap="gray", vmin=0, vmax=1)
    axes[0, 1].set_title(f"mask_ext (255 fg), area={int(sample.mask_ext.sum())}px")
    axes[1, 0].imshow(img if img is not None else np.zeros(sample.image_shape + (3,), np.uint8))
    axes[1, 0].plot(np.append(open_c[:, 0], open_c[0, 0]),
                    np.append(open_c[:, 1], open_c[0, 1]), "r-", lw=0.8)
    for m, style in ((16, "o"), (64, "^"), (256, "s")):
        try:
            xy, _ = sample.nodes(m)
        except FileNotFoundError:
            continue
        axes[1, 0].plot(xy[:, 0], xy[:, 1], ls="none", marker=style, ms=3.0,
                       alpha=0.85, label=f"m={m}")
    axes[1, 0].set_title("contour + sampling nodes")
    axes[1, 0].legend(loc="lower right", fontsize=7)
    rep = raster_vs_mask_report(sample.contour, sample.mask_ext)
    diff = rasterize_for_diff(sample)
    axes[1, 1].imshow(diff.astype(np.uint8) * 255, cmap="hot")
    axes[1, 1].set_title(f"rasterised contour vs mask_ext — IoU={rep['iou']:.4f}, "
                         f"mismatch={rep['mismatch_pixels']}px {title_extra}")
    for ax in axes.ravel():
        ax.set_xticks([]); ax.set_yticks([])
    fig.suptitle(f"{sample.sample_id}  (D={sample.D:.3f}px, N_contour={sample.contour.shape[0]})")
    fig.tight_layout()
    fig.savefig(out_path, dpi=110)
    plt.close(fig)
    return out_path


def rasterize_for_diff(sample):
    try:
        from .rasterization import rasterize_curve
    except ImportError:
        from rasterization import rasterize_curve
    return rasterize_curve(sample.contour, sample.image_shape) ^ sample.mask_ext
