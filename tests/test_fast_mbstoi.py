import numpy as np
import pytest

clarity = pytest.importorskip("clarity.evaluator.mbstoi")


@pytest.mark.parametrize("module", ["fast_mbstoi", "fast_mbstoi_ec"])
@pytest.mark.parametrize("coarseness", [10, 4])
def test_fast_mbstoi_matches_clarity(coarseness, module):
    import importlib
    mod = importlib.import_module(f"aar_benchmark.{module}")
    fast = getattr(mod, "mbstoi", None) or mod.mbstoi_fast
    rng = np.random.default_rng(7)
    rate = 44100
    count = int(1.5 * rate)
    time = np.arange(count) / rate
    for index in range(3):
        envelope = (1 + np.sin(2 * np.pi * (3 + index) * time)) * (time > 0.2 * index)
        clean = rng.normal(size=(2, count)) * envelope
        noisy = clean * np.array([[1.0], [0.6]]) + (0.2 + 0.6 * index) * rng.normal(size=(2, count))
        noisy[1] = np.roll(noisy[1], 5 * index)
        expected = clarity.mbstoi(clean[0], clean[1], noisy[0], noisy[1], rate, gridcoarseness=coarseness)
        assert fast(clean[0], clean[1], noisy[0], noisy[1], rate, gridcoarseness=coarseness) == pytest.approx(
            expected, abs=1e-12)



def test_fast_haspi_envelope_filter_matches_clarity():
    import importlib
    ebm = importlib.reload(pytest.importorskip("clarity.evaluator.haspi.ebm"))  # undo any install()
    from aar_benchmark.fast_haspi import env_filter
    rng = np.random.default_rng(3)
    reference, processed = rng.normal(size=(2, 20000, 32)) * 20 + 40
    for got, want in zip(env_filter(reference, processed, 32, 125, 24000),
                         ebm.env_filter(reference, processed, 32, 125, 24000)):
        assert np.allclose(got, want, rtol=0, atol=1e-9)


def test_fast_haspi_matches_clarity_with_cached_reference():
    pytest.importorskip("clarity.evaluator.haspi")
    import clarity.evaluator.haspi.eb as eb
    import clarity.evaluator.haspi.ebm as ebm
    import clarity.evaluator.haspi.haspi as haspi
    from aar_benchmark import fast_haspi, metrics
    original = (importlib_reload(eb).ear_model, importlib_reload(ebm).env_filter)
    rng = np.random.default_rng(11)
    rate, count = 24000, 24000
    clean = rng.normal(size=count) * (1 + np.sin(2 * np.pi * 4 * np.arange(count) / rate)) * 0.05
    frequencies = np.array([250, 500, 1000, 2000, 4000, 6000.0])
    jobs = [(np.roll(clean + 0.02 * k * rng.normal(size=count), 60 * k), levels, seed)
            for k in range(3) for levels, seed in ((np.zeros(6), 1), (np.array([20, 25, 35, 50, 60, 65.0]), 2))]

    def scores():
        return [metrics.haspi_score(clean, degraded, rate, frequencies, levels, 65.0, seed)
                for degraded, levels, seed in jobs]

    installer = fast_haspi.install
    try:
        def use_original():
            haspi.ear_model, haspi.env_filter = original
        fast_haspi.install = use_original
        expected = scores()
    finally:
        fast_haspi.install = installer
    assert scores() == pytest.approx(expected, abs=1e-12)


def importlib_reload(module):
    import importlib
    return importlib.reload(module)


def test_numba_ec_kernel_matches_numpy_path(monkeypatch):
    """The compiled EC search gives exactly the broadcast-numpy result."""
    from aar_benchmark import fast_mbstoi_ec

    if fast_mbstoi_ec._EC_KERNEL is None:
        pytest.skip("numba not installed")
    rng = np.random.default_rng(11)
    rate = 10000
    clean = rng.normal(size=(2 * rate, 2))
    noisy = clean + 0.7 * rng.normal(size=clean.shape)
    args = (clean[:, 0], clean[:, 1], noisy[:, 0], noisy[:, 1], rate, 1)
    compiled = fast_mbstoi_ec.mbstoi_fast(*args)
    monkeypatch.setattr(fast_mbstoi_ec, "_EC_KERNEL", None)
    assert fast_mbstoi_ec.mbstoi_fast(*args) == compiled
