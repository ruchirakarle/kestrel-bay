# test_load_data.py: checks that pack_size text is turned into the right
# pounds per case, using the examples from CLAUDE.md.
# Run with:  .\.venv\Scripts\python.exe -m pytest

import pytest

from load_data import parse_pack_size


@pytest.mark.parametrize("text, expected", [
    ("10 lb cs", 10),
    ("4x2.5lb", 10),
    ("5 x 2 lb", 10),
    ("10x2lb", 20),
    ("10/2#", 20),
    ("10#", 10),
    ("5kg", 11.02),
    ("6x2.2lb", 13.2),
    ("16.5 lb block", 16.5),
    ("15 lb case", 15),
])
def test_pack_size_in_pounds(text, expected):
    assert parse_pack_size(text) == expected


@pytest.mark.parametrize("text", ["catch wt", "per lb", None])
def test_sold_by_the_pound_has_no_case_size(text):
    assert parse_pack_size(text) is None
