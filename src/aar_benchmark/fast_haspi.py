"""FFT-based envelope low-pass for clarity's HASPI v2.

``clarity.evaluator.haspi.ebm.env_filter`` smooths the dB envelopes with a
long Hann FIR through direct 2-D convolution, which takes about half of every
HASPI call. :func:`env_filter` applies the same filter by FFT convolution and
then subsamples exactly as the reference does; results agree to floating-point
rounding (``tests/test_fast_mbstoi.py`` checks HASPI against the reference).
"""
from __future__ import annotations

import importlib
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


def install() -> None:
    """Make clarity's HASPI use the FFT envelope filter (idempotent)."""
    for name in ("clarity.evaluator.haspi.ebm", "clarity.evaluator.haspi.haspi"):
        module = importlib.import_module(name)
        if hasattr(module, "env_filter"):
            module.env_filter = env_filter
