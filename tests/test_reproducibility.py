from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import soundfile as sf

from aar_benchmark.provenance import (atomic_csv, cached_metric, file_digest,
    require_compatible_run)
from aar_benchmark.sigma_intelligibility import (
    _task_checkpoint_path, select_ears_style_pairs, summarize_sigma_intelligibility)
from aar_benchmark.system_requirements import (_checkpoint_token, control_duration_s, control_speech,
                                               run_system_requirements)
from aar_benchmark.haspi_requirements import _checkpoint_token as haspi_token
from aar_benchmark.metrics import spatial_cues, separator_metrics
from aar_benchmark.statistics import precision_plan, write_comparison_groups
from aar_benchmark.manifests import freeze_manifest, read_frozen
from aar_benchmark.pipeline import prepare_run
from aar_benchmark.batches import materialize_batch, factorial_manifest
from aar_benchmark.batches import run_adapter, collect_batches
from aar_benchmark.pipeline import evaluate_separator
from test_system_requirements import _fixture, _fake_mbstoi


def _corpus(tmp_path):
    config, _, hrir = _fixture(tmp_path)
    for index in range(6):
        directory = config.ears_root / f"s{index:02}"
        directory.mkdir()
        time = np.arange(13 * config.audio.sample_rate_hz) / config.audio.sample_rate_hz
        sf.write(directory / "sentences_01_regular.wav",
                 .1 * np.sin(2 * np.pi * (200 + 37 * index) * time), config.audio.sample_rate_hz)
    return replace(config,
        sigma_intelligibility=replace(config.sigma_intelligibility, speech_styles=("regular",),
                                      pairs_per_style=1, convergence_pair_count=1),
        system_requirements=replace(config.system_requirements, speech_styles=("regular",),
                                   pairs_per_style=1, pair_selection_mode="speaker_disjoint")), hrir


def test_checkpoints_cover_scientific_inputs_but_not_workers(tmp_path):
    config, pair, hrir = _fixture(tmp_path)
    token = _checkpoint_token(config, pair, hrir)
    changed = replace(config, sigma_intelligibility=replace(config.sigma_intelligibility,
                                                           mbstoi_grid_coarseness=5))
    assert token != _checkpoint_token(changed, pair, hrir)
    assert token != _checkpoint_token(config, pair, replace(hrir, receiver_indices=(1, 0)))
    assert token != _checkpoint_token(replace(config, seed=config.seed + 1), pair, hrir)
    leakage = replace(config, system_requirements=replace(config.system_requirements,
                                                        leakage_sdr_db=(float("inf"), 0.0)))
    assert token == _checkpoint_token(leakage, pair, hrir, "control")
    assert _checkpoint_token(config, pair, hrir, "leakage") != _checkpoint_token(leakage, pair, hrir, "leakage")
    # Content, not just file paths, identifies the scene.
    pair.target.path.write_bytes(pair.target.path.read_bytes() + b"\0")
    assert token != _checkpoint_token(config, pair, hrir)


def test_sigma_checkpoint_covers_metric_and_content(tmp_path):
    config, pair, hrir = _fixture(tmp_path)
    def key(c):
        return _task_checkpoint_path(tmp_path, c, pair, hrir, {30.: (12.,)}, _fake_mbstoi, "coarse", 4.)
    original = key(config)
    assert original != key(replace(config, seed=44))
    assert original != key(replace(config, sigma_intelligibility=replace(
        config.sigma_intelligibility, mbstoi_grid_coarseness=2)))


def test_haspi_checkpoint_covers_own_subgrid(tmp_path):
    config, pair, hrir = _fixture(tmp_path)
    profile = replace(config.haspi_requirements,
        audiogram_csv=Path(__file__).parents[1] / "src/aar_benchmark/resources/bisgaard_2010_audiograms.csv")
    config = replace(config, haspi_requirements=profile)
    before = haspi_token(config, pair, hrir, "control", None)
    changed = replace(config, haspi_requirements=replace(profile, control_delays_ms=(0., 40.)))
    assert before != haspi_token(changed, pair, hrir, "control", None)
    workers = replace(config, system_requirements=replace(config.system_requirements, workers=4))
    assert before == haspi_token(workers, pair, hrir, "control", None)


