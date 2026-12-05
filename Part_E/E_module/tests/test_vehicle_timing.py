import unittest

from experiments.vehicle_timing import build_summary, validate_raw
from src.adapters import METHOD_B, METHOD_E


def fake_row(sample_id, method, m, repeat, elapsed, distance):
    row = {
        "sample_id": sample_id, "method": method, "m": m, "q": 4096,
        "R": 2048, "repeat": repeat, "distance_normalized": distance,
        "iou": 0.99, "validity_status": "valid", "metrics_status": "ok",
    }
    for field in (
        "read_inputs_ns", "preprocess_ns", "fit_total_ns", "evaluate_ns",
        "output_ns", "metrics_ns", "producer_total_ns", "end_to_end_total_ns",
    ):
        row[field] = elapsed
    return row


class VehicleTimingTests(unittest.TestCase):
    def test_summary_preserves_vehicle_grain(self):
        rows = []
        for sample in ("a", "b"):
            for repeat in (1, 2):
                rows.append(fake_row(sample, METHOD_B, 16, repeat, repeat * 1000, 0.1))
        summary = build_summary(rows)
        self.assertEqual(len(summary), 1)
        self.assertEqual(summary[0]["n_vehicles"], 2)
        self.assertEqual(summary[0]["n_repeats"], 2)
        self.assertAlmostEqual(summary[0]["mean_distance_normalized"], 0.1)

    def test_duplicate_keys_are_rejected(self):
        rows = [fake_row("a", METHOD_E, 16, 1, 1000, 0.1)]
        rows.append(dict(rows[0]))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            validate_raw(rows, sample_count=1, m_values=(16,), repeats=1)


if __name__ == "__main__":
    unittest.main()
