"""Freeze the speech dyads of outputs/jaes_kemar_local_001 (file lists and hashes only).

Before commit 53d5c27, ``system_requirements.complete_cycles: true`` also filtered the
sentence pool of ``select_ears_style_pairs``; local_001's MBSTOI stages (regular style)
were selected that way, its HASPI stages (seven styles) with ``complete_cycles: false``.
This script reproduces exactly those selections into a manifest in the ``speech.
frozen_manifest`` format, so every campaign reads the same sentences regardless of flags:

    PYTHONPATH=src python scripts/freeze_local001_manifest.py \\
        --config configs/jaes_kemar_g20.yaml --output configs/manifests/jaes_kemar_local001_speech.json
"""
from __future__ import annotations

import argparse
import json
from dataclasses import replace
from pathlib import Path

from aar_benchmark.config import load_config
from aar_benchmark.models import SpeechItem
from aar_benchmark.provenance import atomic_text, file_digest, fingerprint
from aar_benchmark.sigma_intelligibility import select_ears_style_pairs

STYLES = ("regular", "loud", "whisper", "slow", "fast", "lowpitch", "highpitch")
COMPLETE_CYCLES_STYLES = ("regular",)


def build(config, styles=STYLES, pairs_per_style: int = 3, complete_cycles_styles=COMPLETE_CYCLES_STYLES) -> dict:
    config = replace(config, frozen_manifest=None)

    def record(item: SpeechItem) -> dict:
        return {"item_id": item.item_id, "speaker_id": item.speaker_id, "split": item.split,
                "path": item.path.relative_to(config.ears_root).as_posix(), "sha256": file_digest(item.path)}

    pairs, speech, speakers = [], {}, set()
    for style in styles:
        selection = replace(config, system_requirements=replace(
            config.system_requirements, complete_cycles=style in complete_cycles_styles))
        for pair in select_ears_style_pairs(selection, (style,), pairs_per_style):
            pairs.append({"pair_id": pair.pair_id, "style": style, "split": pair.target.split,
                          "target": record(pair.target), "interferer": record(pair.interferer)})
            for item in (pair.target, pair.interferer):
                speech.setdefault(item.item_id, record(item))
                speakers.add(item.speaker_id)
    body = {"schema": 1, "seed": config.seed,
            "speakers": {"train": [], "validation": sorted(speakers), "test": []},
            "pairs": pairs, "speech": list(speech.values()),
            "selection": {"styles": list(styles), "pairs_per_style": pairs_per_style,
                          "complete_cycles_styles": list(complete_cycles_styles),
                          "note": "Sentences of outputs/jaes_kemar_local_001: regular as its MBSTOI stages "
                                  "(complete_cycles true, before commit 53d5c27); the other six styles as "
                                  "its HASPI stages (complete_cycles false)."},
            "usage": "Validation dyads only; no listed speaker may enter separator training."}
    body["manifest_sha256"] = fingerprint(body)
    return body


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit(f"refusing to overwrite {args.output}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    atomic_text(args.output, json.dumps(build(load_config(args.config)), indent=2, sort_keys=True))
    print(args.output)


if __name__ == "__main__":
    main()