def test_haspi_required_sdr_is_included_before_adaptive_refinement(tmp_path, monkeypatch):
    config, pair, hrir = _fixture(tmp_path)
    config = replace(config, haspi_requirements=replace(
        config.haspi_requirements, enabled=True, separator_sdr_db=(float("inf"), 5., 0.)))
    monkeypatch.setattr("aar_benchmark.system_requirements.select_ears_style_pairs",
                        lambda *args, **kwargs: [pair])
    directory = tmp_path / "requirements"
    run_system_requirements(config, directory, metric=_fake_mbstoi, stage="coarse")
    trials = pd.read_csv(directory / "metrics/separator_sdr_trials.csv")
    assert {float("inf"), 5., 0.}.issubset(set(trials.separator_sdr_db))


def test_scalar_cache_is_exact_and_resumes_cells(tmp_path, monkeypatch):
    monkeypatch.setenv("AAR_METRIC_CACHE", str(tmp_path / "cells"))
    calls = []
    @cached_metric
    def sample_metric(array, scale):
        calls.append(True)
        return float(array.sum() * scale)
    signal = np.arange(7, dtype=float)
    assert sample_metric(signal, 2) == 42
    assert sample_metric(signal.copy(), 2) == 42
    assert len(calls) == 1
    assert sample_metric(signal, 3) == 63
    assert len(calls) == 2
    assert not list(tmp_path.rglob("*.tmp"))


def test_atomic_table_replacement(tmp_path):
    path = tmp_path / "checkpoint.csv"
    atomic_csv(pd.DataFrame({"value": [1, 2]}), path)
    atomic_csv(pd.DataFrame({"value": [3]}), path)
    assert pd.read_csv(path).value.tolist() == [3]
    assert not list(tmp_path.glob("*.tmp"))


def test_complete_cycles_require_natural_speech(tmp_path):
    config, pair, _ = _fixture(tmp_path)
    config = replace(config, system_requirements=replace(config.system_requirements,
        complete_cycles=True, evaluation_duration_s=4., source_separations_deg=(180.,),
        angular_velocities_deg_s=(30., 120.)))
    assert control_duration_s(config, 180, 30) == 12
    assert control_duration_s(config, 180, 120) == 6
    with pytest.raises(ValueError, match="Natural speech too short"):
        control_speech(config, pair, 180, 30)


def test_multi_hats_are_not_pooled_and_paired_equivalence(tmp_path):
    rows = [{"pair_id": f"dyad_{i}", "hrir_configuration": label, "source_separation_deg": 60.,
             "sigma_deg": sigma, "speech_style": "regular", "head_yaw_deg": angle,
             "mbstoi": value, "mbstoi_unprocessed": .4, "mbstoi_gain": value - .4}
        for label, scores in (("A:ears", (.8, .7)), ("B:ears", (.6, .9)))
        for i in range(3) for sigma, value in zip((12., 24.), scores)
        for angle in (-30., 0., 30.)]
    policy = pd.DataFrame([{"source_separation_deg": 60., "sigma_deg": s, "optimal": s == 24}
                           for s in (12., 24.)])
    ranking, pairs = summarize_sigma_intelligibility(pd.DataFrame(rows), policy, .01, 200, 1)
    winners = ranking.loc[ranking.intelligibility_rank == 1].set_index("hrir_configuration")
    assert winners.loc["A:ears", "sigma_deg"] == 12
    assert winners.loc["B:ears", "sigma_deg"] == 24
    assert ranking.speech_pair_count.eq(3).all()
    assert ranking.loc[ranking.intelligibility_rank != 1, "noninferior_to_best"].eq(False).all()


def test_frozen_partitions_portable_disjoint_and_checked(tmp_path):
    config, _ = _corpus(tmp_path)
    path = freeze_manifest(config, tmp_path / "frozen.json")
    frozen = replace(config, frozen_manifest=path)
    body = read_frozen(frozen)
    a, b, c = (set(body["speakers"][s]) for s in ("train", "validation", "test"))
    assert not a & b and not a & c and not b & c
    pairs = select_ears_style_pairs(frozen)
    assert len(pairs) == 1
    assert not Path(body["pairs"][0]["target"]["path"]).is_absolute()
    with pytest.raises(FileExistsError):
        freeze_manifest(config, path)
    selected = pairs[0].target.path
    selected.write_bytes(selected.read_bytes() + b"\0")
    with pytest.raises(ValueError, match="Frozen speech content changed"):
        select_ears_style_pairs(frozen)


