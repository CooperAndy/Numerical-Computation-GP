import unittest

from experiments.cost import benchmark_cases, operation_counts


def direct_lu_count(m):
    total = 0
    for k in range(m - 1):
        remaining = m - k - 1
        for _ in range(remaining):
            total += 1 + 2 * remaining
    return total


class CostCountTests(unittest.TestCase):
    def test_closed_form_matches_loop(self):
        for m in (1, 2, 4, 16, 256):
            self.assertEqual(operation_counts(m)["lu_elimination_arithmetic"],
                             direct_lu_count(m))

    def test_two_rhs_formula(self):
        for m in (1, 4, 64):
            self.assertEqual(operation_counts(m)["two_rhs_triangular_arithmetic"],
                             4 * m * m - 2 * m)

    def test_overlapping_scans_are_benchmarked_once(self):
        config = {
            "m_values": [16, 32, 64, 128, 256],
            "analytic_q": 16384,
            "q_scan_fixed_m": 64,
            "q_values": [512, 1024, 2048, 4096, 8192, 16384],
        }
        cases = benchmark_cases(config)
        self.assertEqual(len(cases), 10)
        self.assertEqual(cases.count((64, 16384)), 1)


if __name__ == "__main__":
    unittest.main()
