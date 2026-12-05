from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import h5py
import numpy as np
import pandas as pd
import soundfile as sf

from aar_benchmark.config import load_config
from aar_benchmark.haspi_requirements import (
    evaluate_haspi_control_pair,
    evaluate_haspi_separator_pair,
)
from aar_benchmark.models import (
    HaspiRequirementsConfig,
    HrirConfiguration,
    SpeechItem,
    SystemRequirementsConfig,
)
from aar_benchmark.sigma_intelligibility import StylePair
from aar_benchmark.system_requirements import (
    _checkpoint_token,
    _task_mbstoi_calls,
    delayed_control,
    evaluate_control_pair,
    evaluate_leakage_pair,
    select_sdr_refinement_intervals,
    triangle_head_trajectory,
)


def _fake_mbstoi(
    clean_left: np.ndarray,
    clean_right: np.ndarray,
    degraded_left: np.ndarray,
    degraded_right: np.ndarray,
    sample_rate_hz: int,
    grid_coarseness: int,
) -> float:
    del sample_rate_hz, grid_coarseness
    clean = np.concatenate((clean_left, clean_right))
    degraded = np.concatenate((degraded_left, degraded_right))
    scale = np.dot(degraded, clean) / (np.dot(clean, clean) + 1e-12)
    residual = degraded - scale * clean
    return float(1.0 / (1.0 + np.mean(residual**2) / (np.mean(clean**2) + 1e-12)))


def _fake_haspi(
    clean: np.ndarray,
    degraded: np.ndarray,
    sample_rate_hz: int,
    frequencies: np.ndarray,
    levels: np.ndarray,
    level1: float,
    random_seed: int,
) -> float:
    del sample_rate_hz, frequencies, levels, level1, random_seed
    error = np.mean((clean - degraded) ** 2)
    return float(1.0 / (1.0 + error / (np.mean(clean**2) + 1e-12)))


def _fixture(tmp_path: Path) -> tuple[object, StylePair, HrirConfiguration]:
    sample_rate = 8000
    ears = tmp_path / "EARS"
    ears.mkdir()
    time = np.arange(sample_rate, dtype=float) / sample_rate
    target_path = ears / "target.wav"
    interferer_path = ears / "interferer.wav"
    sf.write(target_path, 0.1 * np.sin(2 * np.pi * 220 * time), sample_rate)
    sf.write(interferer_path, 0.1 * np.sin(2 * np.pi * 337 * time), sample_rate)
    sofa = tmp_path / "test.sofa"
    positions = np.array(
        [[angle, 0.0, 1.0] for angle in (-90, -60, -30, 0, 30, 60, 90)],
        dtype=float,
    )
    impulse = np.zeros((len(positions), 2, 16), dtype=float)
    for index, (angle, _, _) in enumerate(positions):
        impulse[index, 0, 2] = 1.0 - 0.002 * max(angle, 0)
        impulse[index, 1, 2] = 1.0 + 0.002 * min(angle, 0)
    with h5py.File(sofa, "w") as handle:
        handle.create_dataset("Data.IR", data=impulse)
        handle.create_dataset("Data.SamplingRate", data=np.array([sample_rate]))
        handle.create_dataset("SourcePosition", data=positions)
    config_path = tmp_path / "config.yaml"
    config_path.write_text(
        f"""
experiment_id: test
seed: 1
paths:
  ears_root: {ears}
  mmhr_sofa: {sofa}
  output_root: {tmp_path / 'outputs'}
audio:
  sample_rate_hz: {sample_rate}
  segment_duration_s: 1.0
  source_rms_dbfs: -26
speech:
  speakers: {{train: 2, validation: 2, test: 2}}
  segments_per_speaker: 1
  scenes: {{train: 1, validation: 1, test: 1}}
spatial:
  receiver_indices: [0, 1]
  elevation_deg: 0
  positive_azimuth_direction: left
  geometries_deg: [[-15, 15]]
attention:
  head_yaw_mode: source_a
  head_yaw_deg: 0
  sigma_deg: 12
  maximum_gain_db: 10
spatial_envelope:
  hrir_configurations:
    - {{hats: TEST, microphone: ears, sofa_path: {sofa}, receiver_indices: [0, 1]}}
  scene_centers_deg: [0]
  source_separations_deg: [30]
  source_azimuth_range_deg: [-90, 90]
  sigma_values_deg: [12]
sigma_intelligibility:
  convergence_enabled: false
  convergence_separation_deg: 30
oracles:
  conditions:
    - {{name: UNPROC, delay_ms: 0, leakage_db: .inf}}
    - {{name: ORACLE0, delay_ms: 0, leakage_db: .inf}}
""",
        encoding="utf-8",
    )
    config = load_config(config_path)
    requirements = SystemRequirementsConfig(
        enabled=True,
        speech_styles=("regular",),
        pairs_per_style=1,
        pair_selection_mode="reuse_sigma_validation",
        evaluation_duration_s=0.25,
        source_separations_deg=(30.0,),
        sigma_policy="analytical_circular",
        sigma_to_separation_ratio=0.4,
        interferer_sides=(-1, 1),
        control_delays_ms=(0.0, 20.0),
        angular_velocities_deg_s=(30.0,),
        separator_sdr_candidate_mode="coarse_to_fine",
        coarse_leakage_sdr_db=(float("inf"), 10.0),
        leakage_sdr_db=(float("inf"), 10.0),
        dynamic_hrir_step_deg=30.0,
        bootstrap_samples=100,
        bootstrap_seed=1,
        workers=0,
    )
    config = replace(config, system_requirements=requirements)
    pair = StylePair(
        pair_id="regular_01",
        style="regular",
        target=SpeechItem("target", "speaker_a", "validation", target_path),
        interferer=SpeechItem("interferer", "speaker_b", "validation", interferer_path),
    )
    hrir = HrirConfiguration("TEST", "ears", sofa, (0, 1))
    return config, pair, hrir


