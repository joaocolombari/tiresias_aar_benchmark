from __future__ import annotations

import contextlib
import csv
import importlib
import math
import logging
from pathlib import Path
from typing import Callable

import numpy as np
from .provenance import cached_metric


EPS = 1e-12
MbstoiFunction = Callable[[np.ndarray, np.ndarray, np.ndarray, np.ndarray, int, int], float]
HaspiFunction = Callable[
    [np.ndarray, np.ndarray, int, np.ndarray, np.ndarray, float, int], float
]


def load_bisgaard_audiograms(
    path: Path,
    profiles: tuple[str, ...],
) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """Load selected symmetric Bisgaard audiograms without fitting or gain."""
    if not path.is_file():
        raise FileNotFoundError(f"Bisgaard audiogram table not found: {path}")
    available: dict[str, tuple[np.ndarray, np.ndarray]] = {
        "NH": (
            np.array([250, 500, 1000, 2000, 4000, 6000], dtype=float),
            np.zeros(6, dtype=float),
        )
    }
    with path.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            frequencies: list[float] = []
            levels: list[float] = []
            for key, value in row.items():
                if key.startswith("hl_"):
                    frequencies.append(float(key.removeprefix("hl_")))
                    levels.append(float(value))
            available[row["profile"].strip().upper()] = (
                np.asarray(frequencies, dtype=float),
                np.asarray(levels, dtype=float),
            )
    missing = [profile for profile in profiles if profile not in available]
    if missing:
        raise ValueError(
            "unknown Bisgaard profiles: " + ", ".join(missing)
        )
    return {profile: available[profile] for profile in profiles}


@cached_metric
def haspi_score(
    clean: np.ndarray,
    degraded: np.ndarray,
    sample_rate_hz: int,
    audiogram_frequencies_hz: np.ndarray,
    audiogram_levels_db_hl: np.ndarray,
    level1_db_spl: float,
    random_seed: int,
) -> float:
    """Compute monaural HASPI v2 with no hearing-aid processing."""
    try:
        from clarity.evaluator.haspi import haspi_v2
        from clarity.utils.audiogram import Audiogram

        from .fast_haspi import install as _install_fast_haspi

        _install_fast_haspi()  # FFT envelope filter, numerically identical to clarity's
    except ModuleNotFoundError as error:
        raise RuntimeError(
            "HASPI dependencies are missing. On Windows run "
            "scripts\\setup_windows.ps1; otherwise install pyclarity and numba."
        ) from error
    audiogram = Audiogram(
        levels=np.asarray(audiogram_levels_db_hl, dtype=float),
        frequencies=np.asarray(audiogram_frequencies_hz, dtype=float),
    )
    random_state = np.random.get_state()
    try:
        np.random.seed(random_seed)
        score, _ = haspi_v2(
            np.asarray(clean, dtype=float),
            sample_rate_hz,
            np.asarray(degraded, dtype=float),
            sample_rate_hz,
            audiogram,
            level1=float(level1_db_spl),
            itype=0,
        )
    finally:
        np.random.set_state(random_state)
    return float(score)


FIXED_ALIGNMENT_RANGE_MS = 1


@contextlib.contextmanager
def _haspi_alignment_fixed():
    """Disable HASPI's two delay alignments for the duration of one call.

    ``eb.input_align`` keeps its silence trimming but applies no shift (zero bulk
    delay, the direct-path clock; its 2 ms back-off is otherwise undone by the
    per-channel realignment), and ``eb.envelope_align`` (per channel) searches
    +/-1 ms instead of +/-100 ms, so a delay between reference and output reaches
    the auditory model. Both are restored afterwards.
    """
    eb = importlib.import_module("clarity.evaluator.haspi.eb")
    original_input, original_envelope = eb.input_align, eb.envelope_align

    def input_align_zero_lag(reference, processed):
        # No shift at all: the standard 2 ms back-off only exists because
        # envelope_align later removes it per channel.
        processed_n = len(processed)
        reference_abs = np.abs(reference)
        above = np.where(reference_abs > 0.001 * np.max(reference_abs))[0]
        start, end = above[0], min(above[-1], processed_n)
        return reference[start:end + 1], processed[start:end + 1]

    eb.input_align = input_align_zero_lag
    # Per-channel realignment limited to +/-1 ms: it still absorbs the group-delay
    # difference between the normal and impaired cochlear filters (without it,
    # HASPI drops even at tau = 0 for hearing-loss profiles), but no longer
    # searches +/-100 ms for the delayed copy.
    eb.envelope_align = lambda reference, output, *args, **kwargs: original_envelope(
        reference, output, kwargs.get("freq_sample", 24000), FIXED_ALIGNMENT_RANGE_MS)
    try:
        yield
    finally:
        eb.input_align, eb.envelope_align = original_input, original_envelope


