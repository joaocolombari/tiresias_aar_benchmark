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
                                     "maximum_gain_db": 10.0, "direct_path": True,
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
                         "maximum_gain_db": 10.0, "direct_path": True, "head_yaw_deg": angle, "interferer_side": 1, "estimate_delay_ms": 0.0,
                         "separator_sdr_db": math.inf, "sigma_multiplier": multiplier,
                         "sigma_deg": 24.0 * multiplier, "analytical_sigma_deg": 24.0,
                         "mbstoi": 0.8, "mbstoi_unprocessed": 0.6})
    class Config:
        sigma_robustness = SigmaRobustnessConfig(enabled=True, bootstrap_samples=200)
    _, surface = summarize_robustness(integrate_pair_scores(pd.DataFrame(rows)), Config())
    assert not surface.iloc[0].analytical_noninferior
    assert math.isnan(surface.iloc[0].analytical_loss_ci95_high)


def test_gain_ceiling_sweep_and_reinforcement_only(tmp_path):
    config, pair, hrir = _fixture(tmp_path)
    settings = _settings(maximum_gains_db=(6.0, 10.0, 20.0), include_reinforcement_only=True)
    config = replace(config, sigma_robustness=settings)
    trials = evaluate_robustness_pair(config, pair, hrir, _fake_mbstoi)
    calls_per_angle = mbstoi_call_count(config) // len(trials.groupby(["head_yaw_deg", "interferer_side"]))
    # 1 UNPROC + 2 delays x 2 SDR x 3 widths x (3 ceilings + reinforcement only).
    assert calls_per_angle == 1 + 2 * 2 * 3 * 4
    conditions = set(zip(trials.maximum_gain_db, trials.direct_path))
    assert conditions == {(6.0, True), (10.0, True), (20.0, True), (config.attention.maximum_gain_db, False)}
    # On-axis target gain equals the ceiling.
    aligned = trials.loc[np.isclose(trials.head_yaw_deg, 0.0) & trials.direct_path]
    assert np.allclose(aligned.target_gain_db, aligned.maximum_gain_db)
    # The frozen ceiling reproduces the default (single-G) protocol output.
    frozen = trials.query("maximum_gain_db == @config.attention.maximum_gain_db and direct_path")
    base = evaluate_robustness_pair(replace(config, sigma_robustness=_settings()), pair, hrir, _fake_mbstoi)
    assert np.allclose(np.sort(frozen.mbstoi.to_numpy()), np.sort(base.mbstoi.to_numpy()))

    scores = integrate_pair_scores(trials)
    ranking, surface = summarize_robustness(scores, config)
    assert "reference_alignment" not in surface
    # Telescoping identity at the analytical width, per gain condition:
    # MBSTOI(ORACLE0) - MBSTOI(UNPROC) = delta + loss from delay + loss from leakage.
    total = surface.mean_delta_vs_unprocessed + surface.mean_loss_delay + surface.mean_loss_leakage
    ideal = surface.loc[(surface.estimate_delay_ms == 0) & np.isinf(surface.separator_sdr_db)]
    oracle0 = ideal.set_index(["maximum_gain_db", "direct_path"]).mean_mbstoi
    expected = [oracle0[(row.maximum_gain_db, row.direct_path)] - row.mean_mbstoi_unprocessed
                for row in surface.itertuples()]
    assert np.allclose(total, expected)
    assert surface.mean_mbstoi_unprocessed.nunique() == 1  # UNPROC does not depend on tau or G


def test_legacy_lambda_keys_are_rejected(tmp_path):
    from aar_benchmark.config import ConfigError, _parse_sigma_robustness
    config, _, _ = _fixture(tmp_path)
    with pytest.raises(ConfigError, match="maximum_gains_db"):
        _parse_sigma_robustness({"enabled": True, "reinforcement_scales": [1.0],
                                 "source_separations_deg": [30]},
                                config.system_requirements, (30.0,), 1.0)


def test_run_writes_outputs_and_resumes_from_separation_checkpoints(tmp_path, monkeypatch):
    from aar_benchmark import sigma_robustness as module
    config, pair, hrir = _fixture(tmp_path)
    settings = _settings(source_separations_deg=(30.0,), maximum_gains_db=(10.0, 20.0),
                         include_reinforcement_only=True)
    config = replace(config, sigma_robustness=settings,
                     spatial_envelope=replace(config.spatial_envelope, hrir_configurations=(hrir,)))
    monkeypatch.setattr(module, "robustness_pairs", lambda _config: [pair])
    run_dir = tmp_path / "run"
    outputs = module.run_sigma_robustness(config, run_dir, metric=_fake_mbstoi)
    assert all(path.is_file() for path in outputs)
    surface = pd.read_csv(run_dir / "metrics" / "sigma_robustness_surface.csv")
    assert set(surface.maximum_gain_db) == {10.0, 20.0}
    assert "reinforcement only" in (run_dir / "sigma_robustness_results.md").read_text()
    calls = []
    monkeypatch.setattr(module, "evaluate_robustness_pair", lambda *a, **k: calls.append(a))
    module.run_sigma_robustness(config, run_dir, metric=_fake_mbstoi)
    assert calls == []  # every separation task was restored from its checkpoint


