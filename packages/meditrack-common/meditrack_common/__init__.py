"""Shared helpers used by MediTrack services."""
from datetime import date

__all__ = ["is_valid_age", "parse_appointment_date"]


def is_valid_age(age) -> bool:
    """True for whole-number ages from 0 to 130."""
    return isinstance(age, int) and not isinstance(age, bool) and 0 <= age <= 130


def parse_appointment_date(value: str) -> date:
    """Parse YYYY-MM-DD; raises ValueError for anything else."""
    return date.fromisoformat(value.strip())
