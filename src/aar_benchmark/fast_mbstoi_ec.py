# Copied from Brian's aar_pilot/fast_mbstoi.py (brian-causal-aar-validation, sha256 4b86900d...7ea0)
# on 2026-12-09 to use one MBSTOI implementation in both pipelines (DECISOES_2026-12-09, sec. 4).
# Numerically identical to aar_benchmark.fast_mbstoi and to clarity (<= 2.2e-16 on 20 G = 20 dB cells)
# and ~2.7x faster at gridcoarseness = 1; at gridcoarseness = 10 the older module is faster.
"""Vectorised MBSTOI: same algorithm and parameters as clarity.evaluator.mbstoi.mbstoi.

The reference implementation spends ~90% of its time in a Python double loop over
(1/3-octave band, frame) in equalisation_cancellation, evaluating 12 small (n_taus x n_gammas)
grid expressions per iteration (~15 bands x ~1000 frames for 6 s of audio). Every one of
those expressions depends on the frame only through a handful of scalars, so here the
scalars are computed for all frames at once and the grids are built with broadcasting.
The better-ear loop and the 1/3-octave envelope loop are vectorised the same way.
Resampling, silent-frame removal and the STFT are the reference functions, unchanged.

Only floating-point summation order changes; the result matches the reference to ~1e-12.
"""
from __future__ import annotations

import math
import os

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from scipy.signal import resample

from clarity.evaluator.mbstoi.mbstoi_utils import remove_silent_frames, stft, thirdoct

CHUNK = 32  # frames per broadcast block (bounds memory: CHUNK x n_taus x n_gammas)


def _ec_kernel_py(fxx, axx, bxx, cxx, fyy, ayy, byy, cyy, fxy, axy, bxy, cxy, k1, k2):
    """Fused EC grid search per frame (same arithmetic order as the numpy version:
    e = a*k1; e += b*k2; e += first; e += c), without the (frames, taus, gammas) arrays."""
    J = fxx.shape[0]
    T, G = k1.shape
    d = np.empty(J)
    p = np.zeros(J)
    best_t = np.empty(G, dtype=np.int64)
    best_v = np.empty(G)
    for j in range(J):
        bad = False
        for g in range(G):
            mn = np.inf
            bv = -np.inf
            bt = -1
            for t in range(T):
                ex = axx[j, t] * k1[t, g]
                ex += bxx[j, t] * k2[t, g]
                ex += fxx[j, g]
                ex += cxx[j, t]
                ey = ayy[j, t] * k1[t, g]
                ey += byy[j, t] * k2[t, g]
                ey += fyy[j, g]
                ey += cyy[j, t]
                prod = abs(ex * ey)
                if prod < mn:
                    mn = prod
                v = ex / ey
                # numpy argmax semantics: the first NaN wins, otherwise the first maximum
                if bt < 0:
                    bv = v
                    bt = t
                elif bv != bv:
                    pass
                elif v != v or v > bv:
                    bv = v
                    bt = t
            if mn == 0.0:
                bad = True
            best_t[g] = bt
            best_v[g] = bv
        if bad:
            d[j] = -1.0
            p[j] = 0.0
            continue
        gs = 0  # numpy argmax over gammas: first NaN, otherwise first maximum
        for g in range(1, G):
            if best_v[gs] != best_v[gs]:
                break
            if best_v[g] != best_v[g] or best_v[g] > best_v[gs]:
                gs = g
        ts = best_t[gs]
        vxx = fxx[j, gs] + axx[j, ts] * k1[ts, gs] + bxx[j, ts] * k2[ts, gs] + cxx[j, ts]
        vyy = fyy[j, gs] + ayy[j, ts] * k1[ts, gs] + byy[j, ts] * k2[ts, gs] + cyy[j, ts]
        vxy = fxy[j, gs] + axy[j, ts] * k1[ts, gs] + bxy[j, ts] * k2[ts, gs] + cxy[j, ts]
        d[j] = vxy / np.sqrt(vxx * vyy)
        p[j] = best_v[gs]
    return d, p


# numba (09/12, João): the EC grid search compiled per frame. Same arithmetic in the same
# order as the broadcast version (identical results, ~1.37x per MBSTOI call at
# gridcoarseness 1). AAR_MBSTOI_NUMBA=0 or a missing numba falls back to numpy.
_EC_KERNEL = None
if os.environ.get("AAR_MBSTOI_NUMBA", "1") != "0":
    try:
        import numba

        _EC_KERNEL = numba.njit(cache=True)(_ec_kernel_py)
    except ImportError:  # pragma: no cover
        _EC_KERNEL = None


def _windows(v: np.ndarray, n: int) -> np.ndarray:
    """(T,) -> (T-n+1, n) sliding windows with their mean removed (as the reference)."""
    w = sliding_window_view(v, n)
    return w - w.mean(axis=1, keepdims=True)


