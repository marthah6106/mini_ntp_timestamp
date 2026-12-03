import unittest
from datetime import datetime, timedelta, timezone

from mini_ntp_timestamp import (
    NTP_EPOCH,
    NTP_EPOCH_DATETIME,
    NTP_FRACTION_SCALE,
    datetime_to_ntp,
    ntp_to_datetime,
    ntp_to_seconds,
    seconds_to_ntp,
)


class TestConstants(unittest.TestCase):
    def test_epoch_seconds(self):
        self.assertEqual(NTP_EPOCH, 2_208_988_800)

    def test_epoch_datetime(self):
        self.assertEqual(
            NTP_EPOCH_DATETIME,
            datetime(1900, 1, 1, tzinfo=timezone.utc),
        )

    def test_fraction_scale(self):
        self.assertEqual(NTP_FRACTION_SCALE, 1 << 32)


class TestNtpToDatetime(unittest.TestCase):
    def test_epoch(self):
        self.assertEqual(ntp_to_datetime(0), NTP_EPOCH_DATETIME)

    def test_one_second(self):
        self.assertEqual(
            ntp_to_datetime(1 << 32),
            NTP_EPOCH_DATETIME + timedelta(seconds=1),
        )

    def test_half_second(self):
        ntp = 1 << 31
        self.assertEqual(
            ntp_to_datetime(ntp),
            NTP_EPOCH_DATETIME + timedelta(microseconds=500_000),
        )

    def test_rounds_to_nearest_microsecond(self):
        # One NTP tick is about 0.233 ns, far below datetime resolution.
        # The implementation rounds, so the nearest microsecond wins.
        ntp = (1 << 32) + 1
        self.assertEqual(
            ntp_to_datetime(ntp),
            NTP_EPOCH_DATETIME + timedelta(seconds=1),
        )

    def test_rounding_carries_into_seconds(self):
        # 0.9999999 seconds is closer to 1 second than to 0.999999 s.
        fraction = int(0.9999999 * NTP_FRACTION_SCALE)
        ntp = fraction
        self.assertEqual(
            ntp_to_datetime(ntp),
            NTP_EPOCH_DATETIME + timedelta(seconds=1),
        )

    def test_rejects_negative(self):
        with self.assertRaises(ValueError):
            ntp_to_datetime(-1)

    def test_rejects_too_large(self):
        with self.assertRaises(ValueError):
            ntp_to_datetime(1 << 64)

    def test_rejects_non_int(self):
        with self.assertRaises(TypeError):
            ntp_to_datetime(1.0)  # type: ignore[arg-type]


class TestDatetimeToNtp(unittest.TestCase):
    def test_epoch(self):
        self.assertEqual(datetime_to_ntp(NTP_EPOCH_DATETIME), 0)

    def test_one_second(self):
        self.assertEqual(
            datetime_to_ntp(NTP_EPOCH_DATETIME + timedelta(seconds=1)),
            1 << 32,
        )

    def test_half_second(self):
        self.assertEqual(
            datetime_to_ntp(
                NTP_EPOCH_DATETIME + timedelta(microseconds=500_000)
            ),
            1 << 31,
        )

    def test_naive_is_utc(self):
        naive = datetime(1900, 1, 1, 0, 0, 1)
        aware = datetime(1900, 1, 1, 0, 0, 1, tzinfo=timezone.utc)
        self.assertEqual(datetime_to_ntp(naive), datetime_to_ntp(aware))

    def test_non_utc_is_converted(self):
        plus_one = timezone(timedelta(hours=1))
        dt = datetime(1900, 1, 1, 1, 0, 1, tzinfo=plus_one)
        self.assertEqual(datetime_to_ntp(dt), 1 << 32)

    def test_rejects_before_epoch(self):
        with self.assertRaises(ValueError):
            datetime_to_ntp(datetime(1899, 12, 31, tzinfo=timezone.utc))

    def test_rejects_non_datetime(self):
        with self.assertRaises(TypeError):
            datetime_to_ntp(0)  # type: ignore[arg-type]


class TestRoundTrip(unittest.TestCase):
    def test_known_pairs(self):
        pairs = [
            (0, NTP_EPOCH_DATETIME),
            (1 << 32, NTP_EPOCH_DATETIME + timedelta(seconds=1)),
            (1 << 31, NTP_EPOCH_DATETIME + timedelta(microseconds=500_000)),
            (
                (86_400 << 32) | (1 << 31),
                NTP_EPOCH_DATETIME + timedelta(days=1, microseconds=500_000),
            ),
        ]
        for ntp, dt in pairs:
            with self.subTest(ntp=ntp):
                self.assertEqual(ntp_to_datetime(ntp), dt)
                self.assertEqual(datetime_to_ntp(dt), ntp)

    def test_datetime_round_trip(self):
        original = datetime(2024, 1, 2, 3, 4, 5, 678901, tzinfo=timezone.utc)
        self.assertEqual(ntp_to_datetime(datetime_to_ntp(original)), original)


class TestSeconds(unittest.TestCase):
    def test_ntp_to_seconds_epoch(self):
        self.assertEqual(ntp_to_seconds(0), 0.0)

    def test_ntp_to_seconds_half(self):
        self.assertEqual(ntp_to_seconds(1 << 31), 0.5)

    def test_ntp_to_seconds_one(self):
        self.assertEqual(ntp_to_seconds(1 << 32), 1.0)

    def test_seconds_to_ntp_zero(self):
        self.assertEqual(seconds_to_ntp(0), 0)

    def test_seconds_to_ntp_half(self):
        self.assertEqual(seconds_to_ntp(0.5), 1 << 31)

    def test_seconds_to_ntp_one(self):
        self.assertEqual(seconds_to_ntp(1), 1 << 32)

    def test_seconds_round_trip_float(self):
        for value in (0.0, 0.25, 0.5, 0.75, 1.0, 123.456):
            with self.subTest(value=value):
                ntp = seconds_to_ntp(value)
                self.assertAlmostEqual(ntp_to_seconds(ntp), value, places=6)

    def test_seconds_to_ntp_rejects_negative(self):
        with self.assertRaises(ValueError):
            seconds_to_ntp(-0.5)

    def test_seconds_to_ntp_rejects_too_large(self):
        with self.assertRaises(ValueError):
            seconds_to_ntp(1 << 32)

    def test_seconds_to_ntp_rejects_bool(self):
        with self.assertRaises(TypeError):
            seconds_to_ntp(True)  # type: ignore[arg-type]

    def test_seconds_to_ntp_rejects_string(self):
        with self.assertRaises(TypeError):
            seconds_to_ntp("1.0")  # type: ignore[arg-type]

    def test_fraction_rounds_up_to_next_second(self):
        # 0.9999999999 s is within half a tick of the next whole second.
        ntp = seconds_to_ntp(0.9999999999)
        self.assertEqual(ntp, 1 << 32)


if __name__ == "__main__":
    unittest.main()
