import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from src.adapters import METHOD_E, reconstruct_e, save_prediction


class AdapterTests(unittest.TestCase):
    def test_save_sidecar_matches_d_contract(self):
        t = np.arange(4) / 4.0
        points = np.array([[1, 0], [0, 1], [-1, 0], [0, -1]], dtype=float)
        curve = reconstruct_e(points, t, 32)
        with tempfile.TemporaryDirectory() as directory:
            npy, side = save_prediction(
                directory, sample_id="demo", method=METHOD_E, m=4, curve_xy=curve, q=32
            )
            self.assertTrue(npy.is_file())
            metadata = json.loads(Path(side).read_text(encoding="utf-8"))
            self.assertEqual(metadata["sample_id"], "demo")
            self.assertEqual(metadata["coordinate_system"], "pixel")
            self.assertEqual(metadata["status"], "ok")
            self.assertEqual(metadata["shape"], [32, 2])


if __name__ == "__main__":
    unittest.main()
