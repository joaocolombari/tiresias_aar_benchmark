from __future__ import annotations

from pathlib import Path

import pytest

from aar_benchmark.campaign import parse_separator_spec


def test_parse_separator_spec_preserves_name_and_directory(tmp_path: Path) -> None:
    name, directory = parse_separator_spec(f"STAT={tmp_path}")
    assert name == "STAT"
    assert directory == tmp_path.resolve()


@pytest.mark.parametrize("value", ["STAT", "=missing-name", "missing-directory="])
def test_parse_separator_spec_rejects_incomplete_values(value: str) -> None:
    with pytest.raises(ValueError, match="NAME=ESTIMATES_DIRECTORY"):
        parse_separator_spec(value)
