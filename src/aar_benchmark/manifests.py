"""Portable, immutable speaker and file contracts shared with separator training."""
from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path, PurePosixPath

from .models import BenchmarkConfig, SpeechItem
from .provenance import atomic_text, file_digest, fingerprint


def freeze_manifest(config: BenchmarkConfig, destination: Path) -> Path:
    from .datasets import discover_ears
    from .sigma_intelligibility import select_ears_style_pairs, _stable_order

    if destination.exists():
        raise FileExistsError(f"frozen manifest already exists: {destination}")
    if config.system_requirements.pair_selection_mode != "speaker_disjoint":
        raise ValueError("A definitive frozen manifest requires speaker_disjoint selection.")
    selection = replace(config, frozen_manifest=None)
    validation = select_ears_style_pairs(selection)
    used = {s for p in validation for s in (p.target.speaker_id, p.interferer.speaker_id)}
    test = select_ears_style_pairs(selection, config.system_requirements.speech_styles,
                                  config.system_requirements.pairs_per_style,
                                  excluded_speakers=used, selection_namespace="system-test", split="test")
    test_speakers = {s for p in test for s in (p.target.speaker_id, p.interferer.speaker_id)}
    grouped = discover_ears(config.ears_root)
    available = sorted(set(grouped) - used - test_speakers)
    train_count = config.speaker_counts["train"]
    if len(available) < train_count:
        raise ValueError(f"Need {train_count} additional training speakers; only {len(available)} available.")
    train = [p.name for p in _stable_order([Path(s) for s in available], config.seed, "frozen-train")[:train_count]]

    def item_record(item: SpeechItem) -> dict:
        return {"item_id": item.item_id, "speaker_id": item.speaker_id, "split": item.split,
                "path": item.path.relative_to(config.ears_root).as_posix(),
                "sha256": file_digest(item.path)}

    pairs = [{"pair_id": p.pair_id, "style": p.style, "split": p.target.split,
              "target": item_record(p.target), "interferer": item_record(p.interferer)}
             for p in validation + test]
    speakers = {"train": train, "validation": sorted(used), "test": sorted(test_speakers)}
    speech = []
    for split, ids in speakers.items():
        for speaker in ids:
            paths = _stable_order(grouped[speaker], config.seed, "frozen-files", config.ears_root)
            for index, path in enumerate(paths[:config.segments_per_speaker]):
                speech.append(item_record(SpeechItem(f"{speaker}_{index:02d}", speaker, split, path)))
    body = {"schema": 1, "seed": config.seed, "speakers": speakers, "pairs": pairs, "speech": speech,
            "usage": "All files of listed training speakers may be used for training; no validation/test speaker may enter training."}
    body["manifest_sha256"] = fingerprint(body)
    atomic_text(destination, json.dumps(body, indent=2, sort_keys=True))
    return destination


def read_frozen(config: BenchmarkConfig) -> dict:
    body = json.loads(config.frozen_manifest.read_text())
    checksum = body.pop("manifest_sha256")
    if fingerprint(body) != checksum:
        raise ValueError("Frozen manifest checksum mismatch.")
    groups = [set(body["speakers"][s]) for s in ("train", "validation", "test")]
    if any(groups[i] & groups[j] for i in range(3) for j in range(i)):
        raise ValueError("Frozen manifest contains overlapping speaker partitions.")
    if body["seed"] != config.seed:
        raise ValueError("Frozen manifest seed does not match configuration.")
    return body


def _load_item(config: BenchmarkConfig, record: dict) -> SpeechItem:
    # Lexical check: corpus speakers may be links (e.g. Windows junctions to another
    # drive), so the resolved file need not lie under the resolved corpus root.
    relative = PurePosixPath(record["path"])
    if relative.is_absolute() or ".." in relative.parts or ":" in record["path"]:
        raise ValueError("Frozen manifest path escapes corpus root.")
    path = config.ears_root / Path(*relative.parts)
    if file_digest(path) != record["sha256"]:
        raise ValueError(f"Frozen speech content changed: {record['path']}")
    window = record.get("window")
    if window is None:
        return SpeechItem(record["item_id"], record["speaker_id"], record["split"], path)
    return SpeechItem(record["item_id"], record["speaker_id"], record["split"], path,
                      int(window["start_frame"]), int(window["frames"]))


def frozen_speech(config: BenchmarkConfig) -> list[SpeechItem]:
    return [_load_item(config, row) for row in read_frozen(config)["speech"]]


def frozen_pairs(config: BenchmarkConfig, split: str, styles: tuple[str, ...], count: int) -> list:
    from .sigma_intelligibility import StylePair
    rows = [row for row in read_frozen(config)["pairs"] if row["split"] == split and row["style"] in styles]
    for style in styles:
        if len([r for r in rows if r["style"] == style]) != count:
            raise ValueError(f"Frozen {split}/{style} count differs from configured dyad count.")
    return [StylePair(row["pair_id"], row["style"], _load_item(config, row["target"]),
                      _load_item(config, row["interferer"])) for row in rows]
