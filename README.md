# mini_ntp_timestamp

Convert between NTP 64-bit timestamps and Python `datetime` or float seconds.

```python
from datetime import datetime, timezone

from mini_ntp_timestamp import (
    datetime_to_ntp,
    ntp_to_datetime,
    ntp_to_seconds,
    seconds_to_ntp,
)

# A timestamp sampled from a packet.
ntp = 0xE0B1F8C000000000

when = ntp_to_datetime(ntp)
assert when.tzinfo is timezone.utc

back = datetime_to_ntp(when)
assert back == ntp

# Or skip datetime entirely.
seconds = ntp_to_seconds(ntp)
assert seconds_to_ntp(seconds) == ntp
```

## Why this exists

NTP timestamps are not POSIX timestamps. They count seconds from 1900-01-01,
not 1970-01-01, and they pack a 32-bit fraction into the low half of a 64-bit
integer. Code that treats an NTP value as a Unix time is off by 2,208,988,800
seconds, and code that treats the low half as milliseconds is off by a factor of
about 4.3 million.

This library keeps the two layers separate on purpose. The `datetime` functions
round to the nearest microsecond, because `datetime` cannot represent an NTP
tick (about 0.233 nanoseconds). The float functions round to the nearest NTP
tick, because a Python float cannot represent all 64 bits of an NTP value. If
you need exact bit preservation, keep the integer around; the conversions here
are lossy in the direction of the smaller type.

## The awkward edge

An NTP timestamp has no era field. The 32-bit seconds counter wraps roughly
every 136 years, so the same 64-bit value means 1900 in era 0 and 2036 in era 1.
This library always reads the seconds field as era 0, i.e. as an offset from
1900-01-01. That matches the raw wire format and the common case of parsing a
single packet, but it means values produced after 2036 need the caller to add
`2**32` seconds before conversion. The alternative — guessing the era from the
current wall clock — would make conversions non-deterministic, which is worse
for a parsing library.

## API

All names below are exported from `mini_ntp_timestamp`.

- `NTP_EPOCH` — `2208988800`, the seconds between 1900 and 1970.
- `NTP_EPOCH_DATETIME` — `datetime(1900, 1, 1, tzinfo=timezone.utc)`.
- `NTP_FRACTION_SCALE` — `1 << 32`, the number of fractional units per second.
- `ntp_to_datetime(ntp: int) -> datetime` — returns a timezone-aware UTC
  `datetime`, rounded to the nearest microsecond.
- `datetime_to_ntp(dt: datetime) -> int` — naive datetimes are treated as UTC;
  aware datetimes are converted to UTC first. Raises `ValueError` before 1900
  or beyond the 32-bit seconds field.
- `ntp_to_seconds(ntp: int) -> float` — seconds since the NTP epoch.
- `seconds_to_ntp(seconds: int | float) -> int` — rounds to the nearest NTP
  tick. Raises `ValueError` outside `[0, 2**32)` and `TypeError` for other
  types.

All four conversion functions raise `TypeError` when handed the wrong type and
`ValueError` when handed a value outside the representable range. Nothing wraps
silently.
