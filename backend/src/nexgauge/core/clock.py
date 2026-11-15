"""Injectable clock so time-dependent code is deterministic in tests."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Protocol


class Clock(Protocol):
    def now(self) -> datetime: ...


class SystemClock:
    """Returns the current UTC time."""

    def now(self) -> datetime:
        return datetime.now(UTC)


class FixedClock:
    """Returns a fixed UTC time; advanced explicitly in tests."""

    def __init__(self, value: datetime) -> None:
        self._value = value.astimezone(UTC)

    def now(self) -> datetime:
        return self._value

    def advance_to(self, value: datetime) -> None:
        self._value = value.astimezone(UTC)


_default_clock: Clock = SystemClock()


def get_clock() -> Clock:
    return _default_clock


def set_clock(clock: Clock) -> None:
    """Override the process-wide clock (tests only)."""
    global _default_clock
    _default_clock = clock
