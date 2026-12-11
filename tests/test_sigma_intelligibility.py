from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

from aar_benchmark.sigma_intelligibility import (
    StylePair,
    _coarse_candidate_map,
    _head_angle_grid,
    _integrate_pair_scores,
    _select_convergence_pairs,
    select_ears_style_pairs,
    summarize_sigma_intelligibility,
)
from aar_benchmark.models import SpeechItem
from aar_benchmark.sigma_experiment import (
    ANALYTICAL_SIGMA_RATIO,
    analytical_angular_mean_delta_tir_db,
    analytical_optimal_sigma_deg,
)
from aar_benchmark.spatial import unique_mirrored_sides


def test_style_selection_uses_requested_disjoint_speaker_pairs_per_class(
    tmp_path: Path,
) -> None:
    styles = ("regular", "loud", "whisper")
    for speaker in ("p001", "p002", "p003", "p004", "p005", "p006"):
        directory = tmp_path / speaker
        directory.mkdir()
        for style in styles:
            (directory / f"sentences_01_{style}.wav").touch()
            (directory / f"sentences_02_{style}.wav").touch()
    config = SimpleNamespace(
        ears_root=tmp_path,
        seed=2026,
        sigma_intelligibility=SimpleNamespace(
            speech_styles=styles,
            pairs_per_style=3,
        ),
    )

    first = select_ears_style_pairs(config)
    second = select_ears_style_pairs(config)

    assert len(first) == 9
    assert [pair.style for pair in first] == [style for style in styles for _ in range(3)]
    assert [pair for pair in first] == [pair for pair in second]
    assert all(pair.target.speaker_id != pair.interferer.speaker_id for pair in first)
    assert all(pair.target.path.stem != pair.interferer.path.stem for pair in first)
    assert len({pair.pair_id for pair in first}) == 3
    for pair_id in {pair.pair_id for pair in first}:
        repeated = [pair for pair in first if pair.pair_id == pair_id]
        assert {pair.style for pair in repeated} == set(styles)
        assert len({pair.target.speaker_id for pair in repeated}) == 1
        assert len({pair.interferer.speaker_id for pair in repeated}) == 1
    for style in styles:
        speakers = {
            speaker
            for pair in first
            if pair.style == style
            for speaker in (pair.target.speaker_id, pair.interferer.speaker_id)
        }
        assert len(speakers) == 6


def test_style_selection_can_exclude_validation_speakers(tmp_path: Path) -> None:
    for speaker in ("p001", "p002", "p003", "p004", "p005", "p006", "p007", "p008"):
        directory = tmp_path / speaker
        directory.mkdir()
        (directory / "sentences_01_regular.wav").touch()
    config = SimpleNamespace(
        ears_root=tmp_path,
        seed=2026,
        sigma_intelligibility=SimpleNamespace(
            speech_styles=("regular",),
            pairs_per_style=2,
        ),
    )
    validation = select_ears_style_pairs(config)
    excluded = {
        speaker
        for pair in validation
        for speaker in (pair.target.speaker_id, pair.interferer.speaker_id)
    }
    test_pairs = select_ears_style_pairs(
        config,
        excluded_speakers=excluded,
        selection_namespace="system-test",
        split="test",
    )

    assert all(pair.target.split == "test" for pair in test_pairs)
    assert all(pair.interferer.split == "test" for pair in test_pairs)
    assert not excluded.intersection(
        speaker
        for pair in test_pairs
        for speaker in (pair.target.speaker_id, pair.interferer.speaker_id)
    )


