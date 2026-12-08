from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from aar_benchmark.models import SigmaRobustnessConfig
from aar_benchmark.sigma_robustness import (
    evaluate_robustness_pair,
    integrate_pair_scores,
    mbstoi_call_count,
    sigma_candidates,
    summarize_robustness,
)
from aar_benchmark.sigma_experiment import analytical_optimal_sigma_deg

from test_system_requirements import _fake_mbstoi, _fixture


def _settings(**overrides):
    base = SigmaRobustnessConfig(
        enabled=True, evaluation_duration_s=0.25, source_separations_deg=(30.0,),
        head_angle_step_deg=15.0, estimate_delays_ms=(0.0, 5.0), leakage_sdr_db=(math.inf, 10.0),
        sigma_multipliers=(0.5, 1.0, 2.0), bootstrap_samples=200)
    return replace(base, **overrides)


def test_candidates_always_include_analytical_width():
    values = sigma_candidates(60.0, (0.5, 1.0, 2.0))
    assert values[1.0] == pytest.approx(analytical_optimal_sigma_deg(60.0))
    assert values[2.0] == pytest.approx(2 * values[1.0])


def test_pair_evaluation_grid_and_ideal_cell(tmp_path):
    config, pair, hrir = _fixture(tmp_path)
    config = replace(config, sigma_robustness=_settings())
    trials = evaluate_robustness_pair(config, pair, hrir, _fake_mbstoi)
    calls = mbstoi_call_count(config)
    # one unprocessed call per angle/side plus one per condition and width
    assert len(trials) == calls - len(trials.groupby(["head_yaw_deg", "interferer_side"]))
    assert set(trials.estimate_delay_ms) == {0.0, 5.0}
    assert set(trials.sigma_multiplier) == {0.5, 1.0, 2.0}
    # Impairments must change the output relative to the ideal oracle cell.
    ideal = trials.query("estimate_delay_ms == 0 and separator_sdr_db == inf")
    impaired = trials.query("estimate_delay_ms == 5 and separator_sdr_db == 10")
    merged = ideal.merge(impaired, on=["head_yaw_deg", "interferer_side", "sigma_multiplier"])
    assert not np.allclose(merged.mbstoi_x, merged.mbstoi_y)
    assert (trials.mbstoi_unprocessed.groupby([trials.head_yaw_deg, trials.interferer_side]).nunique() == 1).all()


def test_summary_reports_paired_surface_and_policy_loss():
    rows = []
    for pair, offset in (("d1", 0.0), ("d2", 0.01), ("d3", -0.01)):
        for delay in (0.0, 10.0):
            for sdr in (math.inf, 10.0):
                for multiplier, sigma in ((0.5, 12.0), (1.0, 24.0), (2.0, 48.0)):
                    for angle in (-30.0, 0.0, 30.0):
                        loss = 0.02 * (delay > 0) + 0.03 * np.isfinite(sdr)
                        # With impairments the empirical best widens to 2x.
                        shape = {0.5: -0.02, 1.0: 0.0, 2.0: -0.03}[multiplier]
                        if delay > 0 or np.isfinite(sdr):
                            shape = {0.5: -0.03, 1.0: 0.0, 2.0: 0.005}[multiplier]
                        rows.append({"pair_id": pair, "speech_style": "regular", "hats": "T",
                                     "microphone": "ears", "hrir_configuration": "T:ears",
                                     "source_separation_deg": 60.0, "head_yaw_deg": angle,
                                     "interferer_side": 1, "estimate_delay_ms": delay,
                                     "separator_sdr_db": sdr, "sigma_multiplier": multiplier,
                                     "sigma_deg": sigma, "analytical_sigma_deg": 24.0,
                                     "mbstoi": 0.8 + offset - loss + shape,
                                     "mbstoi_unprocessed": 0.6 + offset})
    scores = integrate_pair_scores(pd.DataFrame(rows))
    class Config:  # minimal duck-typed config for the summary
        sigma_robustness = SigmaRobustnessConfig(enabled=True, bootstrap_samples=200)
    ranking, surface = summarize_robustness(scores, Config())
    ideal = surface.query("estimate_delay_ms == 0 and separator_sdr_db == inf").iloc[0]
    both = surface.query("estimate_delay_ms == 10 and separator_sdr_db == 10").iloc[0]
    assert ideal.mean_loss_vs_ideal == pytest.approx(0.0)
    assert both.mean_loss_vs_ideal == pytest.approx(0.05)
    assert both.mean_interaction == pytest.approx(0.0, abs=1e-12)
    assert ideal.best_multiplier == 1.0 and ideal.analytical_noninferior
    assert both.best_multiplier == 2.0
    assert both.analytical_loss_vs_best == pytest.approx(0.005)
    assert both.analytical_noninferior  # 0.005 loss is inside the 0.01 margin


def test_single_dyad_never_claims_noninferiority():
    rows = []
    for multiplier in (0.5, 1.0, 2.0):
        for angle in (-30.0, 30.0):
            rows.append({"pair_id": "d1", "speech_style": "regular", "hats": "T", "microphone": "ears",
                         "hrir_configuration": "T:ears", "source_separation_deg": 60.0,
                         "head_yaw_deg": angle, "interferer_side": 1, "estimate_delay_ms": 0.0,
                         "separator_sdr_db": math.inf, "sigma_multiplier": multiplier,
                         "sigma_deg": 24.0 * multiplier, "analytical_sigma_deg": 24.0,
                         "mbstoi": 0.8, "mbstoi_unprocessed": 0.6})
    class Config:
        sigma_robustness = SigmaRobustnessConfig(enabled=True, bootstrap_samples=200)
    _, surface = summarize_robustness(integrate_pair_scores(pd.DataFrame(rows)), Config())
    assert not surface.iloc[0].analytical_noninferior
    assert math.isnan(surface.iloc[0].analytical_loss_ci95_high)


