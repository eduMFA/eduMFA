import datetime
from unittest.mock import patch

from sqlalchemy.exc import OperationalError

from edumfa.lib.monitoringstats import _get_monitoring, write_stats
from edumfa.lib.token import init_token
from edumfa.lib.tokenclass import AUTH_DATE_FORMAT
from edumfa.lib.user import User
from edumfa.models import db

from .base import MyApiTestCase


class APIMonitoringTestCase(MyApiTestCase):
    def test_chart_requests_report_database_failure(self) -> None:
        for query in (
            {},
            {"stats_key": "auth/success"},
            {"stats_key": "auth/success", "max_points": "3"},
        ):
            with (
                self.subTest(query=query),
                self.app.test_request_context(
                    "/monitoring/",
                    query_string=query,
                    headers={"Authorization": self.at},
                ),
            ):
                monitoring = _get_monitoring()
                failure = OperationalError(
                    None, None, ConnectionError("database offline")
                )
                with patch.object(monitoring.session, "execute", side_effect=failure):
                    response = self.app.full_dispatch_request()

                self.assertEqual(500, response.status_code, response)
                self.assertEqual(
                    "A database error occurred.",
                    response.json["result"]["error"]["message"],
                )

    def test_get_stats_by_query_key_with_slash(self) -> None:
        stats_key = "auth/success"
        start = datetime.datetime(2026, 1, 1, tzinfo=datetime.UTC)
        for index, value in enumerate((1, 10, 1, 2)):
            write_stats(
                stats_key, value, timestamp=start + datetime.timedelta(seconds=index)
            )

        with self.app.test_request_context(
            "/monitoring/",
            query_string={"stats_key": stats_key, "max_points": 3},
            headers={"Authorization": self.at},
        ):
            response = self.app.full_dispatch_request()
            self.assertEqual(200, response.status_code, response)
            values = response.json["result"]["value"]
            self.assertEqual([1, 10, 2], [value for _, value in values])

    def test_01_get_stats(self):
        # create some statistics

        write_stats("key1", 1)
        write_stats("key2", 50)
        write_stats("key1", 2)
        ts = datetime.datetime.now().isoformat()

        write_stats("key2", 60)
        write_stats("key1", 3)
        write_stats("key2", 50)
        write_stats("key1", 4)

        # get available stats keys
        with self.app.test_request_context(
            "/monitoring/", method="GET", headers={"Authorization": self.at}
        ):
            res = self.app.full_dispatch_request()
            self.assertEqual(200, res.status_code, res)
            result = res.json.get("result")
            self.assertIn("key1", result.get("value"), result)
            self.assertIn("key2", result.get("value"), result)

        # check values of key1
        with self.app.test_request_context(
            "/monitoring/key1", method="GET", headers={"Authorization": self.at}
        ):
            res = self.app.full_dispatch_request()
            self.assertTrue(res.status_code == 200, res)
            result = res.json.get("result")
            self.assertEqual(len(result.get("value")), 4)
            self.assertEqual(result.get("value")[0][1], 1)
            self.assertEqual(result.get("value")[1][1], 2)
            self.assertEqual(result.get("value")[2][1], 3)
            self.assertEqual(result.get("value")[3][1], 4)

        # Downsampling preserves the first and last values and respects the limit.
        with self.app.test_request_context(
            "/monitoring/key1",
            data={"max_points": 3},
            method="GET",
            headers={"Authorization": self.at},
        ):
            res = self.app.full_dispatch_request()
            self.assertEqual(200, res.status_code, res)
            values = res.json.get("result").get("value")
            self.assertEqual(3, len(values))
            self.assertEqual(1, values[0][1])
            self.assertEqual(4, values[-1][1])

        for invalid_max_points in ("invalid", 2, 10_001):
            with self.app.test_request_context(
                "/monitoring/key1",
                data={"max_points": invalid_max_points},
                method="GET",
                headers={"Authorization": self.at},
            ):
                res = self.app.full_dispatch_request()
                self.assertEqual(400, res.status_code, res)

        with self.app.test_request_context(
            "/monitoring/key1",
            json={"max_points": 3.5},
            method="GET",
            headers={"Authorization": self.at},
        ):
            res = self.app.full_dispatch_request()
            self.assertEqual(400, res.status_code, res)

        # check values of key1, with a start value in the past
        with self.app.test_request_context(
            "/monitoring/key1",
            data={"start": "2010-01-01 10:00+0200"},
            method="GET",
            headers={"Authorization": self.at},
        ):
            res = self.app.full_dispatch_request()
            self.assertTrue(res.status_code == 200, res)
            result = res.json.get("result")
            self.assertEqual(len(result.get("value")), 4)

        # End value in the past will return no data.
        with self.app.test_request_context(
            "/monitoring/key1",
            data={"end": "2010-01-01"},
            method="GET",
            headers={"Authorization": self.at},
        ):
            res = self.app.full_dispatch_request()
            self.assertTrue(res.status_code == 200, res)
            result = res.json.get("result")
            self.assertEqual(len(result.get("value")), 0)

        # check with start timestamp after the 2nd value.
        # This should return the 3rd and 4th.
        with self.app.test_request_context(
            "/monitoring/key1",
            data={"start": ts},
            method="GET",
            headers={"Authorization": self.at},
        ):
            res = self.app.full_dispatch_request()
            self.assertTrue(res.status_code == 200, res)
            result = res.json.get("result")
            self.assertEqual(len(result.get("value")), 2)
            self.assertEqual(result.get("value")[0][1], 3)
            self.assertEqual(result.get("value")[1][1], 4)

        # check the last value of key1
        with self.app.test_request_context(
            "/monitoring/key1/last", method="GET", headers={"Authorization": self.at}
        ):
            res = self.app.full_dispatch_request()
            self.assertTrue(res.status_code == 200, res)
            result = res.json.get("result")
            self.assertEqual(4, result.get("value"), result)

    def test_02_delete_stats(self):
        ts = datetime.datetime.now()
        write_stats("key2", 60)

        # Now we delete some keys (the three old ones)
        with self.app.test_request_context(
            "/monitoring/key2",
            method="DELETE",
            data={"start": "2010-01-01", "end": ts.strftime(AUTH_DATE_FORMAT)},
            headers={"Authorization": self.at},
        ):
            res = self.app.full_dispatch_request()
            self.assertTrue(res.status_code == 200, res)
            result = res.json.get("result")
            # Number of deleted values
            self.assertEqual(result.get("value"), 3)

        # ..and check if there is only one key left!
        with self.app.test_request_context(
            "/monitoring/key2", method="GET", headers={"Authorization": self.at}
        ):
            res = self.app.full_dispatch_request()
            self.assertTrue(res.status_code == 200, res)
            result = res.json.get("result")
            # Number of remaining values
            self.assertEqual(1, len(result.get("value")), result)

    def test_03_count_users_with_token(self):
        # no assigned tokens
        with self.app.test_request_context(
            "/stats/current/users_with_token",
            method="GET",
            headers={"Authorization": self.at},
        ):
            res = self.app.full_dispatch_request()
            self.assertTrue(res.status_code == 200, res)
            self.assertTrue(b'"status": true' in res.data, res.data)
            self.assertTrue(b'"value": 0' in res.data, res.data)
        # test with an assigned token
        self.setUp_user_realms()
        user_obj = User("cornelius", realm=self.realm1)
        tok = init_token(
            {
                "type": "hotp",
                "otpkey": self.otpkey,
                "serial": "TEST08A_1",
            },
            user=user_obj,
        )
        with self.app.test_request_context(
            "/stats/current/users_with_token",
            method="GET",
            headers={"Authorization": self.at},
        ):
            res = self.app.full_dispatch_request()
            self.assertTrue(res.status_code == 200, res)
            self.assertTrue(b'"status": true' in res.data, res.data)
            self.assertTrue(b'"value": 1' in res.data, res.data)
        # cleanup
        tok.delete_token()
