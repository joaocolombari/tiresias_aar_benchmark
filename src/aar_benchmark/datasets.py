from __future__ import annotations

import hashlib
import random
from collections import defaultdict
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

from .models import BenchmarkConfig, SceneRecord, SpeechItem


SUPPORTED_AUDIO = {".wav", ".flac"}


def discover_ears(root: Path) -> dict[str, list[Path]]:
    grouped: dict[str, list[Path]] = defaultdict(list)
    for path in sorted(p for p in root.rglob("*") if p.suffix.lower() in SUPPORTED_AUDIO):
        relative = path.relative_to(root)
        if len(relative.parts) < 2:
            continue
        grouped[relative.parts[0]].append(path)
    return dict(grouped)


def select_speech(config: BenchmarkConfig) -> list[SpeechItem]:
    grouped = discover_ears(config.ears_root)
    eligible = sorted(
        speaker for speaker, files in grouped.items() if len(files) >= config.segments_per_speaker
    )
    needed = sum(config.speaker_counts.values())
    if len(eligible) < needed:
        raise ValueError(f"EARS has {len(eligible)} eligible speakers; {needed} required")

    rng = random.Random(config.seed)
    rng.shuffle(eligible)
    selected: list[SpeechItem] = []
    cursor = 0
    for split in ("train", "validation", "test"):
        speakers = eligible[cursor : cursor + config.speaker_counts[split]]
        cursor += len(speakers)
        for speaker in speakers:
            files = list(grouped[speaker])
            random.Random(f"{config.seed}:{speaker}").shuffle(files)
            for index, path in enumerate(files[: config.segments_per_speaker], start=1):
                selected.append(
                    SpeechItem(
                        item_id=f"{speaker}_{index:02d}",
                        speaker_id=speaker,
                        split=split,
                        path=path,
                    )
                )
    return selected


def make_scene_plan(config: BenchmarkConfig, speech: list[SpeechItem]) -> list[SceneRecord]:
    scenes: list[SceneRecord] = []
    for split in ("train", "validation", "test"):
        items = [item for item in speech if item.split == split]
        rng = random.Random(f"{config.seed}:scenes:{split}")
        rng.shuffle(items)
        if len({item.speaker_id for item in items}) < 2:
            raise ValueError(f"split {split} needs at least two distinct speakers")
        for index in range(config.scene_counts[split]):
            a = items[(2 * index) % len(items)]
            candidates = [item for item in items if item.speaker_id != a.speaker_id]
            b = candidates[index % len(candidates)]
            angle_a, angle_b = config.spatial.geometries_deg[index % len(config.spatial.geometries_deg)]
            if rng.random() < 0.5:
                a, b = b, a
            scenes.append(
                SceneRecord(
                    scene_id=f"{split}_{index + 1:04d}",
                    split=split,
                    source_a=a,
                    source_b=b,
                    source_a_azimuth_deg=angle_a,
                    source_b_azimuth_deg=angle_b,
                )
            )
    return scenes


def _stable_offset(item_id: str, available: int, required: int, seed: int) -> int:
    if available <= required:
        return 0
    digest = hashlib.sha256(f"{seed}:{item_id}".encode()).digest()
    return int.from_bytes(digest[:8], "little") % (available - required + 1)


def load_speech_segment(item: SpeechItem, config: BenchmarkConfig) -> np.ndarray:
    audio, source_rate = sf.read(item.path, always_2d=True, dtype="float64")
    mono = np.mean(audio, axis=1)
    if source_rate != config.audio.sample_rate_hz:
        divisor = np.gcd(source_rate, config.audio.sample_rate_hz)
        mono = resample_poly(
            mono,
            config.audio.sample_rate_hz // divisor,
            source_rate // divisor,
        )
    required = int(round(config.audio.segment_duration_s * config.audio.sample_rate_hz))
    offset = _stable_offset(item.item_id, len(mono), required, config.seed)
    segment = mono[offset : offset + required]
    if len(segment) < required:
        segment = np.pad(segment, (0, required - len(segment)))
    segment = segment - np.mean(segment)
    rms = float(np.sqrt(np.mean(segment**2)))
    if rms < 1e-8:
        raise ValueError(f"speech item is silent: {item.path}")
    target_rms = 10.0 ** (config.audio.source_rms_dbfs / 20.0)
    return (segment * (target_rms / rms)).astype(np.float64)
