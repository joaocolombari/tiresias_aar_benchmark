"""Target-centred factorial interchange; bounded scene materialization and adapters."""
from __future__ import annotations

import json
import subprocess
import time
from dataclasses import replace
from pathlib import Path

import pandas as pd

from .haspi_requirements import _system_pairs
from .models import BenchmarkConfig, SceneRecord
from .pipeline import _prepare_scene
from .provenance import (atomic_csv, atomic_text, file_digest, fingerprint, implementation,
                         preparation_payload, require_compatible_run)
from .spatial import load_hrir, unique_mirrored_sides


def factorial_manifest(config: BenchmarkConfig, run_dir: Path) -> Path:
    require_compatible_run(config, run_dir)
    pairs = _system_pairs(config)
    rows = []
    for hrir in config.spatial_envelope.hrir_configurations:
        for pair in pairs:
            for separation in config.system_requirements.source_separations_deg:
                for side in unique_mirrored_sides(separation, config.system_requirements.interferer_sides):
                    row = {"pair_id": pair.pair_id, "speech_style": pair.style,
                           "split": pair.target.split, "hrir_configuration": hrir.label,
                           "source_separation_deg": separation, "interferer_side": side,
                           "target": pair.target.item_id, "interferer": pair.interferer.item_id}
                    row["scene_id"] = "factorial_" + fingerprint(row)[:20]
                    rows.append(row)
    path = run_dir / "factorial_scene_manifest.csv"
    frame = pd.DataFrame(rows).sort_values("scene_id")
    serialized = frame.to_csv(index=False)
    if path.exists() and path.read_text() != serialized:
        raise ValueError("Frozen factorial manifest changed; use a new run-id.")
    atomic_text(path, serialized)
    return path


def materialize_batch(config: BenchmarkConfig, run_dir: Path, offset: int, size: int) -> Path:
    if offset < 0 or size < 1:
        raise ValueError("Batch offset must be non-negative and size positive.")
    manifest = factorial_manifest(config, run_dir)
    selected = pd.read_csv(manifest).iloc[offset:offset + size]
    if selected.empty:
        raise ValueError("Batch offset is outside the factorial manifest.")
    batch = run_dir / "batches" / f"batch_{offset:06d}_{size:04d}"
    pairs = {(p.pair_id, p.style): p for p in _system_pairs(config)}
    hrirs = {h.label: h for h in config.spatial_envelope.hrir_configurations}
    contract = {"manifest_sha256": file_digest(manifest), "offset": offset, "size": size,
                "preparation": fingerprint(preparation_payload(config)),
                "speech_and_hrirs": fingerprint({"pairs": list(pairs.values()), "hrirs": list(hrirs.values())}),
                "implementation": implementation("batches")}
    batch_manifest = batch / "batch_manifest.json"
    if batch_manifest.exists() and json.loads(batch_manifest.read_text()) != contract:
        raise ValueError("Batch provenance changed; do not overwrite an existing batch.")
    atomic_text(batch_manifest, json.dumps(contract, indent=2))
    metadata_rows = []
    for row in selected.to_dict("records"):
        pair = pairs[(row["pair_id"], row["speech_style"])]
        hrir = hrirs[row["hrir_configuration"]]
        local = replace(config, mmhr_sofa=hrir.sofa_path,
                        spatial=replace(config.spatial, receiver_indices=hrir.receiver_indices),
                        attention=replace(config.attention, head_yaw_mode="source_a"))
        scene = SceneRecord(row["scene_id"], row["split"], pair.target, pair.interferer,
                            0.0, row["interferer_side"] * row["source_separation_deg"])
        directory = batch / "scenes" / scene.scene_id
        marker = directory / "scene.json"
        if marker.is_file():
            metadata = json.loads(marker.read_text())
            expected = metadata.get("audio_sha256", {})
            if not expected or any(file_digest(directory / name) != digest for name, digest in expected.items()):
                raise ValueError(f"Batch audio changed: {scene.scene_id}")
        else:
            database = load_hrir(hrir.sofa_path, hrir.receiver_indices, config.audio.sample_rate_hz)
            metadata = _prepare_scene(local, database, scene, directory)
            metadata.update({k: row[k] for k in ("pair_id", "speech_style", "hrir_configuration",
                                                 "source_separation_deg", "interferer_side")})
            metadata["hats"], metadata["microphone"] = hrir.hats, hrir.microphone
            metadata["audio_sha256"] = {name: file_digest(directory / name)
                for name in ("source_A.wav", "source_B.wav", "mixture.wav")}
            atomic_text(marker, json.dumps(metadata, indent=2))
        metadata_rows.append(metadata)
    # Batch evaluation uses the same run compatibility contract, not a competing
    # signal model. Existing run-separator accepts this batch as --run-dir.
    atomic_text(batch / "preparation_fingerprint.json", (run_dir / "preparation_fingerprint.json").read_text())
    atomic_csv(selected, batch / "scene_manifest.csv")
    atomic_text(batch / "run_manifest.json", json.dumps({"kind": "factorial_batch", **contract}))
    return batch


