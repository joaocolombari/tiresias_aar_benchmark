"""Real causal separators inside the attention law (Brian's diagnostic-013 networks).

Three steps, all inside one run directory (``<run>/networks``):

1. **export** — each PyTorch checkpoint of the pinned model repository
   (``networks.repository``, a git submodule) is loaded with that repository's own
   model code, wrapped so that its ONNX graph returns the *delivered* (causal,
   delayed by D samples) target stream, and exported to ONNX fp32. The fp32 graph
   is then converted to fp16 (weights and activations) and quantized to int8
   (dynamic, weights only; no calibration data). Size, parameters, FLOP/s and the
   numerical deviation of each precision from PyTorch are recorded.
2. **timing** — real-time factor of every graph on this machine's CPU through
   ONNX Runtime with one thread (whole 4 s utterances).
3. **evaluation** — every graph is run on the benchmark dyads with the head on the
   target. Signal model, identical to the oracle stages except for the estimates::

       y = x + (g_A - 1) s_hat_A + (g_B - 1) s_hat_B,
       s_hat_A = network(x),   s_hat_B = D(x) - s_hat_A   (``interferer_stream: residual``)
                               s_hat_B = 0                 (``interferer_stream: none``)

   with g from the Gaussian law at the analytical sigma and the frozen ceiling G.
   References on the same scene: UNPROC (y = x), ORACLE0 (ideal, tau = 0) and
   ORACLE_D (ideal estimates delayed by the network's delivery delay D). MBSTOI
   uses the clean target on the direct-path clock, as every other stage. HASPI
   (fp32, delta = 0, ``haspi_separations_deg``) reuses the level bundle of the
   HASPI stages (raw and amplified-reference B). The equivalent leakage of each
   estimate is the least-squares coefficient ratio on the delayed source images
   (Brian's ``measure_leakage`` definition), which places the network on the
   symmetric-leakage axis of the oracle figures.
"""
from __future__ import annotations

import json
import logging
import math
import multiprocessing
import os
import platform
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import asdict
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .attention import gaussian_attention_gain
from .datasets import load_speech_segment
from .metrics import load_bisgaard_audiograms, mbstoi_score, si_sdr
from .models import BenchmarkConfig, NetworkCheckpoint
from .oracles import delay_signal
from .provenance import atomic_csv, atomic_text, file_digest, fingerprint, implementation
from .sigma_experiment import analytical_optimal_sigma_deg
from .sigma_intelligibility import StylePair, select_ears_style_pairs
from .spatial import load_hrir, render_binaural, unique_mirrored_sides

LOGGER = logging.getLogger("aar_benchmark.networks")
EPS = 1e-300
OPSET = 17


