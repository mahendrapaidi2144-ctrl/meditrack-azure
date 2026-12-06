import pytest

from meditrack_common import is_valid_age, parse_appointment_date


def test_is_valid_age():
    assert is_valid_age(34)
    assert not is_valid_age(-1)
    assert not is_valid_age(200)
    assert not is_valid_age("34")


def test_parse_appointment_date():
    assert parse_appointment_date("2026-12-10").day == 10
    with pytest.raises(ValueError):
        parse_appointment_date("10-12-2026")
