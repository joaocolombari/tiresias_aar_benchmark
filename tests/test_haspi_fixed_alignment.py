"""HASPI variant with both delay alignments disabled (delay-sensitivity probe)."""
import numpy as np
import pytest

pytest.importorskip("clarity.evaluator.haspi")

from aar_benchmark.metrics import haspi_score, haspi_score_fixed_alignment  # noqa: E402


def _speechlike(seconds=1.5, rate=24000, seed=3):
    rng = np.random.default_rng(seed)
    t = np.arange(int(seconds * rate)) / rate
    envelope = 0.5 * (1 + np.sin(2 * np.pi * 4 * t)) * (1 + 0.5 * np.sin(2 * np.pi * 1.3 * t))
    return envelope * rng.standard_normal(t.size) * 0.05, rate


def test_fixed_alignment_matches_at_zero_delay_and_drops_with_delay(monkeypatch):
    monkeypatch.delenv("AAR_METRIC_CACHE", raising=False)
    clean, rate = _speechlike()
    freqs, nh = np.array([250, 500, 1000, 2000, 4000, 6000], float), np.zeros(6)
    args = (rate, freqs, nh, 65.0 - 20 * np.log10(np.sqrt(np.mean(clean ** 2))), 0)
    standard_0 = haspi_score(clean, clean, *args)
    fixed_0 = haspi_score_fixed_alignment(clean, clean, *args)
    assert fixed_0 == pytest.approx(standard_0, abs=1e-3)
    shift = int(0.04 * rate)  # 40 ms: a dominant delayed copy plus a weak direct path
    delayed = 0.1 * clean + np.concatenate((np.zeros(shift), clean[:-shift]))
    assert haspi_score(clean, delayed, *args) > haspi_score_fixed_alignment(clean, delayed, *args) + 0.05
    # The patch is scoped: standard HASPI is unchanged afterwards.
    assert haspi_score(clean, clean, *args) == standard_0
