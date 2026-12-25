import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

MODULE_DIR = Path(__file__).resolve().parent.parent
if str(MODULE_DIR) not in sys.path:
    sys.path.insert(0, str(MODULE_DIR))

import block_page
import blocker


class TestDomainNormalization(unittest.TestCase):
    def test_normalize_domain_cleans_url_and_case(self):
        self.assertEqual(
            blocker.normalize_domain("  HTTPS://Instagram.COM:443/explore?hl=id  "),
            "instagram.com",
        )
        self.assertEqual(blocker.normalize_domain("youtube.com/watch?v=abc"), "youtube.com")

    def test_normalize_domain_rejects_invalid_and_comments(self):
        self.assertIsNone(blocker.normalize_domain(""))
        self.assertIsNone(blocker.normalize_domain("# komentar"))
        self.assertIsNone(blocker.normalize_domain("localhost"))

    def test_expand_domains_pairs_www_only_for_root_domain(self):
        # youtube.com ikut memblokir www.youtube.com, dan www.x.com ikut memblokir x.com
        result = blocker.expand_domains(["youtube.com", "m.youtube.com", "www.x.com"])
        self.assertEqual(
            result,
            ["m.youtube.com", "www.x.com", "www.youtube.com", "x.com", "youtube.com"],
        )

    def test_malformed_entry_is_skipped_and_others_still_blocked(self):
        self.assertIsNone(blocker.normalize_domain("http://[salah"))
        self.assertEqual(
            blocker.expand_domains(["http://[salah", "youtube.com"]),
            ["www.youtube.com", "youtube.com"],
        )


class TestTimerStateRules(unittest.TestCase):
    def test_should_block_when_focus_and_fresh(self):
        now = datetime(2026, 12, 25, 10, 0, 10)
        state = {"state": "focus", "updated_at": "2026-12-25T10:00:05"}
        self.assertTrue(blocker.should_block(state, now=now))

    def test_should_not_block_when_focus_is_stale_over_15s(self):
        now = datetime(2026, 12, 25, 10, 0, 20)
        stale_ts = (now - timedelta(seconds=16)).isoformat(timespec="seconds")
        state = {"state": "focus", "updated_at": stale_ts}
        self.assertFalse(blocker.should_block(state, now=now))

    def test_should_not_block_when_state_is_not_focus(self):
        now = datetime(2026, 12, 25, 10, 0, 10)
        ts = now.isoformat(timespec="seconds")
        for status in ("idle", "paused", "break"):
            with self.subTest(status=status):
                self.assertFalse(blocker.should_block({"state": status, "updated_at": ts}, now=now))

    def test_should_not_block_when_updated_at_missing_or_invalid(self):
        now = datetime(2026, 12, 25, 10, 0, 10)
        self.assertFalse(blocker.should_block({"state": "focus"}, now=now))
        self.assertFalse(blocker.should_block({"state": "focus", "updated_at": "bukan-tanggal"}, now=now))

    def test_should_block_supports_utc_z_timestamp(self):
        now = datetime(2026, 12, 25, 10, 0, 10, tzinfo=timezone.utc)
        state = {"state": "focus", "updated_at": "2026-12-25T10:00:00Z"}
        self.assertTrue(blocker.should_block(state, now=now))


class TestFileOperations(unittest.TestCase):
    def test_missing_or_corrupt_state_defaults_to_idle(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "tidak_ada.json"
            self.assertEqual(blocker.read_timer_state(missing), {"state": "idle"})

            corrupt = Path(tmp) / "rusak.json"
            corrupt.write_text("{json rusak", encoding="utf-8")
            self.assertEqual(blocker.read_timer_state(corrupt), {"state": "idle"})

    def test_load_blocked_sites_reads_valid_config_and_handles_corrupt(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "config.json"
            cfg.write_text(
                json.dumps({"blocklist": {"sites": ["https://instagram.com/reels", "tiktok.com"]}}),
                encoding="utf-8",
            )
            self.assertEqual(
                blocker.load_blocked_sites(cfg),
                ["instagram.com", "tiktok.com", "www.instagram.com", "www.tiktok.com"],
            )

            bad = Path(tmp) / "bad.json"
            bad.write_text("bukan json", encoding="utf-8")
            self.assertEqual(blocker.load_blocked_sites(bad), [])

    def test_write_hosts_enable_idempotent_and_disable_preserves_existing(self):
        with tempfile.TemporaryDirectory() as tmp:
            hosts = Path(tmp) / "hosts.txt"
            hosts.write_text("127.0.0.1 localhost\n", encoding="utf-8")

            domains = ["instagram.com", "www.instagram.com"]
            self.assertTrue(blocker.write_hosts(hosts, True, domains))
            self.assertTrue(blocker.is_block_active(hosts))
            content = hosts.read_text(encoding="utf-8")
            self.assertIn("127.0.0.1 localhost", content)
            self.assertIn(blocker.MARKER_START, content)
            self.assertIn("127.0.0.1 instagram.com", content)
            self.assertIn("::1 www.instagram.com", content)
            self.assertIn(blocker.MARKER_END, content)

            # Dipanggil ulang dengan kondisi sama -> tidak menulis ulang
            self.assertFalse(blocker.write_hosts(hosts, True, domains))

            # Nonaktifkan -> blokir terhapus bersih, entri localhost tetap aman
            self.assertTrue(blocker.write_hosts(hosts, False, []))
            self.assertFalse(blocker.is_block_active(hosts))
            self.assertEqual(hosts.read_text(encoding="utf-8"), "127.0.0.1 localhost\n")
            self.assertFalse(blocker.write_hosts(hosts, False, []))


class TestBlockPage(unittest.TestCase):
    def test_extract_host_cleans_port_and_local_addresses(self):
        self.assertEqual(block_page.extract_host("instagram.com:80"), "instagram.com")
        self.assertEqual(block_page.extract_host("127.0.0.1:8080"), "Situs ini")
        self.assertEqual(block_page.extract_host("localhost"), "Situs ini")

    def test_render_block_page_escapes_html(self):
        template = block_page.load_template()
        rendered = block_page.render_block_page(template, "<script>alert(1)</script>").decode("utf-8")
        self.assertNotIn("<script>alert(1)</script>", rendered)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", rendered)


if __name__ == "__main__":
    unittest.main()
