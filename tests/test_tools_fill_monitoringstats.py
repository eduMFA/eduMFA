import io
import unittest
from unittest.mock import patch

from tools.fill_monitoringstats import main


class FillMonitoringStatsTestCase(unittest.TestCase):
    def test_invalid_batch_size_is_rejected_before_app_creation(self) -> None:
        for batch_size in (0, -1):
            with (
                self.subTest(batch_size=batch_size),
                patch(
                    "sys.argv",
                    [
                        "fill_monitoringstats.py",
                        "fill",
                        "--count",
                        "1",
                        "--batch-size",
                        str(batch_size),
                    ],
                ),
                patch("sys.stderr", new_callable=io.StringIO) as stderr,
                patch("tools.fill_monitoringstats.create_app") as create_app,
                self.assertRaises(SystemExit) as error,
            ):
                main()

            self.assertEqual(2, error.exception.code)
            self.assertIn("--batch-size must be positive", stderr.getvalue())
            create_app.assert_not_called()
