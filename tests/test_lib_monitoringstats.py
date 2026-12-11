import datetime
from datetime import timedelta
from unittest.mock import patch

from dateutil.tz import tzlocal, tzutc

from edumfa.lib.monitoringmodules.base import Monitoring as MonitoringBase
from edumfa.lib.monitoringstats import (
    delete_stats,
    get_last_value,
    get_stats_keys,
    get_values,
    write_stats,
)
from edumfa.models import MonitoringStats, db

from .base import MyTestCase


class TokenModelTestCase(MyTestCase):
    def test_01_write_stats(self):
        key1 = "some_key"
        write_stats(key1, 12)
        write_stats(key1, 13)

        self.assertEqual(MonitoringStats.query.filter_by(stats_key=key1).count(), 2)
        # Assert naive datetime
        self.assertEqual(
            MonitoringStats.query.filter_by(stats_key=key1).first().timestamp.tzinfo,
            None,
        )

        # Now we write a new value, but with the parameter to delete old values
        write_stats(key1, 14, reset_values=True)
        # Since the sqlstats monitoring module handles the db in its own
        # session, we need to refresh the current session in order to retrieve
        # the updated (removed) data
        db.session.commit()
        self.assertEqual(MonitoringStats.query.filter_by(stats_key=key1).count(), 1)

    def test_02_delete_stats(self):
        key1 = "otherkey"
        now = datetime.datetime.now(tzlocal())
        write_stats(key1, 12, timestamp=now - timedelta(days=1))
        write_stats(key1, 13, timestamp=now)
        write_stats(key1, 14, timestamp=now + timedelta(days=1))
        db.session.commit()
        self.assertEqual(MonitoringStats.query.filter_by(stats_key=key1).count(), 3)

        # delete the last two entries
        r = delete_stats(key1, start_timestamp=now - timedelta(minutes=60))

        # check there is only one entry
        db.session.commit()
        self.assertEqual(MonitoringStats.query.filter_by(stats_key=key1).count(), 1)
        self.assertEqual(r, 2)

        # Again write three entries
        write_stats(key1, 13, timestamp=now)
        write_stats(key1, 14, timestamp=now + timedelta(days=1))
        db.session.commit()
        self.assertEqual(MonitoringStats.query.filter_by(stats_key=key1).count(), 3)

        # Delete the first two entries
        r = delete_stats(key1, end_timestamp=now + timedelta(minutes=60))
        db.session.commit()
        self.assertEqual(MonitoringStats.query.filter_by(stats_key=key1).count(), 1)
        self.assertEqual(r, 2)

    def test_03_get_keys(self):
        # delete old entries
        keys = get_stats_keys()
        for k in keys:
            delete_stats(k)

        # write new stats entries
        write_stats("key1", 13)
        write_stats("key1", 13)
        write_stats("key1", 13)
        write_stats("key2", 12)
        write_stats("key3", 12)

        db.session.commit()
        keys = get_stats_keys()
        self.assertEqual(len(keys), 3)
        self.assertTrue("key1" in keys)
        self.assertTrue("key2" in keys)
        self.assertTrue("key3" in keys)

    def test_04_get_values(self):
        # delete old entries
        keys = get_stats_keys()
        for k in keys:
            delete_stats(k)

        ts = datetime.datetime.now(tzlocal())
        write_stats("key1", 1, timestamp=ts - timedelta(minutes=10))
        write_stats("key1", 2, timestamp=ts - timedelta(minutes=9))
        write_stats("key1", 3, timestamp=ts - timedelta(minutes=8))
        write_stats("key1", 4, timestamp=ts - timedelta(minutes=7))
        write_stats("key1", 5, timestamp=ts - timedelta(minutes=6))
        write_stats("key1", 6, timestamp=ts - timedelta(minutes=5))
        write_stats("key1", 7, timestamp=ts - timedelta(minutes=4))
        write_stats("key1", 8, timestamp=ts - timedelta(minutes=3))
        write_stats("key1", 9, timestamp=ts - timedelta(minutes=2))
        write_stats("key1", 10, timestamp=ts - timedelta(minutes=1))

        db.session.commit()
        r = get_values("key1")
        self.assertEqual(len(r), 10)
        # The third entry is a 3
        self.assertEqual(r[2][1], 3)
        # The last value is a 10
        self.assertEqual(r[9][1], 10)

        r = get_values(
            "key1",
            start_timestamp=ts - timedelta(minutes=8),
            end_timestamp=ts - timedelta(minutes=4),
        )
        # We get 3,4,5,6,7
        self.assertEqual([entry[1] for entry in r], [3, 4, 5, 6, 7])
        # Assert it is the correct time, and timezone-aware UTC
        self.assertEqual(r[0][0], ts - timedelta(minutes=8))
        self.assertEqual(r[0][0].tzinfo, tzutc())
        self.assertEqual(r[-1][0], ts - timedelta(minutes=4))

        r = get_values("key1", start_timestamp=ts - timedelta(minutes=8))
        self.assertEqual([entry[1] for entry in r], [3, 4, 5, 6, 7, 8, 9, 10])

        r = get_values("key1", end_timestamp=ts - timedelta(minutes=8))
        self.assertEqual([entry[1] for entry in r], [1, 2, 3])

        # Get the last value of key1
        r = get_last_value("key1")
        self.assertEqual(r, 10)

    def test_05_get_values_with_bounded_sampling(self) -> None:
        delete_stats("sampled-key")
        start = datetime.datetime.now(tzlocal())
        for index in range(100):
            value = 1_000 if index == 50 else index % 5
            write_stats(
                "sampled-key", value, timestamp=start + timedelta(minutes=index)
            )

        values = get_values("sampled-key", max_points=10)

        self.assertLessEqual(len(values), 10)
        self.assertEqual(0, values[0][1])
        self.assertEqual(4, values[-1][1])
        self.assertIn(1_000, [value for _, value in values])

        window_start = start + timedelta(minutes=48)
        window_end = start + timedelta(minutes=52)
        self.assertEqual(
            get_values("sampled-key", window_start, window_end),
            get_values("sampled-key", window_start, window_end, max_points=10),
        )
        sampled = get_values("sampled-key", window_start, window_end, max_points=3)
        self.assertEqual([3, 1_000, 2], [value for _, value in sampled])

    def test_legacy_backend_rejects_unsupported_sampled_reads(self) -> None:
        expected = [(datetime.datetime(2026, 1, 1, tzinfo=tzutc()), 1)]

        class LegacyMonitoring:
            def get_values(
                self,
                stats_key: str,
                start_timestamp: datetime.datetime | None,
                end_timestamp: datetime.datetime | None,
            ) -> list[tuple[datetime.datetime, int]]:
                return expected

        class LegacySubclass(LegacyMonitoring, MonitoringBase):
            pass

        for backend in (LegacyMonitoring(), LegacySubclass()):
            with (
                self.subTest(backend=type(backend).__name__),
                patch(
                    "edumfa.lib.monitoringstats._get_monitoring",
                    return_value=backend,
                ),
            ):
                self.assertEqual(expected, get_values("legacy"))
                with self.assertRaisesRegex(NotImplementedError, "sampled reads"):
                    get_values("legacy", max_points=30)
