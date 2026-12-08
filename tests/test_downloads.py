from dataclasses import replace
from pathlib import Path

import aar_benchmark.downloads as downloads
from aar_benchmark.downloads import FULL_SPEAKERS, SMOKE_SPEAKERS, download_plan
from aar_benchmark.models import (
    AttentionConfig,
    AudioConfig,
    BenchmarkConfig,
    HrirConfiguration,
    OracleCondition,
    SpatialConfig,
    SpatialEnvelopeConfig,
)


def _config(tmp_path: Path) -> BenchmarkConfig:
    return BenchmarkConfig(
        experiment_id="download_test",
        seed=1,
        ears_root=tmp_path / "EARS",
        mmhr_sofa=tmp_path / "MMHR-HRIR" / "KEMAR_s.sofa",
        output_root=tmp_path / "outputs",
        audio=AudioConfig(44100, 4.0, -26.0),
        speaker_counts={"train": 2, "validation": 2, "test": 2},
        segments_per_speaker=1,
        scene_counts={"train": 1, "validation": 1, "test": 1},
        spatial=SpatialConfig((0, 1), 0.0, "left", ((-30.0, 30.0),)),
        attention=AttentionConfig("source_a", 0.0, 30.0, 10.0),
        oracle_conditions=(
            OracleCondition("UNPROC", 0.0, float("inf")),
            OracleCondition("ORACLE0", 0.0, float("inf")),
        ),
        spatial_envelope=SpatialEnvelopeConfig(
            hrir_configurations=(
                HrirConfiguration(
                    "KEMAR",
                    "ears",
                    tmp_path / "MMHR-HRIR" / "KEMAR_s.sofa",
                    (0, 1),
                ),
            ),
            scene_centers_deg=(-30.0, 0.0, 30.0),
            source_separations_deg=(30.0, 60.0),
            source_azimuth_range_deg=(-90.0, 90.0),
            sigma_values_deg=(20.0, 30.0),
        ),
    )


def test_smoke_download_plan_is_minimal_and_reproducible(tmp_path: Path) -> None:
    plan = download_plan(_config(tmp_path), "smoke")

    archives = [asset for asset in plan if asset.archive]
    sofas = [asset for asset in plan if asset.name.endswith(".sofa")]
    assert tuple(asset.name for asset in archives) == SMOKE_SPEAKERS
    assert [asset.name for asset in sofas] == ["KEMAR_s.sofa"]
    assert len(plan) == 9


def test_smoke_download_honors_configured_short_sofa(tmp_path: Path) -> None:
    config = _config(tmp_path)
    config = replace(config, mmhr_sofa=tmp_path / "MMHR-HRIR" / "Head_s.sofa")

    sofas = [asset for asset in download_plan(config, "smoke") if asset.name.endswith(".sofa")]

    # Primary SOFA first, then every SOFA used by the HRIR configurations.
    assert [asset.name for asset in sofas] == ["Head_s.sofa", "KEMAR_s.sofa"]


def test_full_download_plan_contains_every_speaker_and_short_sofas(tmp_path: Path) -> None:
    plan = download_plan(_config(tmp_path), "full")

    archives = [asset for asset in plan if asset.archive]
    sofas = {asset.name for asset in plan if asset.name.endswith(".sofa")}
    assert tuple(asset.name for asset in archives) == FULL_SPEAKERS
    assert sofas == {"KEMAR_s.sofa", "Head_s.sofa", "DADEC_s.sofa", "BKwHA_s.sofa"}
    assert len(plan) == 113


def test_first_run_prompt_selects_smoke(monkeypatch, tmp_path: Path) -> None:
    selected: list[str] = []
    monkeypatch.setattr(downloads.sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr("builtins.input", lambda _: "s")
    monkeypatch.setattr(
        downloads,
        "download_datasets",
        lambda _config, scope: selected.append(scope),
    )

    accepted = downloads.offer_download(
        _config(tmp_path),
        ["EARS directory not found: test", "MMHR-HRIR SOFA file not found: test"],
    )

    assert accepted is True
    assert selected == ["smoke"]


def test_first_run_check_never_prompts_noninteractive(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(downloads.sys.stdin, "isatty", lambda: False)
    monkeypatch.setattr(
        "builtins.input",
        lambda _: (_ for _ in ()).throw(AssertionError("input should not be called")),
    )

    assert downloads.offer_download(_config(tmp_path), ["EARS directory not found: test"]) is False