def _ec_band(xl, xr, yl, yr, n_frames, wc, taus, gammas, epsexp, sigma_delta, sigma_epsilon):
    """EC stage for one band, all frames. Returns (d, p_ec_max) of length J."""
    n_taus, n_gammas = taus.size, gammas.size
    # per-column energies / cross terms (summed over the band's bins, as the reference)
    lx = np.sum(np.conj(xl) * xl, axis=0).real
    rx = np.sum(np.conj(xr) * xr, axis=0).real
    cx = np.sum(np.conj(xr) * xl, axis=0)
    ly = np.sum(np.conj(yl) * yl, axis=0).real
    ry = np.sum(np.conj(yr) * yr, axis=0).real
    cy = np.sum(np.conj(yr) * yl, axis=0)
    Lx, Rx, Ly, Ry = (_windows(v, n_frames) for v in (lx, rx, ly, ry))
    Px, Py = _windows(cx, n_frames), _windows(cy, n_frames)  # rho (complex)

    g_pos = 10.0 ** (2 * gammas)          # (G,)
    g_neg = 10.0 ** (-2 * gammas)
    g1 = 10.0 ** gammas
    gm1 = 10.0 ** -gammas
    tau_ph = np.exp(-1j * wc * taus)      # (T,)
    tau_ph2 = np.exp(-1j * 2 * wc * taus)
    deltexp = np.exp(-2 * wc ** 2 * sigma_delta ** 2)  # (T,)
    epsdelexp = np.exp(0.5 * (np.log(10) ** 2 * sigma_epsilon[None, :] ** 2
                              - wc ** 2 * sigma_delta[:, None] ** 2))  # (T, G)

    k1 = -2.0 * g1 * epsdelexp   # (T, G)
    k2 = -2.0 * gm1 * epsdelexp

    def parts(L1, L2, R1, R2, r1, r2, s1, s2, q1, q2):
        """Per-frame pieces of first - second - third + fourth (reference term order)."""
        first = ((g_pos * np.sum(L1 * L2, axis=1)[:, None]
                  + g_neg * np.sum(R1 * R2, axis=1)[:, None]) * epsexp
                 + (np.sum(L1 * R2, axis=1) + np.sum(R1 * L2, axis=1))[:, None])  # (J, G)
        # sum_k L_k Re(rho_k e^{-i w tau}) = Re((sum_k L_k rho_k) e^{-i w tau}) since L is real
        a = np.real((np.sum(L1 * r1, axis=1) + np.sum(L2 * r2, axis=1))[:, None] * tau_ph)  # (J, T)
        b = np.real((np.sum(R1 * s1, axis=1) + np.sum(R2 * s2, axis=1))[:, None] * tau_ph)
        c0 = np.real(np.sum(q1 * np.conj(q2), axis=1))  # (J,)
        c = 2.0 * (c0[:, None] + np.real(np.sum(q1 * q2, axis=1)[:, None] * tau_ph2) * deltexp)  # (J, T)
        return first, a, b, c

    def grid(pp, sl):
        first, a, b, c = (v[sl] for v in pp)
        e = a[:, :, None] * k1
        e += b[:, :, None] * k2
        e += first[:, None, :]
        e += c[:, :, None]
        return e

    def point(pp, rows, t, g):
        first, a, b, c = pp
        return first[rows, g] + a[rows, t] * k1[t, g] + b[rows, t] * k2[t, g] + c[rows, t]

    pxy = parts(Lx, Ly, Rx, Ry, Py, Px, Py, Px, Px, Py)
    pxx = parts(Lx, Lx, Rx, Rx, Px, Px, Px, Px, Px, Px)
    pyy = parts(Ly, Ly, Ry, Ry, Py, Py, Py, Py, Py, Py)
    if _EC_KERNEL is not None:
        return _EC_KERNEL(*pxx, *pyy, *pxy, np.ascontiguousarray(k1), np.ascontiguousarray(k2))
    J = Lx.shape[0]
    d = np.empty(J)
    p = np.zeros(J)
    for s in range(0, J, CHUNK):
        sl = slice(s, s + CHUNK)
        exx = grid(pxx, sl)
        eyy = grid(pyy, sl)
        n = exx.shape[0]
        # reference: `np.min(abs(exx*eyy), axis=0).all() < 1e-40` is True iff some
        # per-gamma minimum is exactly zero; then d = -1 and p_ec_max stays 0.
        bad = ~np.all(np.min(np.abs(exx * eyy), axis=1) != 0, axis=1)
        with np.errstate(divide="ignore", invalid="ignore"):
            prop = np.divide(exx, eyy, out=exx)
        idx1 = prop.argmax(axis=1)                       # (n, G)
        tmp = np.take_along_axis(prop, idx1[:, None, :], axis=1)[:, 0, :]
        idx2 = tmp.argmax(axis=1)                        # (n,)
        rows = np.arange(s, s + n)
        t_sel = idx1[rows - s, idx2]
        vxx, vyy = point(pxx, rows, t_sel, idx2), point(pyy, rows, t_sel, idx2)
        with np.errstate(divide="ignore", invalid="ignore"):
            dd = point(pxy, rows, t_sel, idx2) / np.sqrt(vxx * vyy)
        d[sl] = np.where(bad, -1.0, dd)
        p[sl] = np.where(bad, 0.0, tmp.max(axis=1))
    return d, p