def test_materialization_is_bounded_resumable_and_checksummed(tmp_path):
    config, _ = _corpus(tmp_path)
    run_dir = prepare_run(config, "batch-test", evaluate_oracles=False)
    manifest = factorial_manifest(config, run_dir)
    assert len(pd.read_csv(manifest)) == 2
    batch = materialize_batch(config, run_dir, 0, 1)
    assert len(list((batch / "scenes").iterdir())) == 1
    scene = next((batch / "scenes").iterdir())
    digest = file_digest(scene / "mixture.wav")
    assert materialize_batch(config, run_dir, 0, 1) == batch
    assert file_digest(scene / "mixture.wav") == digest
    require_compatible_run(config, batch)
    (scene / "mixture.wav").write_bytes(b"corrupt")
    with pytest.raises(ValueError, match="Batch audio changed"):
        materialize_batch(config, run_dir, 0, 1)


def test_resume_rejects_changed_preparation(tmp_path):
    config, _ = _corpus(tmp_path)
    directory = prepare_run(config, "resume-test", evaluate_oracles=False)
    require_compatible_run(config, directory)
    changed = replace(config, audio=replace(config.audio, source_rms_dbfs=-20))
    with pytest.raises(ValueError, match="preparation changed"):
        require_compatible_run(changed, directory)


def test_spatial_diagnostics_known_gain_and_delay():
    rng = np.random.default_rng(42)
    mono = rng.normal(size=8000)
    reference = np.column_stack((mono, mono))
    estimate = np.column_stack((mono * 2, np.r_[np.zeros(2), mono[:-2]]))
    cues = spatial_cues(estimate, 8000)
    assert abs(cues["ild_db"] - 6.02) < .05
    assert abs(cues["itd_us"]) == 250
    scores = separator_metrics(reference, reference, reference, estimate, 8000)
    assert abs(scores["separator_a_ild_error_db"]) < 1e-10
    assert abs(scores["separator_a_itd_error_us"]) < 1e-10


def test_validation_rejects_dense_step_coarser_than_reduced(tmp_path):
    _fixture(tmp_path)
    from aar_benchmark.validation import validate_local
    with pytest.raises(ValueError, match="coarser"):
        validate_local(tmp_path / "config.yaml", tmp_path / "out", dense_angle_step=30)


def test_dense_reference_includes_reduced_winner(tmp_path):
    from aar_benchmark.validation import reference_sigma_candidates
    config, _, _ = _fixture(tmp_path)
    reduced = pd.DataFrame({"source_separation_deg": [30., 30.],
                            "intelligibility_rank": [1, 2], "sigma_deg": [24., 12.]})
    candidates = reference_sigma_candidates(config, reduced, dense_sigma_step=20)
    assert 24.0 in candidates[30.0]
    assert 12.0 not in candidates[30.0]


def test_validation_rejects_nonpositive_dense_steps(tmp_path):
    from aar_benchmark.validation import validate_local
    with pytest.raises(ValueError, match="must be positive"):
        validate_local(tmp_path / "config.yaml", tmp_path / "out", dense_sigma_step=0)
    with pytest.raises(ValueError, match="must be positive"):
        validate_local(tmp_path / "config.yaml", tmp_path / "out", dense_angle_step=-5)


def test_validation_status_serializes_numpy_scalars(tmp_path):
    import json as _json
    from aar_benchmark.provenance import atomic_text, canonical
    status = {"status": "passed" if np.bool_(True) else "failed",
              "model_checks": {"mbstoi_identity": np.float64(.99),
                               "haspi_repeat_error": np.float32(0.)},
              "conditions": [{"passed": np.bool_(False)}]}
    path = tmp_path / "summary.json"
    atomic_text(path, _json.dumps(canonical(status), indent=2))
    body = _json.loads(path.read_text())
    assert body["status"] == "passed"
    assert body["conditions"][0]["passed"] is False


