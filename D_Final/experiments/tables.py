"""Unchanged official table schema and aggregation code extracted from D_Final."""

import pandas as pd

RAW_COLUMNS = ["sample_id", "method", "m", "q", "R", "evaluated_in",
               "distance_px", "distance_normalized",
               "iou", "self_intersection", "out_of_bounds", "validity_status",
               "failure_reason", "reliability_warning", "warnings", "max_deviation_px",
               "mean_ref_to_pred_px", "mean_pred_to_ref_px", "raster_area",
               "reference_area", "n_curve_points", "coordinate_system",
               "distance_computable", "iou_computable", "metrics_status",
               "val_area_px2", "val_signed_area_px2", "val_bbox_expansion_px",
               "val_area_ratio_vs_reference", "val_closure_gap_px",
               "val_closing_edge_px", "val_closure_is_suspicious",
               "val_n_crossings", "val_n_tangencies", "val_n_duplicate_consecutive",
               "val_min_segment_px", "val_max_deviation_px", "eval_time_s"]

def clean_row(r: dict) -> dict:
    out = {k: r.get(k, r.get(f"val_{k}")) for k in RAW_COLUMNS}
    out["warnings"] = ";".join(r.get("warnings") or [])
    return out

def summarise(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    g = df.groupby(["method", "m"], dropna=False)
    summ = g.apply(lambda x: pd.Series({
        "n_settings": len(x),
        "n_vehicles": x["sample_id"].nunique(),
        "mean_distance_px": x["distance_px"].mean(),
        "std_distance_px": x["distance_px"].std(ddof=1),
        "mean_distance_normalized": x["distance_normalized"].mean(),
        "std_distance_normalized": x["distance_normalized"].std(ddof=1),
        "median_distance_normalized": x["distance_normalized"].median(),
        "mean_iou": x["iou"].mean(),
        "std_iou": x["iou"].std(ddof=1),
        "min_iou": x["iou"].min(),
        "n_valid": int((x["validity_status"] == "valid").sum()),
        "n_valid_with_warnings": int((x["validity_status"] == "valid_with_warnings").sum()),
        "n_invalid": int((x["validity_status"] == "invalid").sum()),
        "n_metrics_na": int((x["metrics_status"] == "NA").sum()),
        "n_self_intersection": int((x["self_intersection"] == True).sum()),  # noqa: E712
        "n_out_of_bounds": int((x["out_of_bounds"] == True).sum()),          # noqa: E712
        "n_failures": int((x["validity_status"] == "invalid").sum()
                          + (x["metrics_status"] == "NA").sum()),
        "failure_rate": (int((x["validity_status"] == "invalid").sum()
                             + (x["metrics_status"] == "NA").sum()) / max(1, len(x))),
    }), include_groups=False).reset_index()
    return summ, None
