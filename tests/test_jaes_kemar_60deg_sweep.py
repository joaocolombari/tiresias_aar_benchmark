"""Geometry, native delay and rendering invariants on a tiny synthetic SOFA."""
import importlib.util
import csv
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import h5py
import numpy as np
import soundfile as sf


script_dir = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(script_dir))
script = script_dir / "jaes_kemar_60deg_sweep.py"
spec = importlib.util.spec_from_file_location("jaes_kemar_60deg_sweep", script)
sweep = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sweep)


class KEMAR60SweepTests(unittest.TestCase):
    def test_global_delay_origin_and_measured_coordinates(self):
        with tempfile.TemporaryDirectory() as temp:
            sofa = Path(temp) / "mini.sofa"
            with h5py.File(sofa, "w") as f:
                src = f.create_dataset("SourcePosition", data=[
                    [30., 0., 1.7], [330., 0., 1.7], [90., 0., 1.7],
                    [30., 10., 1.7]])
                src.attrs["Type"] = "spherical"
                src.attrs["Units"] = "degree, degree, metre"
                rec = f.create_dataset("ReceiverPosition", data=[
                    [0, 0.1, 0], [0, -0.1, 0]])
                rec.attrs["Type"] = "cartesian"
                f.create_dataset("Data.SamplingRate", data=[44100.])
                ir = np.zeros((4, 2, 3), dtype=np.float64)
                ir[:, :, 0] = 1
                f.create_dataset("Data.IR", data=ir)
                delay = f.create_dataset("Data.Delay", data=[
                    [1, 2], [0, 0], [3, 3], [9, 9]])
                delay.attrs["Units"] = "samples"
            hrirs, meta = sweep.horizontal_hrirs(sofa)
            self.assertEqual(sorted(hrirs), [-30., 30., 90.])
            self.assertEqual(meta["receiver_indices_LR"], [0, 1])
            self.assertEqual(sweep.matched_direction(sweep.wrap(30 - 60), hrirs), -30.)
            self.assertEqual([item["delay_samples_LR"] for item in meta["source_positions"]],
                             [[0., 0.], [1., 2.], [3., 3.]])
            self.assertEqual(int(np.argmax(hrirs[30.][0])), 1)
            self.assertEqual(int(np.argmax(hrirs[30.][1])), 2)
            self.assertEqual(int(np.argmax(hrirs[-30.][0])), 0)

    def test_binaural_oracle_matches_one_scene_pilot_at_anchor(self):
        from jaes_oracle_pilot import render_oracle, tir_per_ear

        # Different ear responses and lengths force explicit padding/alignment.
        speech_a = np.array([0., 1., 0., 0.], dtype=float)
        speech_b = np.array([0., 2., 0., 0.], dtype=float)
        a, b = sweep.padded_images(speech_a, speech_b, 0.5,
                                   (np.array([0., 1.]), np.array([1.])),
                                   (np.array([1.]), np.array([0., 1.])))
        self.assertEqual(a.shape, b.shape)
        ga_db = sweep.gaussian_gain_db(30, 30, 30, 10)
        gb_db = sweep.gaussian_gain_db(-30, 30, 30, 10)
        ga, gb = 10**(ga_db / 20), 10**(gb_db / 20)
        direct, oracle = render_oracle(a, b, ga, gb)
        np.testing.assert_allclose(oracle, ga * a + gb * b, atol=1e-12)
        baseline = np.array(tir_per_ear(a, b))
        outcome = np.array(tir_per_ear(ga * a, gb * b))
        np.testing.assert_allclose(outcome - baseline, ga_db - gb_db, atol=1e-11)
        self.assertEqual(direct.shape[1], 2)

    def test_missing_angle_rejected_instead_of_interpolated(self):
        with self.assertRaisesRegex(ValueError, "expected one measured HRIR"):
            sweep.matched_direction(31, {30.: object(), 32.: object()})

    def test_one_angle_pipeline_writes_aligned_stereo_float_audio(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            sofa = root / "mini.sofa"
            positions = np.array([[az, 0, 1.7] for az in range(0, 360, 2)], dtype=float)
            with h5py.File(sofa, "w") as f:
                src = f.create_dataset("SourcePosition", data=positions)
                src.attrs["Type"] = "spherical"
                src.attrs["Units"] = "degree, degree, metre"
                rec = f.create_dataset("ReceiverPosition", data=[[0, 0.1, 0], [0, -0.1, 0]])
                rec.attrs["Type"] = "cartesian"
                f.create_dataset("Data.SamplingRate", data=[44100.])
                ir = np.zeros((180, 2, 4))
                ir[:, 0, 0] = 1.
                ir[:, 1, 1] = 0.8
                f.create_dataset("Data.IR", data=ir)
                delay = f.create_dataset("Data.Delay", data=np.zeros((180, 2)))
                delay.attrs["Units"] = "samples"
            ears = root / "ears"
            for speaker, freq in (("p001", 400), ("p002", 700)):
                folder = ears / speaker
                folder.mkdir(parents=True)
                t = np.arange(48000) / 48000
                sf.write(folder / "speech.wav", 0.1 * np.sin(2 * np.pi * freq * t), 48000)
            args = SimpleNamespace(speaker_a="p001", speaker_b="p002", seconds=1.0,
                                   yaw_deg=30, signed_separation_deg=60,
                                   sigmas=[30.], maximum_db=10.,
                                   output=root / "run", sofa=sofa, ears_root=ears,
                                   distance_m=1.7, azimuths_a=[30],
                                   save_azimuths_a=[30])
            with patch.object(sweep, "EXPECTED_KEMAR_MD5", sweep.checksum(sofa, "md5")):
                report = sweep.run(args)
            self.assertEqual(report["rows"], 1)
            with (args.output / "results.csv").open(newline="", encoding="utf-8") as file:
                row = next(csv.DictReader(file))
            self.assertEqual((float(row["source_A_deg"]), float(row["source_B_deg"])),
                             (30., -30.))
            self.assertAlmostEqual(float(row["delta_TIR_dB"]), 8.646647167633935)
            folder = args.output / "audio_checks" / "A_p030_B_m030"
            a, sample_rate = sf.read(folder / "source_A.wav")
            b, _ = sf.read(folder / "source_B.wav")
            direct, _ = sf.read(folder / "direct.wav")
            oracle, _ = sf.read(folder / "oracle_sigma_30.wav")
            self.assertEqual(sample_rate, 44100)
            np.testing.assert_allclose(direct, a + b, atol=1e-7)
            ga = 10 ** (float(row["gain_A_dB"]) / 20)
            gb = 10 ** (float(row["gain_B_dB"]) / 20)
            np.testing.assert_allclose(oracle, ga * a + gb * b, atol=1e-7)


if __name__ == "__main__":
    unittest.main()
