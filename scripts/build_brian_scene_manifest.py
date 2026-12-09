"""Frozen speech manifest from Brian's separator scene manifest (ears-scenes-v2).

João (09/12): the benchmark dyads are Brian's batch-1 validation scenes, so the
networks are evaluated on exactly the scenes they were validated on:
p096-p097, p098-p099, p100-p101 (target = speaker_A, the lexically smaller ID, as in
Brian's protocol), regular style.

Audio window (option B): each item keeps Brian's 6 s excerpt (start_frame_48k,
frames_48k at the file's 48 kHz rate); the loader cuts it, resamples it to the
benchmark rate and evaluates from its first sample (audio.segment_duration_s, 4 s),
normalised to audio.source_rms_dbfs. Option A = drop the "window" fields (seeded
offset over the whole file); option C = segment_duration_s 6.0 in the config.

    PYTHONPATH=src python scripts/build_brian_scene_manifest.py \\
        --config configs/jaes_kemar_g20.yaml --scenes <brian>/scenes_v2.json \\
        --scene-ids v2-validation-p096-p097 v2-validation-p098-p099 v2-validation-p100-p101 \\
        --output configs/manifests/jaes_kemar_g20_brian_batch1_speech.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import soundfile as sf

from aar_benchmark.config import load_config
from aar_benchmark.provenance import atomic_text, file_digest, fingerprint


def build(config, scenes: dict, scene_ids: list[str], scenes_sha256: str) -> dict:
    by_id = {scene["id"]: scene for scene in scenes["scenes"]}
    pairs, speech = [], []
    for index, scene_id in enumerate(scene_ids, start=1):
        scene = by_id[scene_id]
        pair_id = f"dyad_{index:02d}"
        row = {"pair_id": pair_id, "style": "regular", "split": "validation", "brian_scene_id": scene_id}
        for role, key in (("target", "source_A"), ("interferer", "source_B")):
            source = scene[key]
            path = config.ears_root / source["relative_path"]
            if file_digest(path) != source["sha256"]:
                raise SystemExit(f"local file differs from Brian's: {source['relative_path']}")
            if sf.info(path).samplerate != scenes["summary"]["source_rate_hz"]:
                raise SystemExit(f"unexpected sample rate: {path}")
            speaker = source["relative_path"].split("/")[0]
            record = {"item_id": f"{pair_id}_regular_{speaker}_{role}", "speaker_id": speaker,
                      "split": "validation", "path": source["relative_path"], "sha256": source["sha256"],
                      "window": {"start_frame": int(source["start_frame_48k"]),
                                 "frames": int(source["frames_48k"]),
                                 "source_rate_hz": int(scenes["summary"]["source_rate_hz"])}}
            row[role] = record
            speech.append(record)
        pairs.append(row)
    speakers = sorted({r[role]["speaker_id"] for r in pairs for role in ("target", "interferer")})
    body = {
        "schema": 1, "seed": config.seed,
        "speakers": {"train": [], "validation": speakers, "test": []},
        "pairs": pairs, "speech": speech,
        "selection": {
            "styles": ["regular"], "pairs_per_style": len(pairs),
            "source": "Brian's ears-scenes-v2 manifest (brian-causal-aar-validation)",
            "source_scenes_sha256": scenes_sha256,
            "scene_ids": scene_ids,
            "window": "option B: Brian's 6 s excerpt, evaluated from its first sample",
        },
        "usage": "Validation dyads only; no listed speaker may enter separator training.",
    }
    body["manifest_sha256"] = fingerprint(body)
    return body


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--scenes", type=Path, required=True)
    parser.add_argument("--scene-ids", nargs="+", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit(f"refusing to overwrite {args.output}")
    raw = args.scenes.read_bytes()
    import hashlib
    body = build(load_config(args.config), json.loads(raw), args.scene_ids, hashlib.sha256(raw).hexdigest())
    atomic_text(args.output, json.dumps(body, indent=2, sort_keys=True))
    print(args.output, body["manifest_sha256"])


if __name__ == "__main__":
    main()
