from __future__ import annotations

import hashlib
import random
from functools import lru_cache
from collections import defaultdict
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

from .models import BenchmarkConfig, SceneRecord, SpeechItem
from .provenance import file_digest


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
    if config.frozen_manifest is not None:
        from .manifests import frozen_speech
        return frozen_speech(config)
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


def load_speech_segment(
    item: SpeechItem, config: BenchmarkConfig, duration_s: float | None = None,
) -> np.ndarray:
    return _speech_segment(
        str(item.path.resolve()), file_digest(item.path), item.item_id, config.seed,
        config.audio.sample_rate_hz, duration_s or config.audio.segment_duration_s,
        config.audio.source_rms_dbfs, duration_s is not None,
        item.window_start_frame, item.window_frames).copy()


@lru_cache(maxsize=16)
def _speech_segment(path: str, digest: str, item_id: str, seed: int, sample_rate: int,
                    duration: float, rms_dbfs: float, strict: bool,
                    window_start: int | None = None, window_frames: int | None = None) -> np.ndarray:
    audio, source_rate = sf.read(path, always_2d=True, dtype="float64")
    mono = np.mean(audio, axis=1)
    if window_start is not None:
        # Fixed excerpt (option B, 09/12): same samples as the separator scenes.
        if window_frames is None or window_start < 0 or window_start + window_frames > len(mono):
            raise ValueError(f"speech window outside the file: {Path(path).name}")
        mono = mono[window_start : window_start + window_frames]
    if source_rate != sample_rate:
        divisor = np.gcd(source_rate, sample_rate)
        mono = resample_poly(
            mono,
            sample_rate // divisor,
            source_rate // divisor,
        )
    required = int(round(duration * sample_rate))
    if strict and len(mono) < required:
        raise ValueError(
            f"Natural speech too short for complete trajectory: {Path(path).name}; "
            f"need {required / sample_rate:g}s, have {len(mono) / sample_rate:g}s. "
            "Select longer recordings; speech is never looped or padded for this experiment."
        )
    if window_start is not None:
        if len(mono) < required:
            raise ValueError(f"speech window shorter than the segment: {Path(path).name} "
                             f"({len(mono) / sample_rate:g} s < {required / sample_rate:g} s)")
        offset = 0
    else:
        offset = _stable_offset(item_id, len(mono), required, seed)
    segment = mono[offset : offset + required]
    if len(segment) < required:
        segment = np.pad(segment, (0, required - len(segment)))
    segment = segment - np.mean(segment)
    rms = float(np.sqrt(np.mean(segment**2)))
    if rms < 1e-8:
        raise ValueError(f"speech item is silent: {Path(path).name}")
    target_rms = 10.0 ** (rms_dbfs / 20.0)
    return (segment * (target_rms / rms)).astype(np.float64)
