"""CompressedJSON: test-case input/expected stored as tagged, optionally zlib-compressed bytes."""
import pytest

from app.db.base import COMPRESS_MIN_BYTES, decode_json, encode_json


@pytest.mark.parametrize("value", [None, 0, -7, 2.5, True, "", "héllo", [], [1, [2, [3]]],
                                   {"a": None, "b": [1.5, "x"]}, list(range(5000))])
def test_round_trip(value):
    assert decode_json(encode_json(value)) == value


def test_small_values_stay_plain_and_big_ones_shrink():
    assert encode_json(5)[:1] == b"j"  # zlib's header would make tiny values bigger
    big = list(range(5000))
    blob = encode_json(big)
    assert blob[:1] == b"z" and len(blob) < len(str(big)) // 2
    assert len(encode_json("x" * COMPRESS_MIN_BYTES)) < COMPRESS_MIN_BYTES


@pytest.mark.parametrize("legacy, value", [("[1, 2]", [1, 2]), ('"s"', "s"), ("null", None), (7, 7), (2.5, 2.5)])
def test_reads_rows_written_by_the_old_json_column(legacy, value):
    assert decode_json(legacy) == value
