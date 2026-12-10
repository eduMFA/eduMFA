import importlib.util
import io
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPT_PATH = (
    Path(__file__).resolve().parent.parent / "tools" / "dev" / "fill_monitoringstats.py"
)


class FillMonitoringStatsTestCase(unittest.TestCase):
    def test_invalid_batch_size_is_rejected_before_app_creation(self) -> None:
        spec = importlib.util.spec_from_file_location(
            "fill_monitoringstats", SCRIPT_PATH
        )
        if spec is None or spec.loader is None:
            self.fail(f"Cannot load {SCRIPT_PATH}")
        script = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(script)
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
                patch.object(script, "create_app") as create_app,
                self.assertRaises(SystemExit) as error,
            ):
                script.main()

            self.assertEqual(2, error.exception.code)
            self.assertIn("--batch-size must be positive", stderr.getvalue())
            create_app.assert_not_called()
