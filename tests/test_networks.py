"""Network stage: leakage fit, tables, leave-one-dyad-out width check and the ONNX path."""
from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from aar_benchmark.networks import equivalent_leakage
from aar_benchmark.sigma_robustness import sigma_star_cross_validation

ROOT = Path(__file__).resolve().parents[1]


def test_equivalent_leakage_recovers_known_coefficients():
    rng = np.random.default_rng(0)
    target, interferer = rng.standard_normal((4000, 2)), rng.standard_normal((4000, 2))
    delay = 24
    estimate = np.zeros_like(target)
    estimate[delay:] = 0.8 * target[:-delay] + 0.08 * interferer[:-delay]
    fit = equivalent_leakage(estimate, target, interferer, delay)
    assert fit["leak_eq_db"] == pytest.approx(20.0, abs=1e-6)
    assert fit["retention_db"] == pytest.approx(20 * np.log10(0.8), abs=1e-6)
    assert fit["sar_db"] > 100


def _sigma_rows() -> pd.DataFrame:
    rows = []
    # dyads prefer sigma 10 at tau = 0; the analytical width (multiplier 1) is 12
    for dyad, offset in (("dyad_01", 0.00), ("dyad_02", 0.01), ("dyad_03", -0.01), ("dyad_04", 0.02)):
        for delay in (0.0, 5.0):
            for sigma, multiplier, value in ((6.0, 0.5, 0.10), (10.0, 10 / 12, 0.20), (12.0, 1.0, 0.18)):
                rows.append({"pair_id": dyad, "source_separation_deg": 30.0, "estimate_delay_ms": delay,
                             "sigma_deg": sigma, "sigma_multiplier": multiplier, "sigma_policy": "grid",
                             "direct_path": True, "maximum_gain_db": 20.0, "separator_sdr_db": np.inf,
                             "angular_mean_mbstoi": 0.5 + value + offset - 0.05 * delay,
                             "angular_mean_mbstoi_unprocessed": 0.5})
    frame = pd.DataFrame(rows)
    # the analytical width belongs to the absolute grid only through sigma 6/10 here
    return frame


def test_sigma_star_cross_validation_is_out_of_sample():
    lodo = sigma_star_cross_validation(_sigma_rows().assign(sigma_deg=lambda f: f.sigma_deg), 20.0)
    assert set(lodo["held_out_dyad"]) == {"dyad_01", "dyad_02", "dyad_03", "dyad_04"}
    assert (lodo["sigma_star_lodo_deg"] == 10.0).all()
    assert np.allclose(lodo["lodo_minus_analytical"], 0.02)
    with pytest.raises(ValueError, match="three dyads"):
        sigma_star_cross_validation(_sigma_rows().query("pair_id in ['dyad_01', 'dyad_02']"), 20.0)


def _network_run(tmp_path: Path) -> Path:
    rows = []
    for dyad in range(3):
        for net, delay in (("NET-A", 96), ("NET-B", 24)):
            for precision, loss in (("fp32", 0.0), ("int8", 0.004)):
                for offset in ((0.0, 4.0) if precision == "fp32" else (0.0,)):
                    for separation in (20.0, 60.0):
                        rows.append({"pair_id": f"dyad_0{dyad}", "network": net, "precision": precision,
                                     "delivery_samples": delay, "source_separation_deg": separation,
                                     "interferer_side": 1, "target_offset_deg": offset, "maximum_gain_db": 20.0,
                                     "mbstoi_unprocessed": 0.5, "mbstoi_oracle0": 0.7, "mbstoi_oracle_d": 0.68,
                                     "mbstoi_network": 0.65 - loss - 0.01 * offset + 0.01 * dyad,
                                     "si_sdr_db": 15.0, "leak_eq_db": 18.0, "retention_db": -0.5, "sar_db": 12.0})
    base = tmp_path / "networks"
    base.mkdir()
    pd.DataFrame(rows).to_csv(base / "network_scores.csv", index=False)
    models = [{"network": n, "precision": p, "delivery_samples": d, "sample_rate_hz": 44100, "parameters": 5e5,
               "gflop_per_s": 1.4, "size_bytes": 2e6 if p == "fp32" else 8e5, "snr_vs_torch_db": 120 if p == "fp32"
               else 25.0} for n, d in (("NET-A", 96), ("NET-B", 24)) for p in ("fp32", "int8")]
    pd.DataFrame(models).to_csv(base / "network_models.csv", index=False)
    timing = [{"network": m["network"], "precision": m["precision"], "rtf_cpu_1thread": 0.1, "machine": "test"}
              for m in models]
    pd.DataFrame(timing).to_csv(base / "network_timing.csv", index=False)
    haspi = [{"pair_id": f"dyad_0{d}", "network": n, "audiogram": a, "source_separation_deg": 60.0,
              "interferer_side": 1, "haspi_gain_over_unprocessed_mean": 0.2,
              "haspi_gain_over_amplified_unprocessed_mean": 0.1, "ideal_haspi_gain_over_unprocessed_mean": 0.3,
              "ideal_haspi_gain_over_amplified_unprocessed_mean": 0.15}
             for d in range(3) for n in ("NET-A", "NET-B") for a in ("NH", "N3", "S2")]
    pd.DataFrame(haspi).to_csv(base / "network_haspi.csv", index=False)
    return tmp_path


