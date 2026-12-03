"""Pure signal-model checks; integration with EARS and SOFA runs on the RTX."""
import importlib.util
from pathlib import Path
import unittest

import numpy as np


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "jaes_oracle_pilot.py"
spec = importlib.util.spec_from_file_location("jaes_oracle_pilot", SCRIPT)
pilot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pilot)


class OraclePilotTests(unittest.TestCase):
    def test_unity_and_oracle_tir(self):
        rng = np.random.default_rng(102)
        a = rng.normal(size=(300, 2))
        b = rng.normal(size=(300, 2))
        direct, unity = pilot.render_oracle(a, b, 1.0, 1.0)
        np.testing.assert_array_equal(unity, direct)
        ga = pilot.attention_gain(30, 30, 30, 10)
        gb = pilot.attention_gain(30, -30, 30, 10)
        _, oracle = pilot.render_oracle(a, b, ga, gb)
        np.testing.assert_allclose(oracle, ga * a + gb * b)
        gain = np.array(pilot.tir_per_ear(ga * a, gb * b)) - pilot.tir_per_ear(a, b)
        np.testing.assert_allclose(gain, 20 * np.log10(ga / gb), atol=1e-10)

    def test_relative_delay_preserved(self):
        h = np.array([1.0, 0.0, 0.0])
        delayed = pilot._delayed_hrir(h, 1.0)
        self.assertEqual(int(np.argmax(delayed)), 1)
        self.assertAlmostEqual(float(delayed.sum()), 1.0)

    def test_reject_wrong_shapes(self):
        with self.assertRaises(ValueError):
            pilot.render_oracle(np.zeros((10, 2)), np.zeros((10, 1)), 1, 1)


if __name__ == "__main__":
    unittest.main()