@cached_metric
def haspi_score_fixed_alignment(
    clean: np.ndarray,
    degraded: np.ndarray,
    sample_rate_hz: int,
    audiogram_frequencies_hz: np.ndarray,
    audiogram_levels_db_hl: np.ndarray,
    level1_db_spl: float,
    random_seed: int,
) -> float:
    """HASPI v2 with both delay alignments disabled (variant for delay sensitivity).

    Not the calibrated HASPI: report as "HASPI with alignment fixed to the direct path".
    """
    unwrapped = haspi_score.__wrapped__
    with _haspi_alignment_fixed():
        return float(unwrapped(clean, degraded, sample_rate_hz, audiogram_frequencies_hz,
                               audiogram_levels_db_hl, level1_db_spl, random_seed))


def haspi_ear_scores(
    target: np.ndarray,
    output: np.ndarray,
    sample_rate_hz: int,
    audiogram_frequencies_hz: np.ndarray,
    audiogram_levels_db_hl: np.ndarray,
    presentation_level_db_spl: float,
    random_seed: int = 0,
    metric: HaspiFunction = haspi_score,
) -> dict[str, float]:
    """Score both ears using one scene-level SPL calibration.

    The pooled RMS of the clean binaural target is mapped to the configured
    presentation level. The same calibration is then reused for every output
    derived from that scene, preserving interaural and condition-level changes.
    """
    target = np.asarray(target, dtype=float)
    output = np.asarray(output, dtype=float)
    if target.ndim != 2 or output.shape != target.shape or target.shape[1] != 2:
        raise ValueError("HASPI expects equal [samples, 2 ears] target and output arrays")
    reference_rms = float(np.sqrt(np.mean(target**2)))
    if reference_rms <= EPS:
        raise ValueError("HASPI clean target has zero RMS")
    level1 = float(presentation_level_db_spl - 20.0 * np.log10(reference_rms))
    left = metric(
        target[:, 0],
        output[:, 0],
        sample_rate_hz,
        audiogram_frequencies_hz,
        audiogram_levels_db_hl,
        level1,
        random_seed,
    )
    right = metric(
        target[:, 1],
        output[:, 1],
        sample_rate_hz,
        audiogram_frequencies_hz,
        audiogram_levels_db_hl,
        level1,
        random_seed + 1,
    )
    return {
        "left": float(left),
        "right": float(right),
        "mean": float((left + right) / 2.0),
        "better": float(max(left, right)),
        "worse": float(min(left, right)),
        "level1_db_spl": level1,
    }


@cached_metric
def mbstoi_score(
    clean_left: np.ndarray,
    clean_right: np.ndarray,
    degraded_left: np.ndarray,
    degraded_right: np.ndarray,
    sample_rate_hz: int,
    grid_coarseness: int,
) -> float:
    try:
        import clarity.evaluator.mbstoi  # noqa: F401  (parameters and helpers)

        # Brian's vectorised MBSTOI (shared with the separator pipeline); numerically
        # identical to clarity's and to .fast_mbstoi.
        from .fast_mbstoi_ec import mbstoi_fast as mbstoi
    except ModuleNotFoundError as error:
        raise RuntimeError(
            "MBSTOI requires the intelligibility extra: "
            "python -m pip install -e '.[intelligibility]'"
        ) from error
    root_logger = logging.getLogger()
    previous_level = root_logger.level
    try:
        root_logger.setLevel(max(previous_level, logging.WARNING))
        return float(
            mbstoi(
                clean_left,
                clean_right,
                degraded_left,
                degraded_right,
                sample_rate_hz,
                gridcoarseness=grid_coarseness,
            )
        )
    finally:
        root_logger.setLevel(previous_level)


