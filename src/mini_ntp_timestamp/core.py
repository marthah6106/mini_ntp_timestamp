"""Core conversions for NTP 64-bit timestamps.

An NTP timestamp is a 64-bit fixed-point number: the high 32 bits are
seconds since 1900-01-01T00:00:00Z, and the low 32 bits are the fraction
of a second, where 2**32 represents one full second.

This module intentionally exposes two layers:

* ``ntp_to_datetime`` / ``datetime_to_ntp`` work with ``datetime`` objects.
  They are the convenient API for calendar arithmetic.
* ``ntp_to_seconds`` / ``seconds_to_ntp`` work with plain floats.  They are
  useful when the caller already has a monotonic or POSIX-style number and
  does not want to allocate a ``datetime``.

The trade-off is deliberate: the float layer cannot represent every one of
the 2**64 possible NTP values exactly, so it rounds to the nearest float.
The integer layer is exact for the seconds field and keeps the fraction as
an integer until the final conversion.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Union

#: Seconds between 1900-01-01 and 1970-01-01, the NTP era offset.
NTP_EPOCH = 2_208_988_800

#: The NTP epoch as a timezone-aware ``datetime``.
NTP_EPOCH_DATETIME = datetime(1900, 1, 1, tzinfo=timezone.utc)

#: Number of fractional units in one second (2**32).
NTP_FRACTION_SCALE = 1 << 32

Number = Union[int, float]


def _check_ntp(ntp: int) -> None:
    """Validate that *ntp* fits in an unsigned 64-bit integer."""
    if not isinstance(ntp, int):
        raise TypeError("NTP timestamp must be an int")
    if ntp < 0 or ntp >= (1 << 64):
        raise ValueError("NTP timestamp must fit in an unsigned 64-bit integer")


def _split_ntp(ntp: int) -> tuple[int, int]:
    """Return ``(seconds, fraction)`` from a 64-bit NTP timestamp."""
    _check_ntp(ntp)
    return ntp >> 32, ntp & 0xFFFFFFFF


def _join_ntp(seconds: int, fraction: int) -> int:
    """Combine *seconds* and *fraction* into a 64-bit NTP timestamp."""
    if not isinstance(seconds, int) or not isinstance(fraction, int):
        raise TypeError("seconds and fraction must be ints")
    if seconds < 0 or seconds >= (1 << 32):
        raise ValueError("seconds must fit in an unsigned 32-bit integer")
    if fraction < 0 or fraction >= NTP_FRACTION_SCALE:
        raise ValueError("fraction must be in [0, 2**32)")
    return (seconds << 32) | fraction


def ntp_to_datetime(ntp: int) -> datetime:
    """Convert a 64-bit NTP timestamp to a timezone-aware UTC ``datetime``.

    The fraction is rounded to the nearest microsecond, because
    ``datetime`` has microsecond resolution and truncation would bias
    every conversion downward.
    """
    seconds, fraction = _split_ntp(ntp)
    micros = (fraction * 1_000_000 + (NTP_FRACTION_SCALE // 2)) // NTP_FRACTION_SCALE
    # Rounding may push micros to exactly 1_000_000; carry it into seconds.
    extra_seconds, micros = divmod(micros, 1_000_000)
    return NTP_EPOCH_DATETIME + timedelta(
        seconds=seconds + extra_seconds, microseconds=micros
    )


def datetime_to_ntp(dt: datetime) -> int:
    """Convert a ``datetime`` to a 64-bit NTP timestamp.

    Naive datetimes are interpreted as UTC.  The result is rounded to the
    nearest representable NTP fraction, so round-tripping through
    microsecond-resolution datetimes is stable to within one NTP tick.
    """
    if not isinstance(dt, datetime):
        raise TypeError("expected a datetime")
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)

    delta = dt - NTP_EPOCH_DATETIME
    total_micros = (
        delta.days * 86_400_000_000
        + delta.seconds * 1_000_000
        + delta.microseconds
    )
    if total_micros < 0:
        raise ValueError("datetime is before the NTP epoch (1900-01-01)")

    seconds, micros = divmod(total_micros, 1_000_000)
    if seconds >= (1 << 32):
        raise ValueError("datetime is beyond the 32-bit NTP seconds field")

    # Round to nearest fraction unit.  Integer arithmetic avoids float drift.
    fraction = (micros * NTP_FRACTION_SCALE + 500_000) // 1_000_000
    if fraction == NTP_FRACTION_SCALE:
        fraction = 0
        seconds += 1
        if seconds >= (1 << 32):
            raise ValueError("datetime is beyond the 32-bit NTP seconds field")
    return _join_ntp(seconds, fraction)


def ntp_to_seconds(ntp: int) -> float:
    """Convert a 64-bit NTP timestamp to seconds since the NTP epoch.

    The result is a float; values larger than 2**53 seconds lose integer
    precision, which is far beyond any practical NTP range.
    """
    seconds, fraction = _split_ntp(ntp)
    return seconds + fraction / NTP_FRACTION_SCALE


def seconds_to_ntp(seconds: Number) -> int:
    """Convert seconds since the NTP epoch to a 64-bit NTP timestamp.

    Accepts ``int`` or ``float``.  Floats are rounded to the nearest NTP
    tick.  Values outside ``[0, 2**32)`` seconds are rejected rather than
    silently wrapping.
    """
    if isinstance(seconds, bool) or not isinstance(seconds, (int, float)):
        raise TypeError("seconds must be an int or float")
    if seconds < 0:
        raise ValueError("seconds must be non-negative")
    if seconds >= (1 << 32):
        raise ValueError("seconds must be less than 2**32")

    whole = int(seconds)
    frac = seconds - whole
    fraction = int(frac * NTP_FRACTION_SCALE + 0.5)
    if fraction >= NTP_FRACTION_SCALE:
        fraction = 0
        whole += 1
    if whole >= (1 << 32):
        raise ValueError("seconds must be less than 2**32")
    return _join_ntp(whole, fraction)
