"""Convert between NTP 64-bit timestamps and Python datetimes or float seconds.

Public API:
    NTP_EPOCH
    NTP_EPOCH_DATETIME
    NTP_FRACTION_SCALE
    ntp_to_datetime
    datetime_to_ntp
    ntp_to_seconds
    seconds_to_ntp
"""

from .core import (
    NTP_EPOCH,
    NTP_EPOCH_DATETIME,
    NTP_FRACTION_SCALE,
    datetime_to_ntp,
    ntp_to_datetime,
    ntp_to_seconds,
    seconds_to_ntp,
)

__all__ = [
    "NTP_EPOCH",
    "NTP_EPOCH_DATETIME",
    "NTP_FRACTION_SCALE",
    "datetime_to_ntp",
    "ntp_to_datetime",
    "ntp_to_seconds",
    "seconds_to_ntp",
]
