"""FFT-based envelope low-pass for clarity's HASPI v2.

``clarity.evaluator.haspi.ebm.env_filter`` smooths the dB envelopes with a
long Hann FIR through direct 2-D convolution, which takes about half of every
HASPI call. :func:`env_filter` applies the same filter by FFT convolution and
then subsamples exactly as the reference does; results agree to floating-point
rounding.

:func:`ear_model` is clarity's ``eb.ear_model`` with the reference (clean
target) branch memoised. For intelligibility (``itype == 0``) the reference is
processed with normal hearing and its path depends only on the reference signal,
the level and the model constants, so the many conditions and hearing-loss
profiles scored against one clean target reuse it. The random basilar-membrane
noise is still drawn live, reference first, so the global random sequence and
every score are unchanged. ``tests/test_fast_mbstoi.py`` checks HASPI against
the reference implementation.
"""
from __future__ import annotations

import hashlib
import importlib
from collections import OrderedDict
from math import floor

import numpy as np
from scipy.signal import fftconvolve


def env_filter(reference_db, processed_db, filter_cutoff, freq_sub_sample, freq_samp):
    if freq_sub_sample > freq_samp:
        raise ValueError("upsampling rate too high.")
    if filter_cutoff > 0.5 * freq_sub_sample:
        raise ValueError("LP cutoff frequency too high.")
    if reference_db.shape[1] > reference_db.shape[0]:
        reference_db, processed_db = reference_db.T, processed_db.T
    nsamp = reference_db.shape[0]
    tfilt = 0.7 * (1000 * (1 / filter_cutoff))
    nfilt = round(0.001 * tfilt * freq_samp)
    nhalf = floor(nfilt / 2)
    nfilt = int(2 * nhalf)
    window = 0.5 * (1 - np.cos(2 * np.pi * np.arange(1, nfilt / 2 + 1) / (nfilt + 1)))
    benv = np.concatenate((window, np.flip(window)))
    benv = (benv / np.sum(benv))[:, None]
    index = np.arange(0, nsamp, floor(freq_samp / freq_sub_sample))
    outputs = []
    for envelope in (reference_db, processed_db):
        filtered = fftconvolve(envelope, benv, mode="full", axes=0)[nhalf: nhalf + nsamp, :]
        outputs.append(filtered[index, :])
    return outputs[0], outputs[1]


def _gammatone_single(signal, bandwidth, freq_sample, center_freq,
                      ear_q=9.26449, min_bandwidth=24.7):
    """One-signal branch of ``eb.gammatone_basilar_membrane`` (same operations)."""
    from clarity.evaluator.haspi.eb import gammatone_bandwidth_demodulation, lfilter
    erb = min_bandwidth + (center_freq / ear_q)
    tpt = 2 * np.pi / freq_sample
    tpt_bw = bandwidth * tpt * erb * 1.019
    a = np.exp(-tpt_bw)
    a_1 = 4.0 * a
    a_2 = -6.0 * a * a
    a_3 = 4.0 * a * a * a
    a_4 = -a * a * a * a
    a_5 = 4.0 * a * a
    gain = 2.0 * (1 - a_1 - a_2 - a_3 - a_4) / (1 + a_1 + a_5)
    npts = len(signal)
    sincf, coscf = gammatone_bandwidth_demodulation(npts, tpt, center_freq, np.zeros(npts), np.zeros(npts))
    ureal = lfilter([1, a_1, a_5], [1, -a_1, -a_2, -a_3, -a_4], signal * coscf)
    uimag = lfilter([1, a_1, a_5], [1, -a_1, -a_2, -a_3, -a_4], signal * sincf)
    return gain * np.sqrt(ureal * ureal + uimag * uimag), gain * (ureal * coscf + uimag * sincf)


_REFERENCE_CACHE: "OrderedDict[str, dict]" = OrderedDict()
_CACHE_SIZE = 8


def _reference_branch(eb, reference_mid, freq_sample, level1, nchan, shift, m_delay):
    key = hashlib.sha1(reference_mid.tobytes()).hexdigest() + repr((float(freq_sample), float(level1),
                                                                    nchan, shift, m_delay))
    if key in _REFERENCE_CACHE:
        _REFERENCE_CACHE.move_to_end(key)
        return _REFERENCE_CACHE[key]
    center = eb.center_frequency(nchan)
    attn_ohc, bandwidth_min, low_knee, compression_ratio, attn_ihc = eb.loss_parameters(np.zeros(6), center)
    center_control = eb.center_frequency(nchan, shift)
    _, bandwidth_1, _, _, _ = eb.loss_parameters(np.full(6, 100), center_control)
    nsamp = len(reference_mid)
    out = {"bandwidth": np.zeros(nchan), "average": np.zeros(nchan), "control_average": np.zeros(nchan),
           "compression_pre": [], "b_pre": np.zeros((nchan, nsamp)), "db": np.zeros((nchan, nsamp)),
           "b": np.zeros((nchan, nsamp))}
    for n in range(nchan):
        control, _ = _gammatone_single(reference_mid, bandwidth_1[n], freq_sample, center_control[n])
        out["bandwidth"][n] = eb.bandwidth_adjust(control, bandwidth_min[n], bandwidth_1[n], level1)
        env, bm = _gammatone_single(reference_mid, out["bandwidth"][n], freq_sample, center[n])
        out["average"][n] = np.sqrt(np.mean(env ** 2))
        out["control_average"][n] = np.sqrt(np.mean(control ** 2))
        compression, out["b_pre"][n] = eb.env_compress_basilar_membrane(
            env, bm, control, attn_ohc[n], low_knee[n], compression_ratio[n], freq_sample, level1)
        out["compression_pre"].append(compression)
        compression, b_sl = eb.envelope_sl(compression, out["b_pre"][n], attn_ihc[n], level1)
        out["db"][n], out["b"][n] = eb.inner_hair_cell_adaptation(compression, b_sl, 2, freq_sample)
    if m_delay > 0:
        out["db"] = eb.group_delay_compensate(out["db"], out["bandwidth"], center, freq_sample)
    out["sl"] = eb.convert_rms_to_sl(out["average"], out["control_average"], attn_ohc, low_knee,
                                     compression_ratio, attn_ihc, level1)
    _REFERENCE_CACHE[key] = out
    if len(_REFERENCE_CACHE) > _CACHE_SIZE:
        _REFERENCE_CACHE.popitem(last=False)
    return out