def run_adapter(batch: Path, spec_path: Path, estimates: Path) -> Path:
    """Run Brian's entry point without a shell. No model implementation is guessed."""
    spec = json.loads(spec_path.read_text())
    command = spec.get("command")
    if not isinstance(command, list) or not command or not all(isinstance(s, str) for s in command):
        raise ValueError("Adapter spec requires a non-empty command array.")
    records = []
    for scene in sorted((batch / "scenes").iterdir()):
        metadata = json.loads((scene / "scene.json").read_text())
        output = estimates / scene.name
        output.mkdir(parents=True, exist_ok=True)
        variables = {"scene_dir": str(scene.resolve()), "output_dir": str(output.resolve()),
                     "sample_rate": str(metadata["sample_rate_hz"])}
        started = time.perf_counter()
        subprocess.run([part.format(**variables) for part in command], check=True,
                       timeout=float(spec.get("scene_timeout_s", 600)))
        elapsed = time.perf_counter() - started
        result = json.loads((output / "result.json").read_text())
        if not result.get("model_revision") or result.get("output_kind") != "independent_binaural_source_estimates":
            raise ValueError(f"Adapter failed interchange contract: {scene.name}")
        for source in ("A", "B"):
            if not (output / f"estimate_{source}.wav").is_file():
                raise FileNotFoundError(f"Adapter did not produce estimate_{source}.wav")
        result["mixture_sha256"] = file_digest(scene / "mixture.wav")
        atomic_text(output / "result.json", json.dumps(result, indent=2))
        records.append({"scene_id": scene.name, "process_wall_time_s": elapsed,
                        "measurement_scope": "offline process including startup; not hop RTF or algorithmic delay"})
    path = estimates / "adapter_execution.csv"
    atomic_csv(pd.DataFrame(records), path)
    return path


def collect_batches(run_dir: Path, separator: str) -> Path:
    manifest = pd.read_csv(run_dir / "factorial_scene_manifest.csv")
    parts = [pd.read_csv(p) for p in sorted((run_dir / "batches").glob(
        f"*/metrics/separator_{separator}.csv"))]
    if not parts:
        raise FileNotFoundError("No evaluated batches found.")
    combined = pd.concat(parts, ignore_index=True)
    if combined["scene_id"].duplicated().any():
        raise ValueError("Overlapping batches; each factorial scene must be evaluated exactly once.")
    expected, observed = set(manifest.scene_id), set(combined.scene_id)
    if expected != observed:
        raise ValueError(f"Incomplete factorial evaluation: missing={len(expected-observed)}, unexpected={len(observed-expected)}.")
    path = run_dir / "metrics" / f"separator_{separator}.csv"
    atomic_csv(combined.sort_values("scene_id"), path)
    return path
