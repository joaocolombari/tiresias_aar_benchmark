from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from aar_benchmark.campaign import (
    parse_separator_spec,
    resolve_campaign_data,
    with_custom_data_paths,
)
from aar_benchmark.models import BenchmarkConfig


def test_parse_separator_spec_preserves_name_and_directory(tmp_path: Path) -> None:
    name, directory = parse_separator_spec(f"STAT={tmp_path}")
    assert name == "STAT"
    assert directory == tmp_path.resolve()


@pytest.mark.parametrize("value", ["STAT", "=missing-name", "missing-directory="])
def test_parse_separator_spec_rejects_incomplete_values(value: str) -> None:
    with pytest.raises(ValueError, match="NAME=ESTIMATES_DIRECTORY"):
        parse_separator_spec(value)


def test_custom_data_paths_update_primary_and_all_hrir_files(
    tmp_path: Path,
) -> None:
    ears = tmp_path / "EARS"
    mmhr = tmp_path / "MMHR-HRIR"
    ears.mkdir()
    mmhr.mkdir()
    config = _minimal_config(tmp_path)

    resolved = with_custom_data_paths(config, ears, mmhr)

    assert resolved.ears_root == ears.resolve()
    assert resolved.mmhr_sofa == (mmhr / "KEMAR_s.sofa").resolve()
    assert [item.sofa_path for item in resolved.spatial_envelope.hrir_configurations] == [
        (mmhr / "KEMAR_s.sofa").resolve(),
        (mmhr / "Head_s.sofa").resolve(),
    ]


def test_auto_data_prompt_accepts_existing_custom_paths(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config = _minimal_config(tmp_path)
    ears = tmp_path / "external" / "EARS"
    mmhr = tmp_path / "external" / "MMHR-HRIR"
    answers = iter(("c", str(ears), str(mmhr)))
    expected = with_custom_data_paths(config, ears, mmhr)
    monkeypatch.setattr(
        "aar_benchmark.campaign._validate_campaign_data",
        lambda candidate: candidate,
    )
    monkeypatch.setattr(
        "aar_benchmark.campaign.doctor",
        lambda candidate: {"errors": ["EARS directory not found"]},
    )

    resolved = resolve_campaign_data(
        config,
        data_scope="auto",
        prompt=lambda _: next(answers),
        interactive=True,
    )

    assert resolved == expected


def _minimal_config(tmp_path: Path) -> BenchmarkConfig:
    from aar_benchmark.config import load_config

    pilot = Path(__file__).parents[1] / "configs" / "pilot.yaml"
    config = load_config(pilot)
    hrir_configurations = (
        replace(
            config.spatial_envelope.hrir_configurations[0],
            sofa_path=tmp_path / "configured" / "KEMAR_s.sofa",
        ),
        replace(
            config.spatial_envelope.hrir_configurations[0],
            hats="HEAD",
            sofa_path=tmp_path / "configured" / "Head_s.sofa",
        ),
    )
    return replace(
        config,
        ears_root=tmp_path / "configured" / "EARS",
        mmhr_sofa=tmp_path / "configured" / "KEMAR_s.sofa",
        spatial_envelope=replace(
            config.spatial_envelope,
            hrir_configurations=hrir_configurations,
        ),
    )
