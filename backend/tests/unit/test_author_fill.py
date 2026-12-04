"""The `fill` authoring tool: computes test `expected` values from the brute force.

Uses a real, already-validated problem file as the fixture. Its expected values were
checked by `validate`, so "strip them, refill, compare" is a precise round-trip test.
"""
import re
from pathlib import Path

import pytest

from app.content.author import fill_file

pytestmark = pytest.mark.sandbox

SOURCE = Path(__file__).resolve().parents[3] / "content" / "problems" / "0032-contains-duplicate.yaml"
EXPECTED_LINE = re.compile(r"^\s+expected: .*\n", re.M)


@pytest.fixture
def stripped(tmp_path: Path) -> tuple[Path, str]:
    original = SOURCE.read_text(encoding="utf-8")
    path = tmp_path / SOURCE.name
    path.write_text(EXPECTED_LINE.sub("", original), encoding="utf-8")
    return path, original


def test_fill_restores_the_validated_expected_values(stripped):
    path, original = stripped
    res = fill_file(path, mode="local")
    assert res.errors == []
    assert res.filled == len(EXPECTED_LINE.findall(original))
    assert path.read_text(encoding="utf-8") == original


def test_fill_is_a_no_op_when_nothing_is_missing(tmp_path):
    path = tmp_path / SOURCE.name
    path.write_text(SOURCE.read_text(encoding="utf-8"), encoding="utf-8")
    res = fill_file(path, mode="local")
    assert (res.filled, res.errors) == (0, [])


def test_wrong_reference_is_reported_and_file_left_untouched(stripped):
    path, _ = stripped
    broken = path.read_text(encoding="utf-8").replace(
        "            seen = set()\n", "            return False\n            seen = set()\n", 1)
    path.write_text(broken, encoding="utf-8")
    res = fill_file(path, mode="local")
    assert res.filled == 0
    assert any("reference disagrees" in e for e in res.errors)
    assert path.read_text(encoding="utf-8") == broken


def test_brute_force_is_required(stripped):
    path, _ = stripped
    text = path.read_text(encoding="utf-8")
    start, end = text.index("brute_force:"), text.index("generator:")
    path.write_text(text[:start] + text[end:], encoding="utf-8")
    res = fill_file(path, mode="local")
    assert res.filled == 0
    assert any("brute_force" in e for e in res.errors)
