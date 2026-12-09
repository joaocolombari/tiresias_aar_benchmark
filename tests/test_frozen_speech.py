"""The campaign configs read the frozen dyads of outputs/jaes_kemar_local_001."""
from dataclasses import replace
from pathlib import Path

import pytest

from aar_benchmark.config import load_config
from aar_benchmark.haspi_requirements import _system_pairs
from aar_benchmark.sigma_intelligibility import select_ears_style_pairs
from aar_benchmark.sigma_robustness import robustness_pairs

ROOT = Path(__file__).resolve().parents[1]
CONFIGS = ("jaes_kemar.yaml", "jaes_kemar_g20.yaml", "jaes_kemar_g20_fig7_full.yaml")
# outputs/jaes_kemar_local_001, regular style (target, interferer).
LOCAL_001 = {
    "dyad_01": ("p103/sentences_23_regular.wav", "p102/sentences_01_regular.wav"),
    "dyad_02": ("p101/sentences_02_regular.wav", "p002/sentences_23_regular.wav"),
    "dyad_03": ("p100/sentences_24_regular.wav", "p001/sentences_20_regular.wav"),
}


def _config(name: str):
    config = load_config(ROOT / "configs" / name)
    if not config.ears_root.is_dir():
        pytest.skip("local EARS corpus not available")
    return config


def _paths(config, pairs) -> dict:
    return {p.pair_id: (p.target.path.relative_to(config.ears_root.resolve()).as_posix(),
                        p.interferer.path.relative_to(config.ears_root.resolve()).as_posix()) for p in pairs}


@pytest.mark.parametrize("name", CONFIGS)
def test_campaign_configs_reproduce_local_001_sentences(name):
    config = _config(name)
    assert config.frozen_manifest == ROOT / "configs" / "manifests" / "jaes_kemar_local001_speech.json"
    assert _paths(config, robustness_pairs(config)) == LOCAL_001
    regular = [p for p in _system_pairs(config) if p.style == "regular"]
    assert _paths(config, regular) == LOCAL_001


def test_complete_cycles_cannot_change_frozen_pairs():
    config = _config("jaes_kemar_g20.yaml")
    styles = config.system_requirements.speech_styles
    selected = []
    for flag in (True, False):
        toggled = replace(config, system_requirements=replace(config.system_requirements, complete_cycles=flag))
        selected.append(select_ears_style_pairs(toggled, styles, 3))
    assert selected[0] == selected[1]
    assert len(selected[0]) == 3 * len(styles)


def test_frozen_dyad_03_equals_unfrozen_selection():
    """dyad_03 never changed, so its pairs (and cached metric cells) are identical."""
    config = _config("jaes_kemar_g20.yaml")
    frozen = {p.pair_id: p for p in robustness_pairs(config)}
    unfrozen = {p.pair_id: p for p in select_ears_style_pairs(replace(config, frozen_manifest=None), ("regular",), 3)}
    assert frozen["dyad_03"].target.path.resolve() == unfrozen["dyad_03"].target.path.resolve()
    assert frozen["dyad_03"].interferer.path.resolve() == unfrozen["dyad_03"].interferer.path.resolve()
    assert frozen["dyad_03"].target.item_id == unfrozen["dyad_03"].target.item_id