def ear_model(reference, reference_freq, processed, processed_freq, hearing_loss, itype, level1,
              nchan=32, m_delay=1, shift=None):
    """``eb.ear_model`` with the normal-hearing reference branch memoised (itype 0 only)."""
    eb = importlib.import_module("clarity.evaluator.haspi.eb")
    if itype != 0:
        return _ORIGINAL_EAR_MODEL(reference, reference_freq, processed, processed_freq, hearing_loss,
                                   itype, level1, nchan, m_delay, shift)
    center = eb.center_frequency(nchan)
    attn_ohc_y, bandwidth_min_y, low_knee_y, compression_ratio_y, attn_ihc_y = eb.loss_parameters(
        hearing_loss, center)
    center_control = eb.center_frequency(nchan, shift)
    _, bandwidth_1, _, _, _ = eb.loss_parameters(np.full(6, 100), center_control)
    reference_24hz, _ = eb.resample_24khz(reference, reference_freq)
    processed_24hz, freq_sample = eb.resample_24khz(processed, processed_freq)
    length = min(len(reference_24hz), len(processed_24hz))
    reference_24hz, processed_24hz = eb.input_align(reference_24hz[:length], processed_24hz[:length])
    nsamp = len(reference_24hz)
    reference_mid = eb.middle_ear(reference_24hz, freq_sample)
    processed_mid = eb.middle_ear(processed_24hz, freq_sample)
    ref = _reference_branch(eb, reference_mid, freq_sample, level1, nchan, shift, m_delay)

    processed_db = np.zeros((nchan, nsamp))
    processed_b = np.zeros((nchan, nsamp))
    processed_average = np.zeros(nchan)
    processed_control_average = np.zeros(nchan)
    for n in range(nchan):
        control, _ = _gammatone_single(processed_mid, bandwidth_1[n], freq_sample, center_control[n])
        bandwidth = eb.bandwidth_adjust(control, bandwidth_min_y[n], bandwidth_1[n], level1)
        env, bm = _gammatone_single(processed_mid, bandwidth, freq_sample, center[n])
        processed_average[n] = np.sqrt(np.mean(env ** 2))
        processed_control_average[n] = np.sqrt(np.mean(control ** 2))
        compression, b = eb.env_compress_basilar_membrane(
            env, bm, control, attn_ohc_y[n], low_knee_y[n], compression_ratio_y[n], freq_sample, level1)
        compression = eb.envelope_align(ref["compression_pre"][n], compression)
        b = eb.envelope_align(ref["b_pre"][n], b)
        compression, b = eb.envelope_sl(compression, b, attn_ihc_y[n], level1)
        processed_db[n], processed_b[n] = eb.inner_hair_cell_adaptation(compression, b, 2, freq_sample)

    reference_bm = eb.basilar_membrane_add_noise(ref["b"], -10, level1)   # same draw order as clarity
    processed_bm = eb.basilar_membrane_add_noise(processed_b, -10, level1)
    reference_db = ref["db"]
    if m_delay > 0:
        processed_db = eb.group_delay_compensate(processed_db, ref["bandwidth"], center, freq_sample)
        reference_bm = eb.group_delay_compensate(reference_bm, ref["bandwidth"], center, freq_sample)
        processed_bm = eb.group_delay_compensate(processed_bm, ref["bandwidth"], center, freq_sample)
    processed_sl = eb.convert_rms_to_sl(processed_average, processed_control_average, attn_ohc_y,
                                        low_knee_y, compression_ratio_y, attn_ihc_y, level1)
    return reference_db.copy(), reference_bm, processed_db, processed_bm, ref["sl"].copy(), processed_sl, freq_sample


_ORIGINAL_EAR_MODEL = None


def install() -> None:
    """Make clarity's HASPI use the FFT envelope filter and the memoised ear model (idempotent)."""
    global _ORIGINAL_EAR_MODEL
    eb = importlib.import_module("clarity.evaluator.haspi.eb")
    if _ORIGINAL_EAR_MODEL is None:
        _ORIGINAL_EAR_MODEL = eb.ear_model if eb.ear_model is not ear_model else None
    for name in ("clarity.evaluator.haspi.ebm", "clarity.evaluator.haspi.haspi"):
        module = importlib.import_module(name)
        if hasattr(module, "env_filter"):
            module.env_filter = env_filter
        if hasattr(module, "ear_model"):
            module.ear_model = ear_model
