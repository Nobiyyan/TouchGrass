import unittest
from pathlib import Path
from unittest.mock import Mock, call

from run_autostart import start_apps


def make_catalog(programs):
    return {
        program: (
            program,
            Path(f"{program}.desktop")
        )
        for program in programs
    }


class AutostartRunnerTest(unittest.TestCase):

    def test_starts_selected_apps(self):
        raw = {
            "autostart": {
                "apps": ["firefox", "mousepad"]
            }
        }

        catalog = make_catalog(
            ["firefox", "mousepad", "code"]
        )

        launch = Mock(return_value=True)

        result = start_apps(
            raw, catalog, launch, lambda: False
        )

        self.assertEqual(
            result, ["firefox", "mousepad"]
        )

        self.assertEqual(
            launch.call_args_list,
            [
                call(Path("firefox.desktop")),
                call(Path("mousepad.desktop"))
            ]
        )

    def test_maximum_five_apps(self):
        apps = ["a", "b", "c", "d", "e", "f"]

        raw = {"autostart": {"apps": apps}}
        catalog = make_catalog(apps)
        launch = Mock(return_value=True)

        result = start_apps(
            raw, catalog, launch, lambda: False
        )

        self.assertEqual(len(result), 5)
        self.assertEqual(launch.call_count, 5)

    def test_skips_missing_app(self):
        raw = {
            "autostart": {
                "apps": ["missing", "firefox"]
            }
        }

        catalog = make_catalog(["firefox"])
        launch = Mock(return_value=True)

        with self.assertLogs("run_autostart", level="WARNING"):
            result = start_apps(
                raw, catalog, launch, lambda: False
            )

        self.assertEqual(result, ["firefox"])
        launch.assert_called_once()

    def test_does_not_launch_during_exam(self):
        raw = {"autostart": {"apps": ["firefox"]}}
        catalog = make_catalog(["firefox"])
        launch = Mock(return_value=True)

        result = start_apps(
            raw, catalog, launch, lambda: True
        )

        self.assertEqual(result, [])
        launch.assert_not_called()

    def test_continues_after_failure(self):
        raw = {
            "autostart": {
                "apps": ["firefox", "mousepad"]
            }
        }

        catalog = make_catalog(["firefox", "mousepad"])

        launch = Mock(
            side_effect=[OSError("Gagal"), True]
        )

        with self.assertLogs("run_autostart", level="WARNING"):
            result = start_apps(
                raw, catalog, launch, lambda: False
            )

        self.assertEqual(result, ["mousepad"])
        self.assertEqual(launch.call_count, 2)

    def test_empty_autostart(self):
        launch = Mock(return_value=True)

        result = start_apps(
            {},
            make_catalog(["firefox"]),
            launch,
            lambda: False
        )

        self.assertEqual(result, [])
        launch.assert_not_called()


if __name__ == "__main__":
    unittest.main()