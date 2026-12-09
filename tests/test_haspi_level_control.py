"""HASPI level control (variants A and B) around the raw HASPI score."""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from aar_benchmark.haspi_requirements import (
    HASPI_LEVEL_CONTROL_VERSION,
    _checkpoint_token,
    evaluate_haspi_estimate_delay_pair,
    evaluate_haspi_gain_sweep_pair,
    haspi_level_bundle,
    level_match_factor,
)
from aar_benchmark.metrics import load_bisgaard_audiograms
from aar_benchmark.models import HaspiRequirementsConfig

from test_system_requirements import _fake_haspi, _fixture

AUDIOGRAMS = Path(__file__).parents[1] / "src" / "aar_benchmark" / "resources" / "bisgaard_2010_audiograms.csv"


def _signals(seed: int = 3) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    target = rng.normal(size=(4000, 2)) * np.array([1.0, 0.6])
    interferer = rng.normal(size=(4000, 2)) * np.array([0.4, 0.9])
    unprocessed = target + interferer
    output = 3.0 * target + 0.5 * interferer
    return target, unprocessed, output


def _config(tmp_path):
    config, pair, hrir = _fixture(tmp_path)
    config = replace(config, haspi_requirements=HaspiRequirementsConfig(
        enabled=True, audiogram_csv=AUDIOGRAMS, profiles=("NH", "N3"),
        presentation_level_db_spl=65.0, source_separations_deg=(30.0,),
        control_delays_ms=(0.0,), angular_velocities_deg_s=(30.0,),
        separator_sdr_db=(float("inf"), 10.0), bootstrap_samples=100, bootstrap_seed=2,
        workers=0, estimate_delays_ms=(0.0, 5.0)))
    return config, pair, hrir


def test_level_match_factor_equalizes_pooled_rms_and_preserves_ild():
    _, unprocessed, output = _signals()
    k = level_match_factor(unprocessed, output)
    matched = k * output
    assert np.sqrt(np.mean(matched**2)) == pytest.approx(np.sqrt(np.mean(unprocessed**2)))
    ild = lambda x: 10 * np.log10(np.mean(x[:, 0] ** 2) / np.mean(x[:, 1] ** 2))  # noqa: E731
    assert ild(matched) == pytest.approx(ild(output))
    assert ild(unprocessed / k) == pytest.approx(ild(unprocessed))
    assert level_match_factor(unprocessed, unprocessed) == pytest.approx(1.0)


def test_k_equal_one_is_identity(tmp_path):
    config, _, _ = _config(tmp_path)
    audiograms = load_bisgaard_audiograms(AUDIOGRAMS, ("NH", "N3"))
    target, unprocessed, _ = _signals()
    k, bundle = haspi_level_bundle(target, unprocessed, unprocessed, config, audiograms, _fake_haspi)
    assert k == 1.0
    for scores in bundle.values():
        assert scores["A"] == scores["raw"] == scores["B"]
    # Output already at the unprocessed level: A equals raw, B equals UNPROC.
    _, _, output = _signals()
    scaled = output * level_match_factor(unprocessed, output)
    k, bundle = haspi_level_bundle(target, unprocessed, scaled, config, audiograms, _fake_haspi)
    _, unprocessed_bundle = haspi_level_bundle(target, unprocessed, unprocessed, config, audiograms,
                                               _fake_haspi)
    assert k == pytest.approx(1.0)
    for profile, scores in bundle.items():
        for key in ("left", "right", "mean"):
            assert scores["A"][key] == pytest.approx(scores["raw"][key])
            assert scores["B"][key] == pytest.approx(unprocessed_bundle[profile]["raw"][key])


def test_variants_are_deterministic_and_reported(tmp_path):
    config, pair, hrir = _config(tmp_path)
    first = evaluate_haspi_estimate_delay_pair(config, pair, hrir, _fake_haspi)
    second = evaluate_haspi_estimate_delay_pair(config, pair, hrir, _fake_haspi)
    assert first.equals(second)
    for aggregation in ("left", "right", "mean", "better", "worse"):
        for column in (f"output_levelmatched_haspi_{aggregation}",
                       f"haspi_levelmatched_gain_over_unprocessed_{aggregation}",
                       f"unprocessed_amplified_haspi_{aggregation}",
                       f"haspi_gain_over_amplified_unprocessed_{aggregation}",
                       f"ideal_levelmatched_haspi_{aggregation}",
                       f"ideal_haspi_gain_over_amplified_unprocessed_{aggregation}"):
            assert column in first
    # Reinforcement raises the level, so the output is attenuated to match UNPROC.
    assert (first["output_level_gain_db"] > 0).all()
    ideal = first.loc[first["estimate_delay_ms"] == 0.0]
    assert np.allclose(ideal["output_levelmatched_haspi_mean"], ideal["ideal_levelmatched_haspi_mean"])
    assert np.allclose(first["haspi_gain_over_amplified_unprocessed_mean"],
                       first["output_haspi_mean"] - first["unprocessed_amplified_haspi_mean"])