def test_triangle_trajectory_respects_bounds_and_speed() -> None:
    trajectory = triangle_head_trajectory(1000, 1000, 15.0, 30.0)
    assert trajectory.min() >= -15.0
    assert trajectory.max() <= 15.0
    assert np.isclose(np.diff(trajectory[:200]).mean() * 1000, 30.0)


def test_delayed_control_holds_initial_value() -> None:
    control = np.arange(6, dtype=float)
    assert np.array_equal(delayed_control(control, 2), [0, 0, 0, 1, 2, 3])


def test_control_and_leakage_references_have_zero_loss(tmp_path: Path) -> None:
    config, pair, hrir = _fixture(tmp_path)
    control = evaluate_control_pair(config, pair, hrir, _fake_mbstoi)
    leakage = evaluate_leakage_pair(config, pair, hrir, _fake_mbstoi)

    zero_delay = control.loc[np.isclose(control["control_delay_ms"], 0.0)]
    ideal_separator = leakage.loc[np.isinf(leakage["separator_sdr_db"])]
    assert len(control) == 4
    assert len(leakage) == 4
    assert np.allclose(zero_delay["mbstoi_loss_vs_ideal_control"], 0.0)
    assert np.allclose(zero_delay["component_tir_loss_db"], 0.0)
    assert np.allclose(ideal_separator["mbstoi_loss_vs_ideal_separator"], 0.0)


def test_haspi_references_have_zero_loss_without_hearing_aid_processing(
    tmp_path: Path,
) -> None:
    config, pair, hrir = _fixture(tmp_path)
    audiogram_path = (
        Path(__file__).parents[1]
        / "src"
        / "aar_benchmark"
        / "resources"
        / "bisgaard_2010_audiograms.csv"
    )
    config = replace(
        config,
        haspi_requirements=HaspiRequirementsConfig(
            enabled=True,
            audiogram_csv=audiogram_path,
            profiles=("NH", "N3"),
            presentation_level_db_spl=65.0,
            source_separations_deg=(30.0,),
            control_delays_ms=(0.0, 20.0),
            angular_velocities_deg_s=(30.0,),
            separator_sdr_db=(float("inf"), 10.0),
            bootstrap_samples=100,
            bootstrap_seed=2,
            workers=0,
        ),
    )

    control = evaluate_haspi_control_pair(config, pair, hrir, _fake_haspi)
    separator = evaluate_haspi_separator_pair(
        config,
        pair,
        hrir,
        {30.0: (float("inf"), 10.0)},
        _fake_haspi,
    )

    zero_delay = control.loc[np.isclose(control["control_delay_ms"], 0.0)]
    ideal_separator = separator.loc[np.isinf(separator["separator_sdr_db"])]
    assert set(control["audiogram"]) == {"NH", "N3"}
    assert set(separator["processing_rule"]) == {"none"}
    for aggregation in ("left", "right", "mean", "better", "worse"):
        assert np.allclose(
            zero_delay[f"haspi_loss_vs_ideal_{aggregation}"], 0.0
        )
        assert np.allclose(
            ideal_separator[f"haspi_loss_vs_ideal_{aggregation}"], 0.0
        )


def test_checkpoint_is_independent_of_worker_count(tmp_path: Path) -> None:
    config, pair, hrir = _fixture(tmp_path)
    parallel = replace(
        config,
        system_requirements=replace(config.system_requirements, workers=4),
    )

    assert _checkpoint_token(config, pair, hrir) == _checkpoint_token(
        parallel, pair, hrir
    )


def test_sdr_refinement_selects_largest_slope_and_is_order_invariant() -> None:
    rows = []
    losses = {
        30.0: {40.0: 0.001, 30.0: 0.003, 20.0: 0.010, 10.0: 0.080, 0.0: 0.090},
        60.0: {40.0: 0.001, 30.0: 0.030, 20.0: 0.035, 10.0: 0.040, 0.0: 0.045},
    }
    for separation, by_sdr in losses.items():
        for sdr, loss in by_sdr.items():
            rows.append(
                {
                    "source_separation_deg": separation,
                    "separator_sdr_db": sdr,
                    "mbstoi_loss_vs_ideal_separator": loss,
                }
            )
    frame = pd.DataFrame(rows)
    configured = (
        float("inf"), 40.0, 35.0, 30.0, 27.5, 25.0, 22.5, 20.0,
        17.5, 15.0, 12.5, 10.0, 7.5, 5.0, 2.5, 0.0,
    )

    expected = {30.0: (17.5, 15.0, 12.5), 60.0: (35.0,)}
    assert select_sdr_refinement_intervals(frame, configured) == expected
    shuffled = frame.sample(frac=1.0, random_state=17).reset_index(drop=True)
    assert select_sdr_refinement_intervals(shuffled, configured) == expected


def test_mbstoi_progress_call_count_matches_reference_shortcuts(tmp_path: Path) -> None:
    config, _, _ = _fixture(tmp_path)
    assert _task_mbstoi_calls("control", config, None) == 4
    assert _task_mbstoi_calls("leakage_coarse", config, None) == 6
    assert _task_mbstoi_calls("leakage_fine", config, {30.0: (7.5, 5.0)}) == 8