def binaural_intelligibility_metrics(
    output: np.ndarray,
    oracle_output: np.ndarray,
    target: np.ndarray,
    sample_rate_hz: int,
    grid_coarseness: int,
    metric: MbstoiFunction = mbstoi_score,
    oracle_score: float | None = None,
) -> dict[str, float]:
    if oracle_score is None:
        oracle_score = metric(
            target[:, 0],
            target[:, 1],
            oracle_output[:, 0],
            oracle_output[:, 1],
            sample_rate_hz,
            grid_coarseness,
        )
    output_score = metric(
        target[:, 0],
        target[:, 1],
        output[:, 0],
        output[:, 1],
        sample_rate_hz,
        grid_coarseness,
    )
    return {
        "output_mbstoi": output_score,
        "oracle_mbstoi": oracle_score,
        "mbstoi_loss_vs_oracle": oracle_score - output_score,
    }


def si_sdr(reference: np.ndarray, estimate: np.ndarray) -> float:
    reference = np.asarray(reference, dtype=np.float64).reshape(-1)
    estimate = np.asarray(estimate, dtype=np.float64).reshape(-1)
    reference = reference - np.mean(reference)
    estimate = estimate - np.mean(estimate)
    reference_energy = float(np.dot(reference, reference))
    if reference_energy < EPS:
        return math.nan
    scale = float(np.dot(estimate, reference) / (reference_energy + EPS))
    projected = scale * reference
    residual = estimate - projected
    return float(10.0 * np.log10((np.dot(projected, projected) + EPS) / (np.dot(residual, residual) + EPS)))


def snr(reference: np.ndarray, estimate: np.ndarray) -> float:
    error = np.asarray(estimate) - np.asarray(reference)
    return float(10.0 * np.log10((np.sum(np.asarray(reference) ** 2) + EPS) / (np.sum(error**2) + EPS)))


def _coefficients(signal: np.ndarray, source_a: np.ndarray, source_b: np.ndarray) -> tuple[float, float, float]:
    design = np.column_stack((source_a.reshape(-1), source_b.reshape(-1)))
    values, *_ = np.linalg.lstsq(design, signal.reshape(-1), rcond=None)
    residual = signal.reshape(-1) - design @ values
    return float(values[0]), float(values[1]), float(np.sum(residual**2))


def source_projection_metrics(signal: np.ndarray, source_a: np.ndarray, source_b: np.ndarray) -> dict[str, float]:
    coefficient_a, coefficient_b, residual_energy = _coefficients(signal, source_a, source_b)
    component_a = coefficient_a * source_a
    component_b = coefficient_b * source_b
    tir = 10.0 * np.log10((np.sum(component_a**2) + EPS) / (np.sum(component_b**2) + EPS))
    return {
        "coefficient_a": coefficient_a,
        "coefficient_b": coefficient_b,
        "effective_gain_a_db": float(20.0 * np.log10(abs(coefficient_a) + EPS)),
        "effective_gain_b_db": float(20.0 * np.log10(abs(coefficient_b) + EPS)),
        "tir_db": float(tir),
        "unmodelled_energy": residual_energy,
    }