def test_style_selection_is_independent_of_absolute_dataset_path(
    tmp_path: Path,
) -> None:
    styles = ("regular", "loud")
    roots = (tmp_path / "mac" / "EARS", tmp_path / "windows" / "EARS")
    for root in roots:
        for speaker in ("p001", "p002", "p003", "p004"):
            directory = root / speaker
            directory.mkdir(parents=True)
            for sentence in ("01", "02", "03"):
                for style in styles:
                    (directory / f"sentences_{sentence}_{style}.wav").touch()

    def selected(root: Path) -> list[tuple[str, str, str, str]]:
        config = SimpleNamespace(
            ears_root=root,
            seed=2026,
            sigma_intelligibility=SimpleNamespace(
                speech_styles=styles,
                pairs_per_style=2,
            ),
        )
        return [
            (
                pair.target.speaker_id,
                pair.interferer.speaker_id,
                pair.target.path.relative_to(root).as_posix(),
                pair.interferer.path.relative_to(root).as_posix(),
            )
            for pair in select_ears_style_pairs(config)
        ]

    assert selected(roots[0]) == selected(roots[1])


def test_head_angle_grid_uses_two_degree_spacing_and_keeps_boundaries() -> None:
    grid = _head_angle_grid(30.0, 2.0)

    assert grid[0] == -15.0
    assert grid[-1] == 15.0
    assert 0.0 in grid
    assert np.all(np.diff(grid) <= 2.0)


def test_analytical_sigma_ratio_is_the_controller_maximum() -> None:
    candidates = np.array(
        [ANALYTICAL_SIGMA_RATIO - 0.01, ANALYTICAL_SIGMA_RATIO, ANALYTICAL_SIGMA_RATIO + 0.01]
    )
    scores = analytical_angular_mean_delta_tir_db(candidates)

    assert np.argmax(scores) == 1
    assert np.isclose(scores[1], 6.849504161975713)


def test_mirrored_rear_interferer_is_not_duplicated() -> None:
    assert unique_mirrored_sides(170.0, (-1, 1)) == (-1, 1)
    assert unique_mirrored_sides(180.0, (-1, 1)) == (-1,)


def test_circular_policy_bends_beyond_120_degrees() -> None:
    assert np.isclose(analytical_optimal_sigma_deg(120.0) / 120.0, 0.3998203)
    assert np.isclose(analytical_optimal_sigma_deg(180.0), 59.4101, atol=1e-3)


def test_coarse_grid_keeps_endpoints_fixed_and_geometric_candidates() -> None:
    policy = pd.DataFrame(
        [
            {"source_separation_deg": 30.0, "sigma_deg": sigma, "optimal": sigma == 12.0}
            for sigma in (2.0, 12.0, 30.0, 60.0)
        ]
    )
    config = SimpleNamespace(
        spatial_envelope=SimpleNamespace(
            sigma_values_deg=tuple(float(value) for value in range(2, 61, 2)),
            source_separations_deg=(30.0,),
        ),
        sigma_intelligibility=SimpleNamespace(
            coarse_sigma_step_deg=4.0,
            fixed_sigma_values_deg=(30.0,),
        ),
    )

    candidates = _coarse_candidate_map(policy, config)[30.0]

    assert candidates[0] == 2.0
    assert candidates[-1] == 60.0
    assert 12.0 in candidates
    assert 30.0 in candidates


def test_convergence_pairs_keep_complete_fixed_dyads(tmp_path: Path) -> None:
    pairs = [
        StylePair(
            pair_id=f"dyad_{index:02d}",
            style=style,
            target=SpeechItem(
                "target", f"a{index}", "validation", tmp_path / f"a_{style}.wav"
            ),
            interferer=SpeechItem(
                "interferer", f"b{index}", "validation", tmp_path / f"b_{style}.wav"
            ),
        )
        for style in ("regular", "loud", "whisper")
        for index in (1, 2)
    ]

    selected = _select_convergence_pairs(pairs, 1)

    assert {pair.pair_id for pair in selected} == {"dyad_01"}
    assert {pair.style for pair in selected} == {"regular", "loud", "whisper"}