def test_reinforcement_scale_and_reference_alignments(tmp_path):
    config, pair, hrir = _fixture(tmp_path)
    settings = _settings(reinforcement_scales=(1.0, 2.0, math.inf),
                         reference_alignments=("q0", "qd", "qstar"))
    config = replace(config, sigma_robustness=settings)
    trials = evaluate_robustness_pair(config, pair, hrir, _fake_mbstoi)
    calls_per_angle = mbstoi_call_count(config) // len(trials.groupby(["head_yaw_deg", "interferer_side"]))
    # 1 UNPROC + 2 shifted UNPROC for one nonzero delay + 2 delays x 2 SDR x 3 widths x 3 scales
    # + 2 shifted scores for each nonzero-delay condition.
    assert calls_per_angle == 1 + 2 + 2 * 2 * 3 * 3 + 2 * (2 * 3 * 3)
    assert set(trials.reinforcement_scale) == {1.0, 2.0, math.inf}
    zero = trials.query("estimate_delay_ms == 0")
    assert np.allclose(zero.mbstoi, zero.mbstoi_qd) and np.allclose(zero.mbstoi, zero.mbstoi_q0_common)
    # A perfectly separated, delayed, reinforcement-only output is the delayed
    # target plus a scaled delayed copy: QD realigns it, Q0 does not.
    only = trials.query("estimate_delay_ms == 5 and separator_sdr_db == inf and reinforcement_scale == inf")
    assert (only.mbstoi_qd > only.mbstoi).all()
    # lambda = 1 reproduces the frozen protocol output.
    lam1 = trials.query("reinforcement_scale == 1.0")
    base = evaluate_robustness_pair(replace(config, sigma_robustness=_settings()), pair, hrir, _fake_mbstoi)
    assert np.allclose(np.sort(lam1.mbstoi.to_numpy()), np.sort(base.mbstoi.to_numpy()))

    scores = integrate_pair_scores(trials)
    ranking, surface = summarize_robustness(scores, config)
    assert set(surface.reference_alignment) == {"q0", "qd", "qstar"}
    # Telescoping identity at the analytical width, per alignment and lambda:
    # Q(ORACLE0) - Q(UNPROC) = B + L_delay + L_res, with UNPROC scored under the
    # cell's own alignment rule (for QD/Q* it depends on tau).
    total = surface.mean_gain_over_unprocessed + surface.mean_l_delay + surface.mean_l_res
    ideal = surface.loc[(surface.estimate_delay_ms == 0) & np.isinf(surface.separator_sdr_db)]
    oracle0 = ideal.set_index(["reference_alignment", "reinforcement_scale"]).mean_mbstoi
    expected = [oracle0[(row.reference_alignment, row.reinforcement_scale)] - row.mean_mbstoi_unprocessed
                for row in surface.itertuples()]
    assert np.allclose(total, expected)
    q0 = surface.query("reference_alignment == 'q0'")
    assert q0.mean_mbstoi_unprocessed.nunique() == 1  # Q0 UNPROC does not depend on tau
    assert set(ranking.reference_alignment) == {"q0", "qd", "qstar"}


def test_run_writes_outputs_and_resumes_from_separation_checkpoints(tmp_path, monkeypatch):
    from aar_benchmark import sigma_robustness as module
    config, pair, hrir = _fixture(tmp_path)
    settings = _settings(source_separations_deg=(30.0,), reinforcement_scales=(1.0, math.inf),
                         reference_alignments=("q0", "qstar"))
    config = replace(config, sigma_robustness=settings,
                     spatial_envelope=replace(config.spatial_envelope, hrir_configurations=(hrir,)))
    monkeypatch.setattr(module, "robustness_pairs", lambda _config: [pair])
    run_dir = tmp_path / "run"
    outputs = module.run_sigma_robustness(config, run_dir, metric=_fake_mbstoi)
    assert all(path.is_file() for path in outputs)
    surface = pd.read_csv(run_dir / "metrics" / "sigma_robustness_surface.csv")
    assert set(surface.reference_alignment) == {"q0", "qstar"}
    assert "only" in (run_dir / "sigma_robustness_results.md").read_text()
    calls = []
    monkeypatch.setattr(module, "evaluate_robustness_pair", lambda *a, **k: calls.append(a))
    module.run_sigma_robustness(config, run_dir, metric=_fake_mbstoi)
    assert calls == []  # every separation task was restored from its checkpoint


def test_robustness_report_builds_figures(tmp_path, monkeypatch):
    from aar_benchmark import sigma_robustness as module
    from aar_benchmark.robustness_report import build_robustness_report
    config, pair, hrir = _fixture(tmp_path)
    settings = _settings(source_separations_deg=(30.0,), reinforcement_scales=(1.0, 2.0, math.inf),
                         reference_alignments=("q0", "qd", "qstar"))
    config = replace(config, sigma_robustness=settings,
                     spatial_envelope=replace(config.spatial_envelope, hrir_configurations=(hrir,)))
    monkeypatch.setattr(module, "robustness_pairs", lambda _config: [pair])
    run_dir = tmp_path / "run"
    module.run_sigma_robustness(config, run_dir, metric=_fake_mbstoi)
    outputs = build_robustness_report(run_dir, run_dir, tmp_path / "report", ("png",))
    names = {path.name for path in outputs}
    assert any(name.startswith("fig_sigma_degradation") for name in names)
    assert any(name.startswith("fig_lambda_benefit") for name in names)
    assert "table_lambda_mean_over_separations.csv" in names
    assert all(path.is_file() for path in outputs)