def test_precision_planning_uses_dyads_and_flags_infeasibility(tmp_path):
    data = pd.DataFrame({"pair_id": ["a", "b", "c"] * 2,
                         "loss": [.1, -.1, 0] * 2})
    path, output = tmp_path / "pilot.csv", tmp_path / "plan.json"
    data.to_csv(path, index=False)
    precision_plan(path, "loss", output, max_dyads=30)
    body = json.loads(output.read_text())
    assert body["conditions"][0]["development_dyads"] == 3
    assert not body["conditions"][0]["feasible_under_cap"]


def test_batch_adapter_evaluation_and_completeness_gate(tmp_path, monkeypatch):
    import sys
    config, _ = _corpus(tmp_path)
    run_dir = prepare_run(config, "adapter-test", evaluate_oracles=False)
    batch = materialize_batch(config, run_dir, 0, 2)
    script = tmp_path / "perfect_adapter.py"
    script.write_text(
        "import json, shutil, sys\n"
        "from pathlib import Path\n"
        "scene, output = map(Path, sys.argv[1:3])\n"
        "for name in ('A', 'B'):\n"
        "    shutil.copyfile(scene / f'source_{name}.wav', output / f'estimate_{name}.wav')\n"
        "meta = json.loads((scene / 'scene.json').read_text())\n"
        "(output / 'result.json').write_text(json.dumps({'sample_rate_hz': meta['sample_rate_hz'], "
        "'delay_samples': 0, 'model_revision': 'test-perfect', "
        "'output_kind': 'independent_binaural_source_estimates'}))\n")
    spec = tmp_path / "adapter.json"
    spec.write_text(json.dumps({"command": [sys.executable, str(script), "{scene_dir}", "{output_dir}"]}))
    estimates = tmp_path / "estimates"
    assert run_adapter(batch, spec, estimates).is_file()
    # Fast integration metric; real-model validation is a separate explicit gate.
    monkeypatch.setattr("aar_benchmark.pipeline.binaural_intelligibility_metrics",
        lambda *a, **kw: {"output_mbstoi": 1., "oracle_mbstoi": 1., "mbstoi_loss_vs_oracle": 0.})
    evaluate_separator(config, batch, "PERFECT", estimates)
    path = collect_batches(run_dir, "PERFECT")
    frame = pd.read_csv(path)
    assert len(frame) == 2
    assert frame.output_snr_vs_oracle_db.min() > 100
    assert frame.mbstoi_loss_vs_oracle.abs().max() == 0
    assert frame.delay_measurement_status.eq("declared_only").all()
    # Deliberate duplicate scene is rejected rather than pooled as another unit.
    duplicate = run_dir / "batches" / "duplicate" / "metrics"
    duplicate.mkdir(parents=True)
    frame.to_csv(duplicate / "separator_PERFECT.csv", index=False)
    with pytest.raises(ValueError, match="Overlapping batches"):
        collect_batches(run_dir, "PERFECT")


def test_haspi_estimate_delay_stage(tmp_path):
    from aar_benchmark.haspi_requirements import _call_count, evaluate_haspi_estimate_delay_pair

    def fake_haspi(clean, degraded, rate, frequencies, levels, level1, seed):
        # Waveform correlation: sensitive to the delay of the reinforced copy.
        return float(np.corrcoef(clean, degraded)[0, 1])

    config, pair, hrir = _fixture(tmp_path)
    profile = replace(config.haspi_requirements, profiles=("N1",), estimate_delays_ms=(0.0, 20.0),
        audiogram_csv=Path(__file__).parents[1] / "src/aar_benchmark/resources/bisgaard_2010_audiograms.csv")
    config = replace(config, haspi_requirements=profile)
    frame = evaluate_haspi_estimate_delay_pair(config, pair, hrir, metric=fake_haspi)
    assert set(frame.estimate_delay_ms) == {0.0, 20.0}
    oracle0 = frame.loc[frame.estimate_delay_ms == 0.0]
    assert np.allclose(oracle0.haspi_loss_vs_ideal_mean, 0.0)
    delayed = frame.loc[frame.estimate_delay_ms == 20.0]
    assert (delayed.haspi_loss_vs_ideal_mean > 0).all()
    before = haspi_token(config, pair, hrir, "estimate_delay", None)
    changed = replace(config, haspi_requirements=replace(profile, estimate_delays_ms=(0.0, 40.0)))
    assert before != haspi_token(changed, pair, hrir, "estimate_delay", None)
    assert _call_count("estimate_delay", config, None) > 0