def test_robustness_report_builds_figures(tmp_path, monkeypatch):
    from aar_benchmark import sigma_robustness as module
    from aar_benchmark.robustness_report import build_robustness_report
    config, pair, hrir = _fixture(tmp_path)
    settings = _settings(source_separations_deg=(30.0,), maximum_gains_db=(6.0, 10.0, 20.0),
                         include_reinforcement_only=True)
    config = replace(config, sigma_robustness=settings,
                     spatial_envelope=replace(config.spatial_envelope, hrir_configurations=(hrir,)))
    monkeypatch.setattr(module, "robustness_pairs", lambda _config: [pair])
    run_dir = tmp_path / "run"
    module.run_sigma_robustness(config, run_dir, metric=_fake_mbstoi)
    outputs = build_robustness_report(run_dir, run_dir, tmp_path / "report", ("png",))
    names = {path.name for path in outputs}
    assert any(name.startswith("fig_sigma_degradation") for name in names)
    assert any(name.startswith("fig_gain_benefit") for name in names)
    assert "table_gain_between_hats.csv" in names
    assert all(path.is_file() for path in outputs)


def test_paper_figures_from_engine_runs(tmp_path, monkeypatch):
    from aar_benchmark import sigma_robustness as module
    from aar_benchmark.paper_figures import build_paper_figures
    config, pair, hrir = _fixture(tmp_path)
    settings = _settings(source_separations_deg=(30.0,), sigma_multipliers=(1.0,),
                         sigma_values_deg=(4.0, 8.0, 16.0))
    config = replace(config, sigma_robustness=settings,
                     spatial_envelope=replace(config.spatial_envelope, hrir_configurations=(hrir,)))
    monkeypatch.setattr(module, "robustness_pairs", lambda _config: [pair])
    run_dir = tmp_path / "run"
    module.run_sigma_robustness(config, run_dir, metric=_fake_mbstoi)
    outputs = build_paper_figures(run_dir, tmp_path / "paper", sigma_run=run_dir, surface_run=run_dir,
                                  hrir=hrir.label, separations=(30.0,), fig2_delays_ms=(0.0, 5.0),
                                  formats=("png",), frozen_gain_db=10.0)
    names = {path.name for path in outputs}
    trials = pd.read_csv(run_dir / "metrics" / "sigma_robustness_trials.csv")
    assert {4.0, 8.0, 16.0} <= set(trials.sigma_deg.round(6))
    assert mbstoi_call_count(config) == len(trials) + len(trials.groupby(["head_yaw_deg", "interferer_side"]))
    assert {"fig02_sigma_policy_delay.png", "fig04_separator_sdr.png", "fig05_impairment_surface.png",
            "fig06_estimate_delay.png", "figS_analytical_width_curves.png"} <= names
    # Fig. 4 from the surface keeps the pilot SDR grid (off-grid surface SDRs are dropped).
    from aar_benchmark import paper_figures
    monkeypatch.setattr(paper_figures, "FROZEN_GAIN_DB", 10.0)
    surface_pairs = pd.read_csv(run_dir / "metrics" / "sigma_robustness_pair_scores.csv")
    extra = surface_pairs.loc[np.isclose(surface_pairs.separator_sdr_db, 10.0)].assign(separator_sdr_db=12.5)
    figure = paper_figures.fig_separator_sdr_from_surface(pd.concat([surface_pairs, extra]), (30.0,))
    labels = [tick.get_text() for tick in figure.axes[0].get_xticklabels()]
    assert "12.5" not in labels and len(labels) == 2
    # Fig. 4 from the surface needs no separator-SDR stage; the old source is opt-in.
    assert not (run_dir / "metrics" / "separator_sdr_pair_scores.csv").exists()
    legacy = build_paper_figures(run_dir, tmp_path / "legacy", surface_run=run_dir, hrir=hrir.label,
                                 separations=(30.0,), formats=("png",), frozen_gain_db=10.0,
                                 fig4_source="separator_sdr")
    assert "fig04_separator_sdr.png" not in {path.name for path in legacy}
    with pytest.raises(ValueError, match="fig4_source"):
        build_paper_figures(run_dir, tmp_path / "bad", surface_run=run_dir, hrir=hrir.label,
                            formats=("png",), frozen_gain_db=10.0, fig4_source="pilot")


