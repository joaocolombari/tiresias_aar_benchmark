"""Check actual SOFA selection, coordinate framing and the analytic baseline."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

import h5py
import numpy as np


script = Path(__file__).resolve().parents[1] / "scripts" / "jaes_geometry_audit.py"
spec = importlib.util.spec_from_file_location("jaes_geometry_audit", script)
geometry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(geometry)


class GeometryAuditTests(unittest.TestCase):
    def test_sofa_coverage_is_measured_not_assumed(self):
        with tempfile.TemporaryDirectory() as d:
            sofa = Path(d) / "small.sofa"
            with h5py.File(sofa, "w") as f:
                source = f.create_dataset("SourcePosition", data=[
                    [30, 0, 1.7], [330, 0, 1.7], [70, 0, 1.7],
                    [10, 0, 1.7], [45, 30, 1.7], [40, 0, 3.0]])
                source.attrs["Type"] = "spherical"
                source.attrs["Units"] = "degree, degree, metre"
            measured = geometry.measured_azimuths(sofa, 1.7)
            self.assertEqual(measured, [-30.0, 10.0, 30.0, 70.0])
            rows, missing = geometry.evaluate_grid(
                measured, separations=[60], midpoints=[0, 40, 90], sigmas=[30],
                yaw_absolute=[0], yaw_offsets_a=[0])
            self.assertEqual(len(rows), 4)  # Two valid pairs, two yaw definitions.
            self.assertEqual(len(missing), 1)
            self.assertEqual((missing[0]["available_A"], missing[0]["available_B"]),
                             (False, False))

    def test_oracle_tir_matches_existing_pilot(self):
        rows, missing = geometry.evaluate_grid(
            [-30, 30], [60], [0], [30], yaw_absolute=[], yaw_offsets_a=[0])
        self.assertFalse(missing)
        self.assertAlmostEqual(rows[0]["delta_TIR_oracle_dB"],
                               10 * (1 - np.exp(-2)), places=11)
        self.assertAlmostEqual(rows[0]["delta_TIR_oracle_dB"], 8.646647167633935)

    def test_coordinate_rotation_preserves_physical_gain(self):
        original = (10, 70, 0)  # A, B, head yaw in the original frame.
        rotated = tuple(geometry.wrap(angle - 40) for angle in original)
        for sigma in (10, 30, 60):
            for source in (0, 1):
                self.assertAlmostEqual(
                    geometry.gaussian_gain_db(original[source], original[2], sigma),
                    geometry.gaussian_gain_db(rotated[source], rotated[2], sigma))
        self.assertEqual(geometry.candidate_pair(40, 60), (70, 10))

    def test_fixed_head_reveals_absolute_position(self):
        measured = [-30, 10, 30, 70]
        rows, _ = geometry.evaluate_grid(
            measured, [60], [0, 40], [30], yaw_absolute=[0], yaw_offsets_a=[])
        self.assertAlmostEqual(rows[0]["delta_TIR_oracle_dB"], 0)
        self.assertNotAlmostEqual(rows[1]["delta_TIR_oracle_dB"], 0)

    def test_target_alignment_narrower_sigma_is_monotone_in_oracle_tir(self):
        gains = [geometry.gaussian_gain_db(30, 30, sigma)
                 - geometry.gaussian_gain_db(-30, 30, sigma)
                 for sigma in (10, 30, 60)]
        self.assertGreater(gains[0], gains[1])
        self.assertGreater(gains[1], gains[2])


if __name__ == "__main__":
    unittest.main()