def test_network_tables_use_delta_notation(tmp_path):
    from aar_benchmark.network_tables import write_network_tables
    run = _network_run(tmp_path)
    paths = write_network_tables(run)
    main = pd.read_csv(run / "networks" / "tables" / "network_results.csv")
    assert {"ΔMBSTOI vs UNPROC", "ΔMBSTOI vs ORACLE0", "ΔHASPI N3 raw", "ΔHASPI S2 B", "Params (M)"} <= set(main)
    assert "ΔMBSTOI vs UNPROC, δ = 4°" in main
    assert set(main["Network"]) == {"NET-A", "NET-B", "ORACLE_D", "ORACLE0"}
    assert main.loc[main.Network == "NET-A", "ΔMBSTOI vs UNPROC"].item().startswith("+0.160 ±")
    quant = pd.read_csv(run / "networks" / "tables" / "network_quantization.csv")
    assert quant.loc[(quant.Network == "NET-A") & (quant.Precision == "int8"), "ΔMBSTOI vs fp32"].item() \
        .startswith("-0.0040")
    tex = (run / "networks" / "tables" / "network_results.tex").read_text()
    assert r"$\Delta$MBSTOI" in tex and "B =" not in tex
    assert all(path.is_file() for path in paths)


def test_network_tables_reconstruct_oracle_haspi_delta(tmp_path):
    from aar_benchmark.network_tables import write_network_tables
    run = _network_run(tmp_path)
    path = run / "networks" / "network_haspi.csv"
    haspi = pd.read_csv(path).drop(columns="ideal_haspi_gain_over_unprocessed_mean")
    haspi = haspi.assign(ideal_haspi_mean=0.8, unprocessed_haspi_mean=0.5)
    haspi.to_csv(path, index=False)

    write_network_tables(run)

    main = pd.read_csv(run / "networks" / "tables" / "network_results.csv")
    oracle = main.loc[main.Network == "ORACLE0"]
    assert oracle["ΔHASPI NH raw"].item().startswith("+0.300 ±")


def test_run_directory_is_bound_to_its_configuration(tmp_path):
    from aar_benchmark.runner import _bind
    _bind(tmp_path, {"config": "a.yaml", "config_sha256": "aaa"})
    _bind(tmp_path, {"config": "a.yaml", "config_sha256": "aaa"})
    assert json.loads((tmp_path / "provenance.json").read_text())["config_sha256"] == "aaa"
    with pytest.raises(ValueError, match="another configuration"):
        _bind(tmp_path, {"config": "b.yaml", "config_sha256": "bbb"})


def test_configuration_declares_every_stage():
    from aar_benchmark.config import load_config
    from aar_benchmark.runner import enabled_stages
    config = load_config(ROOT / "configs" / "jaes.yaml")
    assert enabled_stages(config) == ["envelope", "sigma_grid", "surface", "gain_sweep", "haspi_separator",
                                      "control_path", "networks", "figures"]
    assert len(config.networks.checkpoints) == 6
    assert set(config.networks.haspi_separations_deg) == set(config.haspi_requirements.source_separations_deg)


def test_onnx_export_and_scene_evaluation(tmp_path, monkeypatch):
    pytest.importorskip("torch")
    pytest.importorskip("onnxruntime")
    from aar_benchmark import networks
    from aar_benchmark.config import load_config
    from test_system_requirements import _fixture
    real = load_config(ROOT / "configs" / "jaes.yaml").networks
    checkpoint = next(c for c in real.checkpoints if c.name == "SMALL-RAW-L16")
    if not checkpoint.path.is_file():
        pytest.skip("model submodule not initialised (scripts/setup.sh)")
    config, pair, _ = _fixture(tmp_path)
    config = replace(config, audio=replace(config.audio, sample_rate_hz=44100),
                     networks=replace(real, checkpoints=(checkpoint,), expected_commit="",
                                      source_separations_deg=(60.0,), target_offsets_deg=(0.0, 4.0),
                                      haspi_separations_deg=(), evaluation_duration_s=0.5, timing_repeats=1))
    monkeypatch.setattr(networks, "network_pairs", lambda _config: [pair])
    monkeypatch.setattr(networks, "mbstoi_score", lambda cl, cr, dl, dr, rate, coarse: float(np.mean(dl * cl)))
    models = networks.export_networks(config, tmp_path / "run")
    assert list(models["precision"]) == ["fp32", "fp16", "int8"]
    fp32 = models.set_index("precision").loc["fp32"]
    assert fp32["max_abs_error_vs_torch"] < 1e-4 and fp32["delivery_samples"] == 24
    assert models.set_index("precision").loc["int8", "size_bytes"] < fp32["size_bytes"]
    again = networks.export_networks(config, tmp_path / "run")  # resumes from export.json
    assert list(again["sha256"]) == list(models["sha256"])
    scores = networks.evaluate_network_pair(config, pair, networks._graphs(models, tmp_path / "run"))[0]
    assert len(scores) == 2 * 3 + 2  # two sides x three precisions + fp32 at delta = 4
    assert np.isfinite(scores[["mbstoi_network", "si_sdr_db", "leak_eq_db"]].to_numpy()).all()


def test_network_figure_from_scores(tmp_path):
    from aar_benchmark.paper_figures import build_paper_figures
    run = _network_run(tmp_path)
    outputs = build_paper_figures(run, tmp_path / "paper", formats=("png",))
    assert "fig08_networks.png" in {path.name for path in outputs}