def separator_metrics(
    estimate_a: np.ndarray,
    estimate_b: np.ndarray,
    source_a: np.ndarray,
    source_b: np.ndarray,
    sample_rate_hz: int | None = None,
) -> dict[str, float]:
    projection_a = source_projection_metrics(estimate_a, source_a, source_b)
    projection_b = source_projection_metrics(estimate_b, source_a, source_b)
    result = {
        "separator_si_sdr_a_db": float(np.nanmean([si_sdr(source_a[:, ear], estimate_a[:, ear]) for ear in range(2)])),
        "separator_si_sdr_b_db": float(np.nanmean([si_sdr(source_b[:, ear], estimate_b[:, ear]) for ear in range(2)])),
        "separator_a_target_retention_db": projection_a["effective_gain_a_db"],
        "separator_a_leakage_ratio_db": float(
            20.0 * np.log10((abs(projection_a["coefficient_a"]) + EPS) / (abs(projection_a["coefficient_b"]) + EPS))
        ),
        "separator_b_target_retention_db": projection_b["effective_gain_b_db"],
        "separator_b_leakage_ratio_db": float(
            20.0 * np.log10((abs(projection_b["coefficient_b"]) + EPS) / (abs(projection_b["coefficient_a"]) + EPS))
        ),
        "separator_a_unexplained_energy_fraction": projection_a["unmodelled_energy"] / (float(np.sum(estimate_a**2)) + EPS),
        "separator_b_unexplained_energy_fraction": projection_b["unmodelled_energy"] / (float(np.sum(estimate_b**2)) + EPS),
    }
    if sample_rate_hz is not None:
        for name, reference, estimate in (("a", source_a, estimate_a), ("b", source_b, estimate_b)):
            clean = spatial_cues(reference, sample_rate_hz)
            processed = spatial_cues(estimate, sample_rate_hz)
            result[f"separator_{name}_ild_error_db"] = processed["ild_db"] - clean["ild_db"]
            result[f"separator_{name}_itd_error_us"] = processed["itd_us"] - clean["itd_us"]
    return result


def spatial_cues(signal: np.ndarray, sample_rate_hz: int) -> dict[str, float]:
    """Broadband energy ILD and GCC-PHAT ITD within +/-1 ms.

    Whole-utterance diagnostics, not a localization or spatial-quality model.
    Silent channels yield NaN instead of a spurious finite cue.
    """
    signal = np.asarray(signal, dtype=float)
    if signal.ndim != 2 or signal.shape[1] != 2 or sample_rate_hz <= 0:
        raise ValueError("Spatial cues require stereo and a positive sample rate.")
    energies = np.sum(signal**2, axis=0)
    if np.any(energies <= EPS):
        return {"ild_db": math.nan, "itd_us": math.nan}
    n = len(signal)
    fft_size = 1 << (2 * n - 1).bit_length()
    spectrum = np.fft.rfft(signal, n=fft_size, axis=0)
    cross = spectrum[:, 0] * np.conj(spectrum[:, 1])
    correlation = np.fft.irfft(cross / np.maximum(np.abs(cross), EPS), n=fft_size)
    bound = min(round(sample_rate_hz * .001), n - 1)
    lags = np.arange(-bound, bound + 1)
    lag = lags[np.argmax(correlation[lags % fft_size])]
    return {"ild_db": float(10 * np.log10(energies[0] / energies[1])),
            "itd_us": float(lag * 1e6 / sample_rate_hz)}


def system_metrics(
    output: np.ndarray,
    oracle_output: np.ndarray,
    source_a: np.ndarray,
    source_b: np.ndarray,
) -> dict[str, float]:
    unprocessed = source_projection_metrics(source_a + source_b, source_a, source_b)
    measured = source_projection_metrics(output, source_a, source_b)
    ideal = source_projection_metrics(oracle_output, source_a, source_b)
    return {
        "output_si_sdr_vs_oracle_db": float(
            np.nanmean([si_sdr(oracle_output[:, ear], output[:, ear]) for ear in range(2)])
        ),
        "output_snr_vs_oracle_db": snr(oracle_output, output),
        "output_tir_db": measured["tir_db"],
        "oracle_tir_db": ideal["tir_db"],
        "unprocessed_tir_db": unprocessed["tir_db"],
        "output_tir_improvement_db": measured["tir_db"] - unprocessed["tir_db"],
        "oracle_tir_improvement_db": ideal["tir_db"] - unprocessed["tir_db"],
        "delta_tir_vs_oracle_db": measured["tir_db"] - ideal["tir_db"],
        "gain_error_a_db": measured["effective_gain_a_db"] - ideal["effective_gain_a_db"],
        "gain_error_b_db": measured["effective_gain_b_db"] - ideal["effective_gain_b_db"],
        "output_unmodelled_energy": measured["unmodelled_energy"],
    }
