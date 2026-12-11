from pathlib import Path

import numpy as np

from aar_benchmark.metrics import (
    binaural_intelligibility_metrics,
    haspi_ear_scores,
    load_bisgaard_audiograms,
    separator_metrics,
    system_metrics,
)
from aar_benchmark.oracles import reinforce_scene


def _sources() -> tuple[np.ndarray, np.ndarray]:
    time = np.arange(4096, dtype=float)
    source_a = np.stack((np.sin(0.071 * time), np.sin(0.073 * time)), axis=1)
    source_b = np.stack((np.cos(0.113 * time), np.cos(0.117 * time)), axis=1)
    return source_a, source_b


def test_perfect_separator_has_no_retention_or_leakage_error() -> None:
    source_a, source_b = _sources()

    metrics = separator_metrics(source_a, source_b, source_a, source_b)

    assert abs(metrics["separator_a_target_retention_db"]) < 1e-8
    assert abs(metrics["separator_b_target_retention_db"]) < 1e-8
    assert metrics["separator_a_leakage_ratio_db"] > 200.0
    assert metrics["separator_b_leakage_ratio_db"] > 200.0
    assert metrics["separator_si_sdr_a_db"] > 140.0
    assert metrics["separator_si_sdr_b_db"] > 140.0


def test_perfect_processed_output_matches_oracle0() -> None:
    source_a, source_b = _sources()
    direct = source_a + source_b
    oracle = reinforce_scene(direct, source_a, source_b, 2.0, 1.25)

    metrics = system_metrics(oracle.copy(), oracle, source_a, source_b)

    assert abs(metrics["delta_tir_vs_oracle_db"]) < 1e-8
    assert abs(metrics["gain_error_a_db"]) < 1e-8
    assert abs(metrics["gain_error_b_db"]) < 1e-8
    assert abs(metrics["output_tir_improvement_db"] - metrics["oracle_tir_improvement_db"]) < 1e-8
    assert metrics["output_snr_vs_oracle_db"] > 140.0


def test_mbstoi_loss_uses_common_clean_target_reference() -> None:
    target, _ = _sources()
    oracle = 0.8 * target
    output = 0.6 * target

    def fake_mbstoi(
        clean_left: np.ndarray,
        clean_right: np.ndarray,
        degraded_left: np.ndarray,
        degraded_right: np.ndarray,
        sample_rate_hz: int,
        grid_coarseness: int,
    ) -> float:
        del clean_left, clean_right, degraded_right, sample_rate_hz, grid_coarseness
        return float(np.max(np.abs(degraded_left)))

    metrics = binaural_intelligibility_metrics(
        output,
        oracle,
        target,
        44100,
        10,
        metric=fake_mbstoi,
    )

    assert np.isclose(metrics["oracle_mbstoi"], 0.8)
    assert np.isclose(metrics["output_mbstoi"], 0.6)
    assert np.isclose(metrics["mbstoi_loss_vs_oracle"], 0.2)


def test_bisgaard_loader_includes_normal_hearing_and_selected_profiles() -> None:
    path = (
        Path(__file__).parents[1]
        / "src"
        / "aar_benchmark"
        / "resources"
        / "bisgaard_2010_audiograms.csv"
    )
    profiles = load_bisgaard_audiograms(path, ("NH", "N3", "S2"))

    assert tuple(profiles) == ("NH", "N3", "S2")
    assert np.allclose(profiles["NH"][1], 0.0)
    assert np.array_equal(
        profiles["N3"][1],
        [35.0, 35.0, 35.0, 35.0, 40.0, 45.0, 50.0, 55.0, 60.0, 65.0],
    )


def test_haspi_ear_scores_use_one_scene_calibration_without_processing() -> None:
    target = np.column_stack((np.full(100, 0.1), np.full(100, 0.2)))
    output = np.column_stack((np.full(100, 0.3), np.full(100, 0.4)))
    received_levels: list[float] = []

    def fake_haspi(
        clean: np.ndarray,
        degraded: np.ndarray,
        sample_rate_hz: int,
        frequencies: np.ndarray,
        levels: np.ndarray,
        level1: float,
        random_seed: int,
    ) -> float:
        del clean, sample_rate_hz, frequencies, levels, random_seed
        received_levels.append(level1)
        return float(np.mean(degraded))

    scores = haspi_ear_scores(
        target,
        output,
        44100,
        np.array([250, 500, 1000, 2000, 4000, 6000]),
        np.zeros(6),
        65.0,
        random_seed=2026,
        metric=fake_haspi,
    )

    expected_rms = np.sqrt(np.mean(target**2))
    expected_level1 = 65.0 - 20.0 * np.log10(expected_rms)
    assert np.allclose(received_levels, expected_level1)
    assert np.isclose(scores["left"], 0.3)
    assert np.isclose(scores["right"], 0.4)
    assert np.isclose(scores["mean"], 0.35)
    assert np.isclose(scores["better"], 0.4)
    assert np.isclose(scores["worse"], 0.3)
    assert np.isclose(scores["level1_db_spl"], expected_level1)