def test_paper_gain_ceiling_figure(tmp_path, monkeypatch):
    from aar_benchmark import sigma_robustness as module
    from aar_benchmark.paper_figures import build_paper_figures
    config, pair, hrir = _fixture(tmp_path)
    settings = _settings(source_separations_deg=(30.0,), maximum_gains_db=(6.0, 10.0, 20.0),
                         include_reinforcement_only=True)
    config = replace(config, sigma_robustness=settings,
                     spatial_envelope=replace(config.spatial_envelope, hrir_configurations=(hrir,)))
    monkeypatch.setattr(module, "robustness_pairs", lambda _config: [pair])
    run_dir = tmp_path / "gain"
    module.run_sigma_robustness(config, run_dir, metric=_fake_mbstoi)
    outputs = build_paper_figures(tmp_path / "empty", tmp_path / "paper", gain_run=run_dir,
                                  hrir=hrir.label, separations=(30.0,), formats=("png",))
    assert "fig08_gain_ceiling.png" in {path.name for path in outputs}


def test_sigma_star_policy_selection_and_figure(tmp_path, monkeypatch):
    from aar_benchmark import sigma_robustness as module
    from aar_benchmark.paper_figures import build_paper_figures
    config, pair, hrir = _fixture(tmp_path)
    grid = _settings(source_separations_deg=(30.0,), sigma_multipliers=(1.0,),
                     sigma_values_deg=(2.0, 8.0, 16.0), leakage_sdr_db=(math.inf,))
    config = replace(config, sigma_robustness=grid,
                     spatial_envelope=replace(config.spatial_envelope, hrir_configurations=(hrir,)))
    monkeypatch.setattr(module, "robustness_pairs", lambda _config: [pair])
    sigma_run = tmp_path / "sigma"
    module.run_sigma_robustness(config, sigma_run, metric=_fake_mbstoi)
    pairs = pd.read_csv(sigma_run / "metrics" / "sigma_robustness_pair_scores.csv")
    star = module.select_sigma_star(pairs, config.attention.maximum_gain_db)
    assert set(star.estimate_delay_ms) == {0.0, 5.0}
    assert set(star.sigma_star_deg) <= {2.0, 8.0, 16.0}
    assert (star.at_grid_minimum == np.isclose(star.sigma_star_deg, 2.0)).all()
    assert (star.no_reinforcement == (star.at_grid_minimum & (star.mean_delta_vs_unprocessed < 0.01))).all()
    table = tuple((r.source_separation_deg, r.estimate_delay_ms, r.sigma_star_deg) for r in star.itertuples())
    surface = replace(_settings(source_separations_deg=(30.0,), sigma_multipliers=(1.0,)),
                      sigma_star_deg=table)
    surface_config = replace(config, sigma_robustness=surface)
    surface_run = tmp_path / "surface"
    (surface_run / "metrics").mkdir(parents=True)
    star.to_csv(surface_run / "metrics" / "sigma_star_selection.csv", index=False)
    module.run_sigma_robustness(surface_config, surface_run, metric=_fake_mbstoi)
    trials = pd.read_csv(surface_run / "metrics" / "sigma_robustness_trials.csv")
    assert set(trials.sigma_policy) == {"grid", "sigma_star"}
    assert mbstoi_call_count(surface_config) == len(trials) + len(
        trials.groupby(["head_yaw_deg", "interferer_side"]))
    starred = trials.loc[trials.sigma_policy == "sigma_star"]
    for row in star.itertuples():
        assert np.allclose(starred.loc[starred.estimate_delay_ms == row.estimate_delay_ms, "sigma_deg"],
                           row.sigma_star_deg)
    ranking = pd.read_csv(surface_run / "metrics" / "sigma_robustness_ranking.csv")
    assert set(ranking.sigma_multiplier) == {1.0}
    outputs = build_paper_figures(tmp_path / "empty", tmp_path / "paper", surface_run=surface_run,
                                  hrir=hrir.label, separations=(30.0,), formats=("png",),
                                  frozen_gain_db=10.0)
    assert {"fig05_impairment_surface.png", "fig06_estimate_delay.png"} <= {p.name for p in outputs}


def test_frozen_gain_must_exist(tmp_path, monkeypatch):
    from aar_benchmark import sigma_robustness as module
    from aar_benchmark.paper_figures import build_paper_figures
    config, pair, hrir = _fixture(tmp_path)
    config = replace(config, sigma_robustness=_settings(source_separations_deg=(30.0,), sigma_multipliers=(1.0,)),
                     spatial_envelope=replace(config.spatial_envelope, hrir_configurations=(hrir,)))
    monkeypatch.setattr(module, "robustness_pairs", lambda _config: [pair])
    run_dir = tmp_path / "run"
    module.run_sigma_robustness(config, run_dir, metric=_fake_mbstoi)
    with pytest.raises(ValueError, match="frozen gain"):
        build_paper_figures(tmp_path / "empty", tmp_path / "paper", surface_run=run_dir, hrir=hrir.label,
                            separations=(30.0,), formats=("png",), frozen_gain_db=20.0)
