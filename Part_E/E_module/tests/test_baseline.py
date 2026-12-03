import unittest

import numpy as np

from src.baseline import fit_periodic_linear, reconstruct_periodic_linear


class PeriodicLinearTests(unittest.TestCase):
    def setUp(self):
        self.t = np.arange(4, dtype=np.float64) / 4.0
        self.points = np.array([[1, 0], [0, 1], [-1, 0], [0, -1]], dtype=np.float64)

    def test_hand_computed_diamond(self):
        curve = fit_periodic_linear(self.t, self.points)
        np.testing.assert_allclose(curve.evaluate([0.125, 0.875]),
                                   [[0.5, 0.5], [0.5, -0.5]], atol=0, rtol=0)

    def test_interpolates_every_node(self):
        curve = fit_periodic_linear(self.t, self.points)
        np.testing.assert_allclose(curve.evaluate(self.t), self.points, atol=0, rtol=0)

    def test_periodic_endpoint_and_scalar(self):
        curve = fit_periodic_linear(self.t, self.points)
        np.testing.assert_array_equal(curve.evaluate(0.0), curve.evaluate(1.0))
        self.assertEqual(curve.evaluate(0.0).shape, (2,))

    def test_matches_independent_numpy_reference(self):
        query = np.arange(97, dtype=np.float64) / 97.0
        closed_t = np.r_[self.t, 1.0]
        closed_points = np.vstack((self.points, self.points[0]))
        expected = np.column_stack([
            np.interp(query, closed_t, closed_points[:, 0]),
            np.interp(query, closed_t, closed_points[:, 1]),
        ])
        actual = fit_periodic_linear(self.t, self.points).evaluate(query)
        np.testing.assert_allclose(actual, expected, atol=1e-15, rtol=0)

    def test_official_output_contract(self):
        output = reconstruct_periodic_linear(self.points, self.t, 4096)
        self.assertEqual(output.shape, (4096, 2))
        self.assertEqual(output.dtype, np.float64)
        self.assertFalse(np.array_equal(output[0], output[-1]))

    def test_shifted_period(self):
        shifted = fit_periodic_linear(self.t + 0.3, self.points)
        np.testing.assert_allclose(shifted.evaluate([0.3, 1.3]),
                                   [self.points[0], self.points[0]], atol=0, rtol=0)

    def test_invalid_inputs(self):
        invalid = [
            (self.t[:2], self.points[:2]),
            (self.t[::-1], self.points),
            (self.t, self.points[:, 0]),
            (self.t, np.vstack((self.points[:-1], self.points[0]))),
            (self.t, self.points * np.nan),
        ]
        for knots, points in invalid:
            with self.subTest(knots=np.shape(knots), points=np.shape(points)):
                with self.assertRaises(ValueError):
                    fit_periodic_linear(knots, points)
        curve = fit_periodic_linear(self.t, self.points)
        with self.assertRaises(ValueError):
            curve.evaluate([0.2, 0.1])


if __name__ == "__main__":
    unittest.main()
