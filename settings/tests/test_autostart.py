import unittest

from tgsettings.model import (
    Draft,
    SettingsError,
    clean_patch,
    apply_patch
)


class AutostartTest(unittest.TestCase):

    def test_accepts_five_apps(self):
        apps = ["firefox", "code", "thunar", "mousepad", "libreoffice"]

        result = clean_patch({
            "autostart": {"apps": apps}
        })

        self.assertEqual(result["autostart"]["apps"], apps)

    def test_rejects_six_apps(self):
        apps = ["a", "b", "c", "d", "e", "f"]

        with self.assertRaises(SettingsError):
            clean_patch({
                "autostart": {"apps": apps}
            })

    def test_removes_duplicates(self):
        result = clean_patch({
            "autostart": {
                "apps": ["firefox", "firefox", "code"]
            }
        })

        self.assertEqual(
            result["autostart"]["apps"],
            ["firefox", "code"]
        )

    def test_cannot_change_max_apps(self):
        with self.assertRaises(SettingsError):
            clean_patch({
                "autostart": {"max_apps": 10}
            })

    def test_preserves_other_config(self):
        raw = {
            "timer": {"focus_min": 25},
            "autostart": {"max_apps": 5, "apps": []}
        }

        result = apply_patch(raw, {
            "autostart": {"apps": ["firefox"]}
        })

        self.assertEqual(result["timer"], raw["timer"])
        self.assertEqual(result["autostart"]["max_apps"], 5)
        self.assertEqual(result["autostart"]["apps"], ["firefox"])
        self.assertEqual(raw["autostart"]["apps"], [])

    def test_draft_limit(self):
        draft = Draft({})

        for app in ["a", "b", "c", "d", "e"]:
            draft.set_item("autostart", "apps", app, True)

        with self.assertRaises(SettingsError):
            draft.set_item("autostart", "apps", "f", True)

        self.assertEqual(
            len(draft.values["autostart"]["apps"]), 5
        )

        draft.set_item("autostart", "apps", "a", False)
        draft.set_item("autostart", "apps", "f", True)

        self.assertEqual(
            draft.values["autostart"]["apps"],
            ["b", "c", "d", "e", "f"]
        )


if __name__ == "__main__":
    unittest.main()