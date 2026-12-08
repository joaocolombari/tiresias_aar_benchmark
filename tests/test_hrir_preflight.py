from pathlib import Path

import h5py
import numpy as np

from aar_benchmark.hrir_preflight import _check_groups, inspect_sofa, lateralization_check
from aar_benchmark.models import HrirConfiguration


def _synthetic_sofa(path: Path, swap: bool = False) -> Path:
    rate = 44100
    azimuths = np.arange(0.0, 360.0, 2.0)
    ir = np.zeros((len(azimuths), 2, 64))
    for index, azimuth in enumerate(azimuths):
        lateral = np.sin(np.deg2rad(azimuth))  # +1 at SOFA +90 deg (left)
        near, far = (0, 1) if lateral >= 0 else (1, 0)
        ir[index, near, 10] = 1.0
        ir[index, far, 10 + int(round(30 * abs(lateral)))] = 10 ** (-12 * abs(lateral) / 20)
    if swap:
        ir = ir[:, ::-1, :]
    with h5py.File(path, "w") as handle:
        handle["Data.IR"] = ir
        handle["Data.SamplingRate"] = np.array([rate], dtype=float)
        handle["SourcePosition"] = np.stack([azimuths, np.zeros_like(azimuths), np.full_like(azimuths, 1.7)], axis=1)
        handle["ReceiverPosition"] = np.array([[0.0, 0.07, 0.0], [0.0, -0.07, 0.0]])
    return path


def test_lateralization_passes_and_detects_swapped_receivers(tmp_path):
    good = _synthetic_sofa(tmp_path / "good.sofa")
    assert lateralization_check(good, (0, 1))["passed"]
    assert not lateralization_check(good, (1, 0))["passed"]
    swapped = _synthetic_sofa(tmp_path / "swapped.sofa", swap=True)
    assert not lateralization_check(swapped, (0, 1))["passed"]


def test_inspect_reports_receiver_sides(tmp_path):
    description = inspect_sofa(_synthetic_sofa(tmp_path / "good.sofa"))
    assert description["ir_shape_mrn"] == (180, 2, 64)
    assert [r["side_from_y"] for r in description["receivers"]] == ["left", "right"]
    assert description["horizontal_plane_azimuth_step_deg"] == 2.0


def test_hbk_group_requires_single_hats_and_bte(tmp_path):
    sofa = tmp_path / "x.sofa"
    ears = HrirConfiguration("HBK", "ears", sofa, (0, 1), ("cross_hats_intra", "hbk_microphone"))
    bte = HrirConfiguration("HBK", "bte_front", sofa, (2, 3), ("hbk_microphone",))
    report = {"passed": True}
    _check_groups((ears, bte), report)
    assert report["passed"] and report["group_problems"] == []
    report = {"passed": True}
    _check_groups((ears,), report)
    assert not report["passed"]
    other = HrirConfiguration("KEMAR", "bte_front", sofa, (2, 3), ("hbk_microphone",))
    report = {"passed": True}
    _check_groups((ears, other), report)
    assert not report["passed"]