# ----------------------------------------------------------------- repository
def repository_commit(repository: Path) -> str | None:
    try:
        return subprocess.run(["git", "-C", str(repository), "rev-parse", "HEAD"], check=True,
                              capture_output=True, text=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def verify_checkpoints(config: BenchmarkConfig) -> list[dict[str, Any]]:
    """Checkpoint files exist with the configured SHA-256; the repository is at the pinned commit."""
    settings = config.networks
    commit = repository_commit(settings.repository)
    if settings.expected_commit and commit != settings.expected_commit:
        raise ValueError(f"model repository {settings.repository} is at {commit}, expected "
                         f"{settings.expected_commit}; run scripts/setup.sh")
    rows = []
    for checkpoint in settings.checkpoints:
        if not checkpoint.path.is_file():
            raise FileNotFoundError(f"network checkpoint not found: {checkpoint.path} (run scripts/setup.sh)")
        digest = file_digest(checkpoint.path)
        if digest != checkpoint.sha256:
            raise ValueError(f"{checkpoint.name}: checkpoint SHA-256 {digest} differs from the configuration")
        rows.append({"name": checkpoint.name, "sha256": digest, "commit": commit})
    return rows


def _model_code(repository: Path) -> Any:
    if str(repository) not in sys.path:
        sys.path.insert(0, str(repository))
    from aar_pilot import tasnet  # the model definition of the pinned repository
    return tasnet


def load_network(checkpoint: NetworkCheckpoint, repository: Path) -> tuple[Any, dict[str, Any]]:
    """PyTorch model (eval, CPU) and its training configuration."""
    import torch

    tasnet = _model_code(repository)
    package = torch.load(checkpoint.path, map_location="cpu", weights_only=False)
    trained = package["config"]
    win, stride = int(trained.get("win", tasnet.WIN)), int(trained.get("stride", tasnet.STRIDE))
    if int(trained["delivery_samples"]) != tasnet.delivery_samples(win, stride):
        raise ValueError(f"{checkpoint.name}: delivery delay differs from its encoder window/hop")
    variant = trained["variant"]
    reference = None
    if tasnet.VARIANTS[variant]["reference"]:  # shape placeholder; the HRIRs are in the state dict
        directions = trained.get("reference_directions_deg") or [0.0]
        shape = (2,) if variant != "small-refmulti" else (len(directions), 2)
        reference = torch.zeros(*shape, int(trained["reference_taps"]))
    model = tasnet.build_model(variant, trained.get("size") or tasnet.VARIANTS[variant]["size"], reference,
                               win=win, stride=stride)
    model.load_state_dict(package["model"])
    model.eval()
    info = {"variant": variant, "win": win, "stride": stride, "delivery_samples": int(model.delivery),
            "epoch": package.get("epoch"), "target_jitter_deg": float(trained.get("target_jitter_deg", 0.0)),
            "parameters": int(tasnet.count_parameters(model)),
            "receptive_field_s": float(tasnet.receptive_seconds(model)),
            "sample_rate_hz": int(tasnet.FS)}
    return model, info


# --------------------------------------------------------------------- export
def _deliver_module(model: Any) -> Any:
    import torch

    class Deliver(torch.nn.Module):
        def __init__(self, inner: Any) -> None:
            super().__init__()
            self.inner = inner

        def forward(self, mixture: torch.Tensor) -> torch.Tensor:
            return self.inner.deliver(mixture)

    return Deliver(model).eval()


def _probe_signal(stride: int, rate: int, seconds: float = 2.0) -> np.ndarray:
    rng = np.random.default_rng(20261210)
    n = int(seconds * rate) // stride * stride
    return (0.05 * rng.standard_normal((1, 2, n))).astype(np.float32)


def _session(path: Path) -> Any:
    import onnxruntime as ort

    options = ort.SessionOptions()
    options.intra_op_num_threads = 1
    options.inter_op_num_threads = 1
    options.log_severity_level = 3
    return ort.InferenceSession(str(path), options, providers=["CPUExecutionProvider"])


def _flops_per_second(model: Any, rate: int) -> float:
    import torch
    from torch.utils.flop_counter import FlopCounterMode

    n = rate // model.stride * model.stride
    with torch.no_grad(), FlopCounterMode(display=False) as counter:
        model.deliver(torch.zeros(1, 2, n))
    return float(counter.get_total_flops()) * rate / n


def export_networks(config: BenchmarkConfig, run_dir: Path) -> pd.DataFrame:
    """ONNX graphs of every network and precision, with size and fidelity metadata."""
    import onnx
    import torch
    from onnxruntime.quantization import QuantType, quantize_dynamic
    from onnxruntime.transformers.float16 import convert_float_to_float16

    settings = config.networks
    verify_checkpoints(config)
    root = run_dir / "networks" / "onnx"
    rows = []
    for checkpoint in settings.checkpoints:
        folder = root / checkpoint.name
        meta_path = folder / "export.json"
        if meta_path.is_file():
            meta = json.loads(meta_path.read_text())
            paths_ok = all((folder / f"{p}.onnx").is_file() and file_digest(folder / f"{p}.onnx")
                           == meta["graphs"][p]["sha256"] for p in settings.precisions if p in meta["graphs"])
            if (meta.get("checkpoint_sha256") == checkpoint.sha256 and set(settings.precisions) <= set(meta["graphs"])
                    and meta.get("opset") == OPSET and paths_ok):
                rows += [meta["common"] | meta["graphs"][p] | {"precision": p} for p in settings.precisions]
                continue
        folder.mkdir(parents=True, exist_ok=True)
        model, info = load_network(checkpoint, settings.repository)
        wrapper = _deliver_module(model)
        probe = _probe_signal(info["stride"], info["sample_rate_hz"])
        with torch.no_grad():
            expected = wrapper(torch.from_numpy(probe)).numpy()
        fp32 = folder / "fp32.onnx"
        torch.onnx.export(wrapper, (torch.from_numpy(probe),), str(fp32), input_names=["mixture"],
                          output_names=["target"], dynamic_axes={"mixture": {2: "samples"},
                                                                 "target": {2: "samples"}},
                          opset_version=OPSET, dynamo=False)
        graphs = {"fp32": fp32}
        if "fp16" in settings.precisions:
            graphs["fp16"] = folder / "fp16.onnx"
            onnx.save(convert_float_to_float16(onnx.load(str(fp32)), keep_io_types=True), str(graphs["fp16"]))
        if "int8" in settings.precisions:
            graphs["int8"] = folder / "int8.onnx"
            root_logger = logging.getLogger()
            level = root_logger.level
            root_logger.setLevel(logging.ERROR)  # the quantizer logs every unquantized tensor
            try:
                quantize_dynamic(str(fp32), str(graphs["int8"]), weight_type=QuantType.QInt8)
            finally:
                root_logger.setLevel(level)
        common = {"network": checkpoint.name, "checkpoint_sha256": checkpoint.sha256, **info,
                  "gflop_per_s": _flops_per_second(model, info["sample_rate_hz"]) / 1e9}
        meta = {"checkpoint_sha256": checkpoint.sha256, "opset": OPSET, "common": common, "graphs": {}}
        energy = float(np.sum(expected.astype(np.float64) ** 2))
        for precision, path in graphs.items():
            output = _session(path).run(None, {"mixture": probe})[0]
            error = float(np.sum((output.astype(np.float64) - expected) ** 2))
            meta["graphs"][precision] = {
                "onnx_path": str(path.relative_to(run_dir)), "sha256": file_digest(path),
                "size_bytes": path.stat().st_size,
                "max_abs_error_vs_torch": float(np.max(np.abs(output - expected))),
                "snr_vs_torch_db": float(10 * np.log10((energy + EPS) / (error + EPS))),
            }
        atomic_text(meta_path, json.dumps(meta, indent=2))
        rows += [common | meta["graphs"][p] | {"precision": p} for p in settings.precisions]
        LOGGER.info("exported %s (%s)", checkpoint.name, ", ".join(graphs))
    frame = pd.DataFrame(rows)
    atomic_csv(frame, run_dir / "networks" / "network_models.csv")
    return frame


def time_networks(config: BenchmarkConfig, run_dir: Path, models: pd.DataFrame) -> pd.DataFrame:
    """Single-thread ONNX Runtime real-time factor on 4 s utterances (median of repeats)."""
    rows = []
    for row in models.itertuples():
        session = _session(run_dir / row.onnx_path)
        probe = _probe_signal(int(row.stride), int(row.sample_rate_hz), seconds=4.0)
        session.run(None, {"mixture": probe})  # warm-up
        times = []
        for _ in range(max(1, config.networks.timing_repeats)):
            started = time.perf_counter()
            session.run(None, {"mixture": probe})
            times.append(time.perf_counter() - started)
        seconds = probe.shape[-1] / row.sample_rate_hz
        rows.append({"network": row.network, "precision": row.precision,
                     "median_seconds_per_4s": float(np.median(times)),
                     "rtf_cpu_1thread": float(np.median(times) / seconds),
                     "hop_ms": 1000.0 * row.stride / row.sample_rate_hz,
                     "compute_per_hop_ms": 1000.0 * float(np.median(times)) * row.stride / probe.shape[-1],
                     "algorithmic_latency_ms": 1000.0 * row.delivery_samples / row.sample_rate_hz})
    frame = pd.DataFrame(rows)
    frame["machine"] = f"{platform.machine()} {platform.system()} {platform.processor()}".strip()
    atomic_csv(frame, run_dir / "networks" / "network_timing.csv")
    return frame


# ----------------------------------------------------------------- evaluation
_SESSIONS: dict[str, Any] = {}


def _run_graph(path: Path, mixture: np.ndarray, stride: int) -> np.ndarray:
    key = str(path)
    if key not in _SESSIONS:
        _SESSIONS[key] = _session(path)
    n = len(mixture)
    padded = np.pad(mixture, ((0, (-n) % stride), (0, 0)))
    output = _SESSIONS[key].run(None, {"mixture": padded.T[None].astype(np.float32)})[0]
    return output[0].T[:n].astype(np.float64)


def equivalent_leakage(estimate: np.ndarray, target: np.ndarray, interferer: np.ndarray,
                       delay: int) -> dict[str, float]:
    """Least-squares fit s_hat = a x_T(n - D) + b x_I(n - D) + r per ear on [D, N), ears averaged."""
    n = len(estimate)
    window, aligned = slice(delay, n), slice(0, n - delay)
    ears = []
    for ear in range(2):
        basis = np.stack((target[aligned, ear], interferer[aligned, ear]), axis=1)
        (a, b), *_ = np.linalg.lstsq(basis, estimate[window, ear], rcond=None)
        fitted = basis @ np.array([a, b])
        residual = estimate[window, ear] - fitted
        ears.append({"leak_eq_db": 20 * math.log10((abs(a) + EPS) / (abs(b) + EPS)),
                     "retention_db": 20 * math.log10(abs(a) + EPS),
                     "sar_db": 10 * math.log10((np.sum(fitted ** 2) + EPS) / (np.sum(residual ** 2) + EPS))})
    return {key: float(np.mean([ear[key] for ear in ears])) for key in ears[0]}


def network_pairs(config: BenchmarkConfig) -> list[StylePair]:
    settings = config.networks
    return select_ears_style_pairs(config, settings.speech_styles, settings.pairs_per_style)


def _graphs(models: pd.DataFrame, run_dir: Path) -> list[dict[str, Any]]:
    return [{"network": r.network, "precision": r.precision, "path": str(run_dir / r.onnx_path),
             "sha256": r.sha256, "stride": int(r.stride), "delivery": int(r.delivery_samples)}
            for r in models.itertuples()]


def _pair_token(config: BenchmarkConfig, pair: StylePair, graphs: list[dict[str, Any]]) -> str:
    settings = asdict(config.networks)
    for key in ("workers", "timing_repeats", "enabled"):
        settings.pop(key)
    return fingerprint({
        "pair": pair, "networks": settings, "graphs": [(g["network"], g["precision"], g["sha256"]) for g in graphs],
        "audio": config.audio, "spatial": config.spatial, "gain": config.attention.maximum_gain_db,
        "hrir": config.spatial_envelope.hrir_configurations[0], "seed": config.seed,
        "coarseness": config.sigma_intelligibility.mbstoi_grid_coarseness,
        "haspi": {k: v for k, v in asdict(config.haspi_requirements).items()
                  if k in ("audiogram_csv", "profiles", "presentation_level_db_spl", "level_variants")},
        "implementation": implementation("networks", "metrics", "spatial", "datasets", "attention",
                                         "haspi_requirements"),
    })


def evaluate_network_pair(config: BenchmarkConfig, pair: StylePair, graphs: list[dict[str, Any]]
                          ) -> tuple[pd.DataFrame, pd.DataFrame]:
    """MBSTOI/SI-SDR/leakage rows and HASPI rows of every graph on one dyad."""
    from .haspi_requirements import _profile_metrics, haspi_level_bundle
    from .metrics import haspi_score

    settings = config.networks
    rate = config.audio.sample_rate_hz
    gain_db = float(config.attention.maximum_gain_db)
    coarseness = config.sigma_intelligibility.mbstoi_grid_coarseness
    hrir_configuration = config.spatial_envelope.hrir_configurations[0]
    hrir = load_hrir(hrir_configuration.sofa_path, hrir_configuration.receiver_indices, rate)
    count = int(round(settings.evaluation_duration_s * rate))
    target_mono = load_speech_segment(pair.target, config)[:count]
    interferer_mono = load_speech_segment(pair.interferer, config)[:count]
    count = min(len(target_mono), len(interferer_mono))
    target_mono, interferer_mono = target_mono[:count], interferer_mono[:count]
    audiograms = (load_bisgaard_audiograms(config.haspi_requirements.audiogram_csv,
                                           config.haspi_requirements.profiles)
                  if settings.haspi_separations_deg else {})
    use_b = settings.interferer_stream == "residual"

    def rendered(mono: np.ndarray, azimuth: float) -> np.ndarray:
        requested = -azimuth if config.spatial.positive_azimuth_direction == "right" else azimuth
        return render_binaural(mono, hrir.select(requested, config.spatial.elevation_deg).impulse_responses)[:count]

    def mbstoi(reference: np.ndarray, output: np.ndarray) -> float:
        return float(mbstoi_score(reference[:, 0], reference[:, 1], output[:, 0], output[:, 1], rate, coarseness))

    rows, haspi_rows = [], []
    for separation in settings.source_separations_deg:
        sigma = analytical_optimal_sigma_deg(separation)
        for side in unique_mirrored_sides(separation, settings.interferer_sides):
            interferer_azimuth = float(side * separation)
            interferer = rendered(interferer_mono, interferer_azimuth)
            g_i = gaussian_attention_gain(interferer_azimuth, 0.0, sigma, gain_db)[2]
            for offset in settings.target_offsets_deg:
                target_azimuth = float(side * offset)
                target = rendered(target_mono, target_azimuth)
                mixture = target + interferer
                g_t = gaussian_attention_gain(target_azimuth, 0.0, sigma, gain_db)[2]

                def compose(est_t: np.ndarray, est_i: np.ndarray, with_b: bool = use_b) -> np.ndarray:
                    return mixture + (g_t - 1.0) * est_t + ((g_i - 1.0) * est_i if with_b else 0.0)

                unprocessed = mbstoi(target, mixture)
                oracle0 = compose(target, interferer)
                q_oracle0 = mbstoi(target, oracle0)
                q_oracle_d: dict[int, float] = {}
                haspi_here = bool(audiograms) and offset == 0.0 and separation in settings.haspi_separations_deg
                if haspi_here:
                    unproc_bundle = haspi_level_bundle(target, mixture, mixture, config, audiograms, haspi_score)
                    ideal_bundle = haspi_level_bundle(target, mixture, oracle0, config, audiograms, haspi_score)
                for graph in graphs:
                    if offset != 0.0 and graph["precision"] != "fp32":
                        continue
                    delay = graph["delivery"]
                    if delay not in q_oracle_d:
                        q_oracle_d[delay] = mbstoi(target, compose(delay_signal(target, delay),
                                                                   delay_signal(interferer, delay)))
                    estimate = _run_graph(Path(graph["path"]), mixture, graph["stride"])
                    residual = delay_signal(mixture, delay) - estimate
                    output = compose(estimate, residual)
                    delayed_target = delay_signal(target, delay)
                    row = {
                        "pair_id": pair.pair_id, "speech_style": pair.style,
                        "network": graph["network"], "precision": graph["precision"],
                        "delivery_samples": delay, "source_separation_deg": float(separation),
                        "interferer_side": side, "target_offset_deg": float(offset),
                        "sigma_deg": sigma, "maximum_gain_db": gain_db,
                        "target_gain_db": 20 * math.log10(g_t), "interferer_gain_db": 20 * math.log10(g_i),
                        "interferer_stream": settings.interferer_stream,
                        "mbstoi_unprocessed": unprocessed, "mbstoi_oracle0": q_oracle0,
                        "mbstoi_oracle_d": q_oracle_d[delay], "mbstoi_network": mbstoi(target, output),
                        "mbstoi_network_target_only": (mbstoi(target, compose(estimate, residual, False))
                                                       if use_b else math.nan),
                        "si_sdr_db": float(np.mean([si_sdr(delayed_target[delay:, e], estimate[delay:, e])
                                                    for e in range(2)])),
                        **equivalent_leakage(estimate, target, interferer, delay),
                    }
                    rows.append(row)
                    if haspi_here and graph["precision"] == "fp32":
                        bundle = haspi_level_bundle(target, mixture, output, config, audiograms, haspi_score)
                        for profile_row in _profile_metrics(unproc_bundle, ideal_bundle, bundle, config, audiograms):
                            haspi_rows.append({key: row[key] for key in (
                                "pair_id", "speech_style", "network", "precision", "delivery_samples",
                                "source_separation_deg", "interferer_side", "target_offset_deg", "sigma_deg",
                                "maximum_gain_db")} | profile_row)
    return pd.DataFrame(rows), pd.DataFrame(haspi_rows)


def _evaluate_task(config: BenchmarkConfig, pair: StylePair, graphs: list[dict[str, Any]],
                   destination: str) -> str:
    for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMBA_NUM_THREADS"):
        os.environ.setdefault(name, "1")
    scores, haspi = evaluate_network_pair(config, pair, graphs)
    base = Path(destination)
    atomic_csv(haspi, base.with_name(base.name + "_haspi.csv"))
    atomic_csv(scores, base.with_name(base.name + "_scores.csv"))  # written last: marks completion
    return pair.pair_id


def evaluate_networks(config: BenchmarkConfig, run_dir: Path, models: pd.DataFrame,
                      workers: int = 0) -> tuple[pd.DataFrame, pd.DataFrame]:
    settings = config.networks
    rates = set(models["sample_rate_hz"].astype(int))
    if rates != {int(config.audio.sample_rate_hz)}:
        raise ValueError(f"networks run at {sorted(rates)} Hz; audio.sample_rate_hz is "
                         f"{config.audio.sample_rate_hz}")
    graphs = _graphs(models, run_dir)
    pairs = network_pairs(config)
    checkpoints = run_dir / "networks" / "checkpoints"
    checkpoints.mkdir(parents=True, exist_ok=True)
    pending = []
    for pair in pairs:
        stem = checkpoints / f"{pair.pair_id}_{pair.style}_{_pair_token(config, pair, graphs)[:16]}"
        if not stem.with_name(stem.name + "_scores.csv").is_file():
            pending.append((pair, stem))
    LOGGER.info("network evaluation: %d of %d dyads pending", len(pending), len(pairs))
    count = workers or settings.workers or min(8, os.cpu_count() or 1)
    if pending:
        context = multiprocessing.get_context("spawn")
        with ProcessPoolExecutor(max_workers=min(count, len(pending)), mp_context=context) as pool:
            futures = [pool.submit(_evaluate_task, config, pair, graphs, str(stem)) for pair, stem in pending]
            for future in as_completed(futures):
                LOGGER.info("network evaluation: %s done", future.result())
    scores, haspi = [], []
    for pair in pairs:
        stem = checkpoints / f"{pair.pair_id}_{pair.style}_{_pair_token(config, pair, graphs)[:16]}"
        scores.append(pd.read_csv(stem.with_name(stem.name + "_scores.csv")))
        path = stem.with_name(stem.name + "_haspi.csv")
        if path.stat().st_size > 1:
            haspi.append(pd.read_csv(path))
    score_frame = pd.concat(scores, ignore_index=True)
    haspi_frame = pd.concat(haspi, ignore_index=True) if haspi else pd.DataFrame()
    atomic_csv(score_frame, run_dir / "networks" / "network_scores.csv")
    atomic_csv(haspi_frame, run_dir / "networks" / "network_haspi.csv")
    return score_frame, haspi_frame


def run_networks(config: BenchmarkConfig, run_dir: Path, workers: int = 0) -> list[Path]:
    if not config.networks.enabled:
        return []
    models = export_networks(config, run_dir)
    time_networks(config, run_dir, models)
    evaluate_networks(config, run_dir, models, workers)
    from .network_tables import write_network_tables
    return write_network_tables(run_dir)


def call_count(config: BenchmarkConfig) -> dict[str, int]:
    """Network forward passes, MBSTOI and HASPI-bundle calls of the evaluation."""
    s = config.networks
    nets, precisions = len(s.checkpoints), len(s.precisions)
    scenes = sum(len(unique_mirrored_sides(sep, s.interferer_sides)) for sep in s.source_separations_deg)
    pairs = len(network_pairs(config))
    forwards = scenes * nets * (precisions + len(s.target_offsets_deg) - 1)
    delays = 2
    mbstoi = pairs * (scenes * len(s.target_offsets_deg) * (2 + delays) + forwards * (2 if s.interferer_stream
                                                                                         == "residual" else 1))
    haspi_scenes = sum(len(unique_mirrored_sides(sep, s.interferer_sides)) for sep in s.haspi_separations_deg)
    haspi = pairs * haspi_scenes * (2 + nets)
    return {"pairs": pairs, "forward_passes": pairs * forwards, "mbstoi_calls": mbstoi, "haspi_bundles": haspi}
