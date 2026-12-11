"""Vectorised equalisation-cancellation (EC) stage for clarity's MBSTOI.

``clarity.evaluator.mbstoi.mbstoi_utils.equalisation_cancellation`` evaluates
the EC grid in a Python double loop over 1/3-octave bands and analysis
windows; for a 4 s scene that is about 4,000 iterations of a dozen small numpy
calls and dominates the cost of every MBSTOI call. This module computes the
same quantities (Andersen et al. 2018, Eqs. 7-8) for all analysis windows of a
band at once; :func:`mbstoi` likewise vectorises the STFT, the silent-frame
removal and the better-ear stage, and otherwise follows clarity's ``mbstoi``
line by line with the same parameters. The arithmetic is the reference
algorithm rearranged, not an approximation; ``tests/test_fast_mbstoi.py``
checks the result against the reference implementation.
"""
from __future__ import annotations

import inspect
import math

import numpy as np
from scipy.signal import resample
from numpy.lib.stride_tricks import sliding_window_view


def equalisation_cancellation(
    left_ear_clean_hat: np.ndarray,
    right_ear_clean_hat: np.ndarray,
    left_ear_noisy_hat: np.ndarray,
    right_ear_noisy_hat: np.ndarray,
    n_third_octave_bands: int,
    n_frames: int,
    frequency_band_edges_indices: np.ndarray,
    centre_frequencies: np.ndarray,
    taus: np.ndarray,
    n_taus: int,
    gammas: np.ndarray,
    n_gammas: int,
    intermediate_intelligibility_measure_grid: np.ndarray,
    p_ec_max: np.ndarray,
    sigma_epsilon: np.ndarray,
    sigma_delta: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """Drop-in replacement with the reference signature and outputs."""
    taus = np.asarray(taus, dtype=float).reshape(-1)              # (T,)
    gammas = np.asarray(gammas, dtype=float).reshape(-1)          # (G,)
    sigma_delta = np.asarray(sigma_delta, dtype=float).reshape(-1)
    sigma_epsilon = np.asarray(sigma_epsilon, dtype=float).reshape(-1)
    epsexp = np.exp(2 * np.log(10) ** 2 * sigma_epsilon ** 2)     # (G,)
    g_pos2, g_neg2 = 10.0 ** (2 * gammas), 10.0 ** (-2 * gammas)
    g_pos, g_neg = 10.0 ** gammas, 10.0 ** (-gammas)
    windows = intermediate_intelligibility_measure_grid.shape[1]

    for band in range(n_third_octave_bands):
        omega = centre_frequencies[band]
        tauexp = np.exp(-1j * omega * taus)                       # (T,)
        tauexp2 = np.exp(-1j * 2 * omega * taus)
        deltexp = np.exp(-2 * omega ** 2 * sigma_delta ** 2)      # (T,)
        epsdelexp = np.exp(0.5 * (np.log(10) ** 2 * sigma_epsilon[None, :] ** 2
                                  - omega ** 2 * sigma_delta[:, None] ** 2))  # (T, G)
        low = int(frequency_band_edges_indices[band, 0] - 1)
        high = int(frequency_band_edges_indices[band, 1])
        xl, xr = left_ear_clean_hat[low:high], right_ear_clean_hat[low:high]
        yl, yr = left_ear_noisy_hat[low:high], right_ear_noisy_hat[low:high]

        def windowed(per_frame: np.ndarray) -> np.ndarray:
            view = sliding_window_view(per_frame, n_frames)[:windows]          # (J, N)
            return view - view.mean(axis=1, keepdims=True)

        lx = windowed(np.sum(np.conj(xl) * xl, axis=0))
        rx = windowed(np.sum(np.conj(xr) * xr, axis=0))
        rhox = windowed(np.sum(np.conj(xr) * xl, axis=0))
        ly = windowed(np.sum(np.conj(yl) * yl, axis=0))
        ry = windowed(np.sum(np.conj(yr) * yr, axis=0))
        rhoy = windowed(np.sum(np.conj(yr) * yl, axis=0))

        def first(l1, l2, r1, r2):
            scalar = (g_pos2[None, :] * np.sum(l1 * l2, axis=1)[:, None]
                      + g_neg2[None, :] * np.sum(r1 * r2, axis=1)[:, None]) * epsexp[None, :]
            cross = np.sum(l1 * r2, axis=1) + np.sum(r1 * l2, axis=1)
            return np.broadcast_to(scalar[:, None, :], (windows, n_taus, n_gammas)) + cross[:, None, None]

        def projected(weights, rho):
            # sum_m weights[m] * Re(rho[m] * tauexp[t])
            return (np.sum(weights * rho.real, axis=1)[:, None] * tauexp.real[None, :]
                    - np.sum(weights * rho.imag, axis=1)[:, None] * tauexp.imag[None, :])

        def side(a1, a2, rho1, rho2, level):
            mix = projected(a1, rho1) + projected(a2, rho2)                     # (J, T)
            return 2.0 * mix[:, :, None] * level[None, None, :] * epsdelexp[None, :, :]

        def fourth(rho1, rho2):
            zero = np.real(np.sum(rho1 * np.conj(rho2), axis=1))[:, None]       # (J, 1)
            lagged = np.real(np.sum(rho1 * rho2, axis=1)[:, None] * tauexp2[None, :])
            values = 2.0 * (zero + deltexp[None, :] * lagged)                   # (J, T)
            return np.broadcast_to(values[:, :, None], (windows, n_taus, n_gammas))

        exy = np.real(first(lx, ly, rx, ry) - side(lx, ly, rhoy, rhox, g_pos)
                      - side(rx, ry, rhoy, rhox, g_neg) + fourth(rhox, rhoy))
        exx = np.real(first(lx, lx, rx, rx) - side(lx, lx, rhox, rhox, g_pos)
                      - side(rx, rx, rhox, rhox, g_neg) + fourth(rhox, rhox))
        eyy = np.real(first(ly, ly, ry, ry) - side(ly, ly, rhoy, rhoy, g_pos)
                      - side(ry, ry, rhoy, rhoy, g_neg) + fourth(rhoy, rhoy))

        # Reference guard: a window is invalid when any gamma column has a zero minimum.
        invalid = np.any(np.min(np.abs(exx * eyy), axis=1) == 0, axis=1)       # (J,)
        with np.errstate(divide="ignore", invalid="ignore"):
            proportion = exx / eyy
        column_max = proportion.max(axis=1)                                    # (J, G)
        tau_index = proportion.argmax(axis=1)                                  # (J, G)
        gamma_index = column_max.argmax(axis=1)                                # (J,)
        rows = np.arange(windows)
        best_tau = tau_index[rows, gamma_index]
        with np.errstate(divide="ignore", invalid="ignore"):
            value = exy[rows, best_tau, gamma_index] / np.sqrt(
                exx[rows, best_tau, gamma_index] * eyy[rows, best_tau, gamma_index])
        intermediate_intelligibility_measure_grid[band] = np.where(invalid, -1.0, value)
        p_ec_max[band] = np.where(invalid, p_ec_max[band], column_max.max(axis=1))
    return intermediate_intelligibility_measure_grid, p_ec_max


def _defaults() -> dict:
    from clarity.evaluator.mbstoi import mbstoi as reference
    return {name: parameter.default for name, parameter in inspect.signature(reference).parameters.items()
            if parameter.default is not inspect.Parameter.empty}


def _frames(signal: np.ndarray, length: int, hop: int) -> np.ndarray:
    """Rows ``signal[i:i+length]`` for ``i in range(0, len(signal) - length, hop)``."""
    starts = np.arange(0, len(signal) - length, hop)
    return sliding_window_view(signal, length)[starts]


def stft(signal: np.ndarray, win_size: int, fft_size: int) -> np.ndarray:
    window = np.hanning(win_size + 2)[1:-1]
    frames = _frames(signal.flatten(), win_size, int(win_size / 2))
    return np.fft.fft(frames * window, n=fft_size, axis=1)


def remove_silent_frames(xl, xr, yl, yr, dynamic_range=40, frame_length=256, hop=128):
    hop = int(hop)
    window = np.hanning(frame_length + 2)[1:-1]
    frames = [_frames(signal, frame_length, hop) * window for signal in (xl, xr, yl, yr)]
    eps = np.finfo("float").eps
    energies = [20 * np.log10(np.linalg.norm(f, axis=1) + eps) for f in frames[:2]]
    mask = ((np.max(energies[0]) - int(dynamic_range) - energies[0]) < 0) | (
        (np.max(energies[1]) - int(dynamic_range) - energies[1]) < 0)
    kept = [f[mask] for f in frames]
    count = kept[0].shape[0]
    length = (count - 1) * hop + frame_length
    outputs = []
    for f in kept:
        out = np.zeros(length)
        for offset in range(0, frame_length, hop):  # overlap-add in hop-sized stripes
            block = f[:, offset:offset + hop]
            index = (np.arange(count) * hop)[:, None] + offset + np.arange(block.shape[1])[None, :]
            np.add.at(out, index.ravel(), block.ravel())
        outputs.append(out)
    return tuple(outputs)


def mbstoi(left_ear_clean, right_ear_clean, left_ear_noisy, right_ear_noisy, sr_signal,
           gridcoarseness: int = 1, **overrides) -> float:
    """Same contract and parameters as ``clarity.evaluator.mbstoi.mbstoi``."""
    from clarity.evaluator.mbstoi.mbstoi_utils import thirdoct
    p = {**_defaults(), **overrides}
    sample_rate, n_frame, fft_size = p["sample_rate"], p["n_frame"], p["fft_size_in_samples"]
    bands, n_frames = p["n_third_octave_bands"], p["n_frames"]
    n_taus = math.ceil(100 / gridcoarseness)
    n_gammas = math.ceil(40 / gridcoarseness)
    signals = [np.asarray(s).flatten() for s in (left_ear_clean, right_ear_clean,
                                                 left_ear_noisy, right_ear_noisy)]
    if sr_signal != sample_rate:
        length = int(len(signals[0]) * (sample_rate / sr_signal) + 1)
        signals = [resample(s, length) for s in signals]
    signals = remove_silent_frames(*signals, p["dyn_range"], n_frame, n_frame / 2)
    matrix, centre, edges, _low, _high = thirdoct(sample_rate, fft_size, bands,
                                                  p["centre_freq_first_third_octave_hz"])
    centre = 2 * math.pi * centre
    upper = int(fft_size / 2 + 1)
    xl, xr, yl, yr = [stft(s, n_frame, fft_size).transpose()[:upper] for s in signals]
    columns = xl.shape[1]
    grid = np.zeros((bands, columns - n_frames + 1))
    p_ec_max = np.zeros_like(grid)
    taus = np.linspace(p["tau_min"], p["tau_max"], n_taus)
    gammas = np.linspace(p["gamma_min"], p["gamma_max"], n_gammas)
    sigma_epsilon = (np.sqrt(2) * p["sigma_epsilon_0"]
                     * (1 + (abs(gammas) / p["alpha_0_db"]) ** p["level_shift_deviation"]) / 20)
    gammas = gammas / 20
    sigma_delta = np.sqrt(2) * p["sigma_delta_0"] * (1 + (abs(taus) / p["tau_0"]))
    grid, p_ec_max = equalisation_cancellation(xl, xr, yl, yr, bands, n_frames, edges, centre.flatten(),
                                               taus, n_taus, gammas, n_gammas, grid, p_ec_max,
                                               sigma_epsilon, sigma_delta)

    # Better-ear stage: windows m - n_frames for m in range(n_frames, columns); the
    # reference leaves the last column of its (columns - n_frames + 1)-wide arrays at 0.
    envelopes = [matrix @ (np.abs(s) ** 2) for s in (xl, xr, yl, yr)]          # (bands, columns)
    used = columns - n_frames
    shape = (bands, columns - n_frames + 1)
    dl, dr, left_improved, right_improved = (np.zeros(shape) for _ in range(4))
    if used > 0:
        def centred(envelope):
            view = sliding_window_view(envelope, n_frames, axis=1)[:, :used]  # (bands, used, N)
            return view - np.sum(view, axis=2, keepdims=True) / n_frames
        cl, cr, nl, nr = (centred(e) for e in envelopes)
        with np.errstate(divide="ignore", invalid="ignore"):
            left_improved[:, :used] = np.sum(cl * cl, axis=2) / np.sum(nl * nl, axis=2)
            right_improved[:, :used] = np.sum(cr * cr, axis=2) / np.sum(nr * nr, axis=2)
            dl[:, :used] = np.sum(cl * nl, axis=2) / (np.linalg.norm(cl, axis=2) * np.linalg.norm(nl, axis=2))
            dr[:, :used] = np.sum(cr * nr, axis=2) / (np.linalg.norm(cr, axis=2) * np.linalg.norm(nr, axis=2))
    dl[~np.isfinite(dl)] = 0
    dr[~np.isfinite(dr)] = 0
    p_be_max = np.maximum(left_improved, right_improved)
    left_better = left_improved > right_improved
    better_ear = np.where(left_better, dl, dr)
    use_better_ear = p_be_max > p_ec_max
    grid[use_better_ear] = better_ear[use_better_ear]
    return float(np.mean(grid))
