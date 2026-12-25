import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from tgpomodoro.config import TimerConfig
from tgpomodoro.engine import HEARTBEAT_SEC, Engine, label
from tgpomodoro.state_file import StateWriter


class FakeClock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t

    def advance(self, sec):
        self.t += sec


class FakeWriter:
    def __init__(self):
        self.snaps = []

    def write(self, snap):
        self.snaps.append(snap)
        return True


def make(cfg=None, writer=None):
    clock = FakeClock()
    holder = {"cfg": cfg or TimerConfig()}
    engine = Engine(config_loader=lambda: holder["cfg"], state_writer=writer, clock=clock)
    events = []
    engine.subscribe(events.append)
    return engine, clock, events, holder


class EngineTest(unittest.TestCase):
    def test_start_dari_idle(self):
        e, _, _, _ = make()
        self.assertEqual(e.snapshot.state, "idle")
        self.assertTrue(e.start())
        s = e.snapshot
        self.assertEqual((s.state, s.remaining_sec, s.round), ("focus", 1500, 1))
        self.assertFalse(e.start())  # start dua kali tidak berpengaruh

    def test_siklus_penuh_4_putaran_lalu_istirahat_panjang(self):
        e, clock, events, _ = make()
        e.start()
        for r in range(1, 5):
            self.assertEqual((e.snapshot.state, e.snapshot.round), ("focus", r))
            clock.advance(1500)
            s = e.tick()
            if r < 4:
                self.assertEqual((s.state, s.phase, s.remaining_sec, s.round), ("break", "short_break", 300, r))
                clock.advance(300)
                e.tick()
            else:
                self.assertEqual((s.state, s.phase, s.remaining_sec, s.round), ("break", "long_break", 900, 4))
        clock.advance(900)
        s = e.tick()
        self.assertEqual((s.state, s.remaining_sec, s.round), ("focus", 1500, 1))  # kembali ke putaran 1

    def test_event_focus_selesai_lalu_istirahat(self):
        e, clock, events, _ = make()
        e.start()
        clock.advance(1500)
        e.tick()
        self.assertEqual([ev.name for ev in events], ["focus_started", "focus_completed", "short_break_started"])
        self.assertEqual(events[1].focus_minutes, 25)

    def test_jeda_membekukan_hitungan(self):
        e, clock, _, _ = make()
        e.start()
        clock.advance(100)
        self.assertTrue(e.pause())
        self.assertEqual((e.snapshot.state, e.snapshot.remaining_sec), ("paused", 1400))
        clock.advance(1000)
        self.assertEqual(e.tick().remaining_sec, 1400)
        self.assertTrue(e.resume())
        clock.advance(400)
        s = e.tick()
        self.assertEqual((s.state, s.remaining_sec), ("focus", 1000))

    def test_toggle_pause(self):
        e, _, _, _ = make()
        self.assertFalse(e.toggle_pause())  # idle: tidak berpengaruh
        e.start()
        e.toggle_pause()
        self.assertEqual(e.snapshot.state, "paused")
        e.toggle_pause()
        self.assertEqual(e.snapshot.state, "focus")

    def test_stop_tidak_dihitung_selesai(self):
        e, clock, events, _ = make()
        e.start()
        clock.advance(1499)
        e.tick()
        self.assertTrue(e.stop())
        self.assertEqual(e.snapshot.state, "idle")
        self.assertNotIn("focus_completed", [ev.name for ev in events])
        self.assertFalse(e.stop())

    def test_stop_saat_istirahat_dan_mulai_lagi_dari_putaran_1(self):
        e, clock, _, _ = make()
        e.start()
        clock.advance(1500)
        e.tick()
        e.stop()
        e.start()
        self.assertEqual((e.snapshot.state, e.snapshot.round), ("focus", 1))

    def test_config_dibaca_ulang_tiap_sesi(self):
        e, clock, _, holder = make()
        e.start()
        holder["cfg"] = TimerConfig(focus_min=50, short_break_min=10, long_break_min=30, rounds=4)
        clock.advance(1500)
        self.assertEqual(e.tick().remaining_sec, 600)  # istirahat baru: 10 menit
        clock.advance(600)
        self.assertEqual(e.tick().remaining_sec, 3000)  # fokus baru: 50 menit

    def test_jumlah_putaran_dari_config(self):
        e, clock, _, _ = make(TimerConfig(1, 1, 2, 2))
        e.start()
        clock.advance(60); e.tick()   # fokus 1 selesai -> istirahat pendek
        clock.advance(60); e.tick()   # -> fokus 2
        clock.advance(60)
        s = e.tick()                  # fokus 2 selesai -> istirahat panjang
        self.assertEqual((s.phase, s.remaining_sec), ("long_break", 120))

    def test_listener_error_tidak_mematikan_timer(self):
        e, clock, _, _ = make()
        e.subscribe(lambda ev: 1 / 0)
        e.start()
        clock.advance(10)
        self.assertEqual(e.tick().remaining_sec, 1490)

    def test_label(self):
        e, clock, _, _ = make()
        self.assertEqual(label(e.snapshot), "Siap")
        e.start()
        self.assertEqual(label(e.snapshot), "Fokus")
        e.pause()
        self.assertEqual(label(e.snapshot), "Fokus (dijeda)")
        e.resume()
        clock.advance(1500)
        e.tick()
        self.assertEqual(label(e.snapshot), "Istirahat")


class StateWriteTest(unittest.TestCase):
    def test_state_ditulis_saat_perintah_dan_tiap_detik(self):
        w = FakeWriter()
        e, clock, _, _ = make(writer=w)
        e.start()
        self.assertEqual(w.snaps[-1].state, "focus")
        n = len(w.snaps)
        e.tick()  # tidak ada perubahan -> tidak menulis ulang
        self.assertEqual(len(w.snaps), n)
        clock.advance(1)
        e.tick()
        self.assertEqual(w.snaps[-1].remaining_sec, 1499)
        e.pause()
        self.assertEqual(w.snaps[-1].state, "paused")
        e.stop()
        self.assertEqual(w.snaps[-1].state, "idle")

    def test_heartbeat_saat_dijeda(self):
        w = FakeWriter()
        e, clock, _, _ = make(writer=w)
        e.start()
        e.pause()
        n = len(w.snaps)
        clock.advance(HEARTBEAT_SEC + 1)
        e.tick()
        self.assertEqual(len(w.snaps), n + 1)

    def test_file_state_sesuai_kontrak(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "run" / "touchgrass" / "state.json"  # folder dibuat otomatis
            e, _, _, _ = make(writer=StateWriter(path))
            e.start()
            data = json.loads(path.read_text())
            self.assertEqual(set(data), {"state", "remaining_sec", "round", "updated_at"})
            self.assertEqual((data["state"], data["remaining_sec"], data["round"]), ("focus", 1500, 1))
            datetime.fromisoformat(data["updated_at"])
            self.assertFalse(path.with_name("state.json.tmp").exists())

    def test_gagal_menulis_tidak_melempar_error(self):
        with tempfile.TemporaryDirectory() as d:
            blocker = Path(d) / "file_biasa"
            blocker.write_text("x")
            writer = StateWriter(blocker / "state.json")  # parent-nya file, bukan folder
            self.assertFalse(writer.write(make()[0].snapshot))


if __name__ == "__main__":
    unittest.main()
