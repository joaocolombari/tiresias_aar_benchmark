"""Replace one dyad of a frozen speech manifest with two other EARS speakers.

DECISOES_2026-12-09 sec. 7: p102-p107 are reserved for the final test of the
separator networks, so dyad_01 of configs/manifests/jaes_kemar_local001_speech.json
(p103 target, p102 interferer) is replaced by validation speakers (p090-p101).
Everything else (dyad_02, dyad_03, styles, seed) is copied unchanged.

Selection follows select_ears_style_pairs for the replaced pair index:
* speakers: the first two candidates in the stable order of
  "sigma-validation:dyad-speakers" (first = target, second = interferer);
* sentences per style: the stable order of "sigma-validation:{style}:{index}:target"
  / ":interferer" (interferer sentence differs from the target sentence), with the
  complete-cycles duration filter for the styles listed in the manifest's
  selection.complete_cycles_styles (regular), as the original freeze.

    PYTHONPATH=src python scripts/replace_manifest_dyad.py --config configs/jaes_kemar_g20.yaml \\
        --input configs/manifests/jaes_kemar_local001_speech.json --pair dyad_01 \\
        --candidates p090 p091 p092 p093 p094 p095 p096 p097 p098 p099 \\
        --output configs/manifests/jaes_kemar_g20_speech.json
"""
from __future__ import annotations

import argparse
import json
from dataclasses import replace
from pathlib import Path

import soundfile as sf

from aar_benchmark.config import load_config
from aar_benchmark.provenance import atomic_text, file_digest, fingerprint
from aar_benchmark.sigma_intelligibility import _sentence_identity, _stable_order
from aar_benchmark.system_requirements import control_duration_s


def build(config, body: dict, pair_id: str, candidates: list[str]) -> dict:
    root = config.ears_root
    index = int(pair_id.split("_")[-1]) - 1
    styles = body["selection"]["styles"]
    complete = set(body["selection"]["complete_cycles_styles"])
    used = {s for row in body["pairs"] if row["pair_id"] != pair_id
            for s in (row["target"]["speaker_id"], row["interferer"]["speaker_id"])}
    pool = [Path(s) for s in candidates if s not in used]
    order = [p.name for p in _stable_order(pool, config.seed, "sigma-validation:dyad-speakers")]
    target_speaker, interferer_speaker = order[:2]
    cycles = replace(config, system_requirements=replace(config.system_requirements, complete_cycles=True))
    required = max(control_duration_s(cycles, d, v)
                   for d in cycles.system_requirements.source_separations_deg
                   for v in cycles.system_requirements.angular_velocities_deg_s)

    def files(speaker: str, style: str) -> list[Path]:
        paths = sorted((root / speaker).glob(f"sentences_*_{style}.wav"))
        if style in complete:
            paths = [p for p in paths if sf.info(p).frames / sf.info(p).samplerate >= required]
        if not paths:
            raise SystemExit(f"{speaker} has no usable {style} sentence")
        return paths

    def record(path: Path, speaker: str, role: str, style: str) -> dict:
        return {"item_id": f"{pair_id}_{style}_{speaker}_{role}", "speaker_id": speaker,
                "split": "validation", "path": path.relative_to(root).as_posix(),
                "sha256": file_digest(path)}

    new_rows = {}
    for style in styles:
        target = _stable_order(files(target_speaker, style), config.seed,
                               f"sigma-validation:{style}:{index}:target", root)[0]
        candidates_i = _stable_order(files(interferer_speaker, style), config.seed,
                                     f"sigma-validation:{style}:{index}:interferer", root)
        interferer = next((p for p in candidates_i
                           if _sentence_identity(p, style) != _sentence_identity(target, style)),
                          candidates_i[0])
        new_rows[style] = {"pair_id": pair_id, "style": style, "split": "validation",
                           "target": record(target, target_speaker, "target", style),
                           "interferer": record(interferer, interferer_speaker, "interferer", style)}

    out = {k: v for k, v in body.items() if k != "manifest_sha256"}
    out["pairs"] = [new_rows[row["style"]] if row["pair_id"] == pair_id else row for row in body["pairs"]]
    speech = {}
    for row in out["pairs"]:
        for role in ("target", "interferer"):
            speech.setdefault(row[role]["item_id"], row[role])
    out["speech"] = list(speech.values())
    out["speakers"] = {"train": [], "test": [],
                       "validation": sorted({r["speaker_id"] for r in out["speech"]})}
    out["selection"] = {**body["selection"], "replaced": {
        "pair_id": pair_id, "target": target_speaker, "interferer": interferer_speaker,
        "candidates": candidates, "source_manifest_sha256": body["manifest_sha256"],
        "reason": "DECISOES_2026-12-09 sec. 7: p102-p107 reserved for the networks' final test; "
                  "replacement drawn from validation speakers p090-p101."}}
    out["manifest_sha256"] = fingerprint(out)
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--pair", default="dyad_01")
    parser.add_argument("--candidates", nargs="+", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit(f"refusing to overwrite {args.output}")
    config = replace(load_config(args.config), frozen_manifest=None)
    body = json.loads(args.input.read_text())
    atomic_text(args.output, json.dumps(build(config, body, args.pair, args.candidates), indent=2, sort_keys=True))
    print(args.output)


if __name__ == "__main__":
    main()
