"""Fast C unit checks, separate from full experiments.

AI assistance (OpenAI GPT-6, 2026-11-17); independently review results.
"""
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
from experiments.analytic import ellipse,periodic_linear,midpoint_query,observed_order
from experiments.independent_validation import independently_assemble_system
from project_paths import configure_b_path


class AnalyticalSanity(unittest.TestCase):
    def test_ellipse_periodic(self):
        q=np.array([0,.25,.5,.75,1.0])
        np.testing.assert_allclose(ellipse(q),np.array([[2,0],[0,1],[-2,0],[0,-1],[2,0]]),atol=1e-14)

    def test_midpoint_queries_are_off_nodes(self):
        u=midpoint_query(16384)
        self.assertTrue(np.all((u*128) % 1 != 0))

    def test_periodic_linear_diamond_and_last_segment(self):
        t=np.arange(4)/4
        p=np.array([[1,0],[0,1],[-1,0],[0,-1]])
        x=periodic_linear(t,p,np.array([.125,.875]))
        np.testing.assert_allclose(x,[[.5,.5],[.5,-.5]],atol=1e-14)

    def test_ascending_order_relation(self):
        self.assertAlmostEqual(observed_order(16,1),4)

    def test_independent_matrix_uniform_diamond(self):
        t=np.arange(4)/4
        p=np.array([[1,0],[0,1],[-1,0],[0,-1]])
        A,b=independently_assemble_system(t,p)
        np.testing.assert_allclose(A,np.array([[1,.25,0,.25],[.25,1,.25,0],[0,.25,1,.25],[.25,0,.25,1]]))
        np.testing.assert_allclose(b,-48*p,atol=1e-14)

    def test_B_core_detected(self):
        # Requires normal GP/C + GP/B_Delivery_to_D sibling layout.
        try:
            from project_paths import DEFAULT_B_ROOT
            configure_b_path()
        except FileNotFoundError as e:
            self.skipTest(f'B sibling not available: {e}')
        from src.periodic_spline import fit_periodic_spline
        t=np.arange(8)/8
        s=fit_periodic_spline(t,ellipse(t))
        np.testing.assert_allclose(s.evaluate(t),ellipse(t),atol=1e-12,rtol=0)


if __name__=='__main__':
    unittest.main()