def mbstoi_fast(left_ear_clean, right_ear_clean, left_ear_noisy, right_ear_noisy, sr_signal,
                gridcoarseness: int = 1, sample_rate: float = 10000.0, n_frame: int = 256,
                fft_size_in_samples: int = 512, n_third_octave_bands: int = 15,
                centre_freq_first_third_octave_hz: int = 150, n_frames: int = 30,
                dyn_range: int = 40, tau_min: float = -0.001, tau_max: float = 0.001,
                gamma_min: int = -20, gamma_max: int = 20, sigma_delta_0: float = 65e-6,
                sigma_epsilon_0: float = 1.5, alpha_0_db: int = 13, tau_0: float = 1.6e-3,
                level_shift_deviation: float = 1.6) -> float:
    n_taus = math.ceil(100 / gridcoarseness)
    n_gammas = math.ceil(40 / gridcoarseness)
    sigs = [np.asarray(s).flatten() for s in (left_ear_clean, right_ear_clean, left_ear_noisy, right_ear_noisy)]
    if sr_signal != sample_rate:
        n_out = int(len(sigs[0]) * (sample_rate / sr_signal) + 1)
        sigs = [resample(s, n_out) for s in sigs]
    xl, xr, yl, yr = remove_silent_frames(*sigs, dyn_range, n_frame, n_frame / 2)

    obm, cf, edges, _, _ = thirdoct(sample_rate, fft_size_in_samples, n_third_octave_bands,
                                    centre_freq_first_third_octave_hz)
    cf = (2 * math.pi * cf).flatten()
    up = int(fft_size_in_samples / 2 + 1)
    XL, XR, YL, YR = (stft(s, n_frame, fft_size_in_samples).transpose()[0:up, :] for s in (xl, xr, yl, yr))
    T = XL.shape[1]

    taus = np.linspace(tau_min, tau_max, n_taus)
    gammas = np.linspace(gamma_min, gamma_max, n_gammas)
    sigma_epsilon = np.sqrt(2) * sigma_epsilon_0 * (1 + (abs(gammas) / alpha_0_db) ** level_shift_deviation) / 20
    gammas = gammas / 20
    sigma_delta = np.sqrt(2) * sigma_delta_0 * (1 + (abs(taus) / tau_0))
    epsexp = np.exp(2 * np.log(10) ** 2 * sigma_epsilon ** 2)

    J = T - n_frames + 1
    d_ec = np.zeros((n_third_octave_bands, J))
    p_ec = np.zeros((n_third_octave_bands, J))
    for i in range(n_third_octave_bands):
        b = slice(int(edges[i, 0] - 1), int(edges[i, 1]))
        d_ec[i], p_ec[i] = _ec_band(XL[b], XR[b], YL[b], YR[b], n_frames, cf[i], taus, gammas,
                                    epsexp, sigma_delta, sigma_epsilon)

    # better ear (reference loops m in range(n_frames, T): the last of the J columns stays 0)
    env = [obm @ (np.abs(S) ** 2) for S in (XL, XR, YL, YR)]  # (bands, T)
    dl = np.zeros((n_third_octave_bands, J))
    dr = np.zeros_like(dl)
    li = np.zeros_like(dl)
    ri = np.zeros_like(dl)
    W = [sliding_window_view(e[:, :T - 1], n_frames, axis=1) for e in env]  # (bands, J-1, n)
    xln, xrn, yln, yrn = (w - np.sum(w, axis=2, keepdims=True) / n_frames for w in W)
    with np.errstate(divide="ignore", invalid="ignore"):
        li[:, :J - 1] = np.sum(xln * xln, axis=2) / np.sum(yln * yln, axis=2)
        ri[:, :J - 1] = np.sum(xrn * xrn, axis=2) / np.sum(yrn * yrn, axis=2)
        dl[:, :J - 1] = np.sum(xln * yln, axis=2) / (np.linalg.norm(xln, axis=2) * np.linalg.norm(yln, axis=2))
        dr[:, :J - 1] = np.sum(xrn * yrn, axis=2) / (np.linalg.norm(xrn, axis=2) * np.linalg.norm(yrn, axis=2))
    dl[~np.isfinite(dl)] = 0
    dr[~np.isfinite(dr)] = 0
    p_be = np.maximum(li, ri)
    left_better = li > ri
    d_be = np.where(left_better, dl, dr)
    use_be = p_be > p_ec
    d_ec[use_be] = d_be[use_be]
    return float(np.mean(d_ec))