def test_intelligibility_ranking_is_order_invariant_and_marks_equivalence() -> None:
    trials = pd.DataFrame(
        [
            {
                "pair_id": f"{style}_01",
                "source_separation_deg": separation,
                "sigma_deg": sigma,
                "speech_style": style,
                "hrir_configuration": "SYNTHETIC:ears",
                "head_yaw_deg": head_yaw,
                "mbstoi": score,
                "mbstoi_unprocessed": 0.50,
                "mbstoi_gain": score - 0.50,
            }
            for separation in (30.0, 60.0)
            for sigma, score in ((15.0, 0.72), (30.0, 0.715))
            for style in ("regular", "loud", "whisper")
            for head_yaw in (-separation / 2.0, 0.0, separation / 2.0)
        ]
    )
    policy = pd.DataFrame(
        [
            {"source_separation_deg": 30.0, "sigma_deg": 15.0, "optimal": True},
            {"source_separation_deg": 30.0, "sigma_deg": 30.0, "optimal": False},
            {"source_separation_deg": 60.0, "sigma_deg": 15.0, "optimal": True},
            {"source_separation_deg": 60.0, "sigma_deg": 30.0, "optimal": False},
        ]
    )

    expected, expected_pairs = summarize_sigma_intelligibility(
        trials, policy, 0.01, bootstrap_samples=500, bootstrap_seed=17
    )
    shuffled, shuffled_pairs = summarize_sigma_intelligibility(
        trials.sample(frac=1.0, random_state=17),
        policy,
        0.01,
        bootstrap_samples=500,
        bootstrap_seed=17,
    )

    pd.testing.assert_frame_equal(expected, shuffled)
    pd.testing.assert_frame_equal(expected_pairs, shuffled_pairs)
    assert expected.loc[expected["sigma_deg"] == 15.0, "intelligibility_rank"].eq(1).all()
    assert expected.loc[expected["sigma_deg"] == 15.0, "practically_equivalent_to_best"].all()
    # Constant paired loss .005 is inside +/- .01 even when marginal CIs
    # do not overlap. Marginal overlap was the wrong equivalence criterion.
    assert expected.loc[
        expected["sigma_deg"] == 30.0, "practically_equivalent_to_best"
    ].all()
    assert expected["positive_gain_fraction"].eq(1.0).all()


def test_angular_mbstoi_uses_normalized_trapezoidal_area() -> None:
    trials = pd.DataFrame(
        [
            {
                "pair_id": "regular_01",
                "speech_style": "regular",
                "hrir_configuration": "SYNTHETIC:ears",
                "source_separation_deg": 40.0,
                "sigma_deg": 20.0,
                "head_yaw_deg": angle,
                "mbstoi": score,
                "mbstoi_unprocessed": 0.4,
                "mbstoi_gain": score - 0.4,
            }
            for angle, score in ((-20.0, 0.4), (0.0, 0.8), (20.0, 0.4))
        ]
    )

    result = _integrate_pair_scores(trials).iloc[0]

    assert np.isclose(result.angular_mean_mbstoi, 0.6)
    assert np.isclose(result.angular_mean_mbstoi_unprocessed, 0.4)
    assert np.isclose(result.angular_mean_mbstoi_gain, 0.2)


def test_speech_styles_are_averaged_within_fixed_dyad() -> None:
    trials = pd.DataFrame(
        [
            {
                "pair_id": "dyad_01",
                "speech_style": style,
                "hrir_configuration": "SYNTHETIC:ears",
                "source_separation_deg": 40.0,
                "sigma_deg": 20.0,
                "head_yaw_deg": angle,
                "mbstoi": score,
                "mbstoi_unprocessed": 0.4,
                "mbstoi_gain": score - 0.4,
            }
            for style, score in (("regular", 0.6), ("loud", 0.8))
            for angle in (-20.0, 0.0, 20.0)
        ]
    )

    result = _integrate_pair_scores(trials)

    assert len(result) == 1
    assert result.iloc[0].pair_id == "dyad_01"
    assert result.iloc[0].speech_style_count == 2
    assert np.isclose(result.iloc[0].angular_mean_mbstoi, 0.7)