def test_checkpoint_token_carries_level_control_version(tmp_path, monkeypatch):
    from aar_benchmark import haspi_requirements as module
    config, pair, hrir = _config(tmp_path)
    token = _checkpoint_token(config, pair, hrir, "estimate_delay", None)
    monkeypatch.setattr(module, "HASPI_LEVEL_CONTROL_VERSION", HASPI_LEVEL_CONTROL_VERSION + 1)
    assert _checkpoint_token(config, pair, hrir, "estimate_delay", None) != token


def test_gain_sweep_stage_grid(tmp_path):
    config, pair, hrir = _config(tmp_path)
    config = replace(config, gain_sweep=replace(
        config.gain_sweep, estimate_delays_ms=(0.0, 5.0), leakage_sdr_db=(float("inf"), 10.0)))
    frame = evaluate_haspi_gain_sweep_pair(config, pair, hrir, _fake_haspi)
    assert set(frame["maximum_gain_db"]) == {config.attention.maximum_gain_db}
    assert set(frame["estimate_delay_ms"]) == {0.0, 5.0}
    ideal = frame.loc[(frame["estimate_delay_ms"] == 0.0) & np.isinf(frame["separator_sdr_db"])]
    assert np.allclose(ideal["haspi_loss_vs_ideal_mean"], 0.0)


def test_haspi_figures_show_variants(tmp_path, monkeypatch):
    from aar_benchmark import sigma_robustness as robustness
    from aar_benchmark.haspi_requirements import _pair_average
    from aar_benchmark.paper_figures import build_paper_figures
    from test_system_requirements import _fake_mbstoi
    config, pair, hrir = _config(tmp_path)
    sweep = replace(config.gain_sweep, enabled=True, evaluation_duration_s=0.25, source_separations_deg=(30.0,),
                    head_angle_step_deg=15.0, estimate_delays_ms=(0.0, 5.0),
                    leakage_sdr_db=(float("inf"), 10.0), sigma_multipliers=(1.0,),
                    maximum_gains_db=(6.0, 10.0), bootstrap_samples=200)
    config = replace(config, gain_sweep=sweep, sigma_robustness=sweep,
                     spatial_envelope=replace(config.spatial_envelope, hrir_configurations=(hrir,)))
    monkeypatch.setattr(robustness, "robustness_pairs", lambda _config: [pair])
    gain_run = tmp_path / "gain"
    robustness.run_sigma_robustness(config, gain_run, metric=_fake_mbstoi)
    run_dir = tmp_path / "haspi"
    (run_dir / "metrics").mkdir(parents=True)
    delay = evaluate_haspi_estimate_delay_pair(config, pair, hrir, _fake_haspi)
    _pair_average(delay, ["estimate_delay_ms"]).to_csv(
        run_dir / "metrics" / "haspi_estimate_delay_pair_scores.csv", index=False)
    gains = evaluate_haspi_gain_sweep_pair(config, pair, hrir, _fake_haspi)
    _pair_average(gains, ["maximum_gain_db", "direct_path", "estimate_delay_ms", "separator_sdr_db"]).to_csv(
        run_dir / "metrics" / "haspi_gain_sweep_pair_scores.csv", index=False)
    outputs = build_paper_figures(run_dir, tmp_path / "paper", gain_run=gain_run, hrir=hrir.label, with_haspi_tau=True,
                                  separations=(30.0,), formats=("png",), frozen_gain_db=10.0)
    names = {path.name for path in outputs}
    assert {"figS_haspi_estimate_delay.png", "fig07_gain_ceiling.png",
            "figS_haspi_gain_ceiling_levelmatched.png"} <= names


def test_level_variants_without_a_skip_its_calls(tmp_path):
    """level_variants = (raw, B): no HASPI(k y) call, A columns NaN, raw/B unchanged."""
    config, _, _ = _config(tmp_path)
    audiograms = load_bisgaard_audiograms(AUDIOGRAMS, ("NH", "N3"))
    target, unprocessed, output = _signals()
    calls = []
    _, full = haspi_level_bundle(target, unprocessed, output, config, audiograms, _fake_haspi,
                                 progress=calls.append)
    reduced_config = replace(config, haspi_requirements=replace(
        config.haspi_requirements, level_variants=("raw", "B")))
    reduced_calls = []
    _, reduced = haspi_level_bundle(target, unprocessed, output, reduced_config, audiograms, _fake_haspi,
                                    progress=reduced_calls.append)
    assert len(reduced_calls) == 2 * len(calls) // 3
    for profile in audiograms:
        assert reduced[profile]["raw"] == full[profile]["raw"]
        assert reduced[profile]["B"] == full[profile]["B"]
        assert all(np.isnan(v) for v in reduced[profile]["A"].values())
