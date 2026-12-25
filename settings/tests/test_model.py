import unittest

from tgsettings.model import (Draft, SettingsError, apply_patch, clean_app, clean_patch, clean_site,
                              current_values, diff)

RAW = {
    "timer": {"focus_min": 25, "short_break_min": 5, "long_break_min": 15, "rounds": 4, "break_screen": True},
    "blocklist": {"apps": ["steam"], "sites": ["youtube.com", "x.com"]},
    "exam": {"allow_apps": ["firefox"], "allow_sites": ["upi.edu"], "duration_min": 60, "supervisor_hash": "RAHASIA"},
    "security": {"emergency_hash": "DARURAT"},
    "autostart": {"max_apps": 5, "apps": []},
}


class CleanSite(unittest.TestCase):
    def test_accepts_domain_and_url(self):
        for text, expected in (("youtube.com", "youtube.com"), (" YouTube.COM. ", "youtube.com"),
                               ("https://www.youtube.com/watch?v=1", "www.youtube.com"),
                               ("youtu.be/abc", "youtu.be"), ("contoh.com:8080", "contoh.com")):
            self.assertEqual(clean_site(text), expected)

    def test_rejects_everything_else(self):
        for text in ("", "   ", None, 5, "youtube", "ada spasi.com", "127.0.0.1", "a..com", "-a.com",
                     "x.com\n0.0.0.0 bank.com", "#x.com", "http://", "a" * 64 + ".com"):
            with self.assertRaises(SettingsError, msg=repr(text)):
                clean_site(text)


class CleanPatch(unittest.TestCase):
    def test_app_names(self):
        self.assertEqual(clean_app(" org.gnome.Mines "), "org.gnome.Mines")
        for bad in ("", "a b", "/usr/bin/x", "../x", "-x", "x;rm", None):
            with self.assertRaises(SettingsError, msg=repr(bad)):
                clean_app(bad)

    def test_timer_limits(self):
        self.assertEqual(clean_patch({"timer": {"focus_min": 1}}), {"timer": {"focus_min": 1}})
        for bad in (0, 181, True, "25", 2.5, None):
            with self.assertRaises(SettingsError, msg=repr(bad)):
                clean_patch({"timer": {"focus_min": bad}})

    def test_forbidden_keys_are_refused(self):
        for patch in ({"security": {"emergency_hash": ""}}, {"exam": {"supervisor_hash": ""}},
                      {"timer": {"lain": 1}}, {"autostart": {"max_apps": 6}}, {"timer": 5}, [], None,
                      {"blocklist": {"sites": "youtube.com"}}):
            with self.assertRaises(SettingsError, msg=repr(patch)):
                clean_patch(patch)

    def test_duplicates_are_dropped(self):
        patch = clean_patch({"blocklist": {"sites": ["x.com", "X.com", "a.com"]}})
        self.assertEqual(patch["blocklist"]["sites"], ["x.com", "a.com"])


class Values(unittest.TestCase):
    def test_broken_config_still_shows_defaults(self):
        for raw in (None, [], {}, {"timer": 5, "blocklist": {"sites": "x"}}, {"timer": {"focus_min": "25"}}):
            values = current_values(raw)
            self.assertEqual(values["timer"]["focus_min"], 25)
            self.assertEqual(values["blocklist"]["sites"], [])
            self.assertIs(values["timer"]["break_screen"], True)

    def test_diff_ignores_order(self):
        old = current_values(RAW)
        new = current_values({**RAW, "blocklist": {"apps": ["steam"], "sites": ["x.com", "youtube.com"]}})
        self.assertEqual(diff(old, new), {})

    def test_apply_keeps_other_keys(self):
        new = apply_patch(RAW, {"timer": {"focus_min": 1}, "exam": {"duration_min": 90}})
        self.assertEqual(new["timer"]["focus_min"], 1)
        self.assertEqual(new["timer"]["rounds"], 4)
        self.assertEqual(new["exam"]["supervisor_hash"], "RAHASIA")
        self.assertEqual(new["security"], RAW["security"])
        self.assertEqual(RAW["timer"]["focus_min"], 25)  # aslinya tidak ikut berubah


class DraftTest(unittest.TestCase):
    def test_edit_and_undo(self):
        draft = Draft(RAW)
        self.assertEqual(draft.patch, {})
        self.assertEqual(draft.add_site("blocklist", "sites", "https://reddit.com/r/x"), "reddit.com")
        self.assertEqual(draft.patch, {"blocklist": {"sites": ["youtube.com", "x.com", "reddit.com"]}})
        draft.set_item("blocklist", "sites", "reddit.com", False)
        self.assertEqual(draft.patch, {})

    def test_uncheck_then_check_is_not_a_change(self):
        draft = Draft({**RAW, "blocklist": {"apps": ["a", "b"], "sites": []}})
        draft.set_item("blocklist", "apps", "a", False)
        draft.set_item("blocklist", "apps", "a", True)
        self.assertEqual(draft.patch, {})

    def test_duplicate_site(self):
        with self.assertRaises(SettingsError):
            Draft(RAW).add_site("blocklist", "sites", "YouTube.com")


if __name__ == "__main__":
    unittest.main()
