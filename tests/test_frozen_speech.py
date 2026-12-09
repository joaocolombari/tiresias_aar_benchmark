"""The campaign configs read the frozen dyads of outputs/jaes_kemar_local_001."""
from dataclasses import replace
from pathlib import Path

import pytest

from aar_benchmark.config import load_config
from aar_benchmark.haspi_requirements import _system_pairs
from aar_benchmark.manifests import _load_item
from aar_benchmark.provenance import file_digest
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
# jaes_kemar_g20.yaml (09/12): dyad_01 replaced (p102/p103 reserved for the networks' test).
G20 = {**LOCAL_001, "dyad_01": ("p098/sentences_19_regular.wav", "p097/sentences_01_regular.wav")}
# jaes_kemar_g20.yaml (09/12, João): Brian's batch-1 scenes, regular style only.
BRIAN_BATCH1 = {
    "dyad_01": ("p096/sentences_16_regular.wav", "p097/sentences_02_regular.wav"),
    "dyad_02": ("p098/sentences_22_regular.wav", "p099/rainbow_01_regular.wav"),
    "dyad_03": ("p100/rainbow_06_regular.wav", "p101/sentences_20_regular.wav"),
}
BRIAN_VAL6 = {
    **BRIAN_BATCH1,
    "dyad_04": ("p090/rainbow_03_regular.wav", "p091/rainbow_07_regular.wav"),
    "dyad_05": ("p092/sentences_22_regular.wav", "p093/sentences_02_regular.wav"),
    "dyad_06": ("p094/rainbow_01_regular.wav", "p095/rainbow_02_regular.wav"),
}
MANIFESTS = {"jaes_kemar_g20.yaml": ("jaes_kemar_g20_brian_val6_speech.json", BRIAN_VAL6)}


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
    manifest, expected = MANIFESTS.get(name, ("jaes_kemar_local001_speech.json", LOCAL_001))
    assert config.frozen_manifest == ROOT / "configs" / "manifests" / manifest
    assert _paths(config, robustness_pairs(config)) == expected
    regular = [p for p in _system_pairs(config) if p.style == "regular"]
    assert _paths(config, regular) == expected


def test_complete_cycles_cannot_change_frozen_pairs():
    config = _config("jaes_kemar_g20.yaml")
    styles = config.system_requirements.speech_styles
    selected = []
    for flag in (True, False):
        toggled = replace(config, system_requirements=replace(config.system_requirements, complete_cycles=flag))
        selected.append(select_ears_style_pairs(toggled, styles, config.sigma_intelligibility.pairs_per_style))
    assert selected[0] == selected[1]
    assert len(selected[0]) == config.sigma_intelligibility.pairs_per_style * len(styles)


def test_frozen_dyad_03_equals_unfrozen_selection(tmp_path):
    """dyad_03 never changed, so its pairs (and cached metric cells) are identical.

    The unfrozen selection depends on the speakers present, so it runs on a corpus
    holding only the six local_001 speakers (links into the local EARS copy)."""
    config = _config("jaes_kemar.yaml")
    corpus = tmp_path / "EARS"
    corpus.mkdir()
    for speaker in ("p001", "p002", "p100", "p101", "p102", "p103"):
        if not (config.ears_root / speaker).is_dir():
            pytest.skip("local_001 speakers not available")
        (corpus / speaker).mkdir()  # file links: rglob does not descend into linked folders
        for source in (config.ears_root / speaker).glob("sentences_*.wav"):
            (corpus / speaker / source.name).symlink_to(source.resolve())
    config = replace(config, ears_root=corpus)
    frozen = {p.pair_id: p for p in robustness_pairs(config)}
    unfrozen = {p.pair_id: p for p in select_ears_style_pairs(replace(config, frozen_manifest=None), ("regular",), 3)}
    assert frozen["dyad_03"].target.path.resolve() == unfrozen["dyad_03"].target.path.resolve()
    assert frozen["dyad_03"].interferer.path.resolve() == unfrozen["dyad_03"].interferer.path.resolve()
    assert frozen["dyad_03"].target.item_id == unfrozen["dyad_03"].target.item_id


def test_frozen_items_accept_linked_speakers_and_reject_escapes(tmp_path):
    """Per-speaker links (server junctions to another drive) are inside the corpus."""
    elsewhere = tmp_path / "elsewhere" / "p100"
    elsewhere.mkdir(parents=True)
    (elsewhere / "sentences_24_regular.wav").write_bytes(b"RIFF")
    corpus = tmp_path / "EARS"
    corpus.mkdir()
    (corpus / "p100").symlink_to(elsewhere, target_is_directory=True)
    config = replace(_config("jaes_kemar_g20.yaml"), ears_root=corpus)
    record = {"item_id": "x", "speaker_id": "p100", "split": "validation",
              "path": "p100/sentences_24_regular.wav",
              "sha256": file_digest(elsewhere / "sentences_24_regular.wav")}
    assert _load_item(config, record).path == corpus / "p100" / "sentences_24_regular.wav"
    for bad in ("../elsewhere/p100/sentences_24_regular.wav", "/etc/passwd", "C:/x.wav"):
        with pytest.raises(ValueError, match="escapes"):
            _load_item(config, {**record, "path": bad})
