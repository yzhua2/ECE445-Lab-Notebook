import itertools
import tempfile
import unittest
from pathlib import Path

from matcher import cli, sim
from matcher.datalog import JsonlLog, read
from matcher.device import Device, SimTransport
from matcher.protocol import (DeviceError, ProtocolError, parse_point, parse_scan,
                              parse_status, parse_tone)
from matcher.tuner import Tuner


def sim_device(scenario="nominal", noise=0.0, seed=1):
    board = sim.make_board(scenario, noise=noise, seed=seed)
    return Device(SimTransport(board)), board


class ProtocolTests(unittest.TestCase):
    def test_parse_point(self):
        f, g = parse_point("13560000 0.25 -0.5")
        self.assertEqual(f, 13560000)
        self.assertEqual(g, complex(0.25, -0.5))

    def test_parse_point_rejects_garbage(self):
        with self.assertRaises(ProtocolError):
            parse_point("13560000 0.25")

    def test_board_replies_end_with_status(self):
        board = sim.SimBoard()
        for line in ["PING", "VERSION", "LIMITS?", "FREQ 1000000", "FREQ?", "MEAS",
                     "SWEEP 1000000 2000000 3", "BIAS 0 4000", "BIAS?", "SAFE", "NOPE",
                     "STATUS", "REINIT", "SCAN", "ADC", "WAVE 5", "WAVE 0"]:
            reply = board.handle(line)
            self.assertTrue(reply[-1] == "OK" or reply[-1].startswith("ERR"), line)


    def test_parse_demo_replies(self):
        # exact strings the firmware prints (firmware/test/cmd_test.c)
        self.assertEqual(parse_scan("0x18 0x60"), [0x18, 0x60])
        self.assertEqual(parse_scan("NONE"), [])
        st = parse_status("SI5351=OK PLL=LOCKED CODEC=FAIL I2S=NODATA")
        self.assertEqual(st["CODEC"], "FAIL")
        self.assertEqual(st["I2S"], "NODATA")
        t = parse_tone("1 1000.02 8000.0 5656.9 -0.5")
        self.assertEqual(t.channel, 1)
        self.assertAlmostEqual(t.freq_hz, 1000.02)
        self.assertAlmostEqual(t.peak, 8000.0)
        with self.assertRaises(ProtocolError):
            parse_tone("1 1000.02 8000.0")
        with self.assertRaises(ProtocolError):
            parse_status("garbage")


class DeviceTests(unittest.TestCase):
    def test_basic_commands(self):
        dev, _ = sim_device()
        dev.ping()
        self.assertEqual(dev.limits(), (3000, 8000))
        dev.set_freq(10_000_000)
        self.assertEqual(dev.get_freq(), 10_000_000)
        dev.set_bias(0, 4500)
        dev.set_bias(1, 6000)
        self.assertEqual(dev.get_bias(), (4500, 6000))
        dev.safe()
        self.assertEqual(dev.get_bias(), (3000, 3000))

    def test_bias_out_of_range_is_rejected_not_clamped(self):
        dev, _ = sim_device()
        with self.assertRaises(DeviceError) as cm:
            dev.set_bias(0, 9000)
        self.assertEqual(cm.exception.code, "RANGE")
        self.assertEqual(dev.get_bias(), (3000, 3000))

    def test_unknown_command(self):
        dev, _ = sim_device()
        with self.assertRaises(DeviceError) as cm:
            dev.command("FOO")
        self.assertEqual(cm.exception.code, "UNKNOWN")

    def test_sweep_length(self):
        dev, _ = sim_device()
        pts = dev.sweep(13_000_000, 14_000_000, 11)
        self.assertEqual(len(pts), 11)
        self.assertEqual(pts[0][0], 13_000_000)
        self.assertEqual(pts[-1][0], 14_000_000)

    def test_timeout_raises(self):
        class Silent:
            def write_line(self, line): pass
            def read_line(self, timeout_s): return None
            def close(self): pass
        with self.assertRaises(ProtocolError):
            Device(Silent()).ping()


class DemoTests(unittest.TestCase):
    """Progress-demo path: signal in -> codec -> MCU -> PC shows frequency and amplitude."""

    def test_adc_reports_tone_frequency_and_peak(self):
        dev, board = sim_device()
        board.tones = [(1000.0, 8000.0, 0.0), (5000.0, 2000.0, 0.0)]
        ch0, ch1 = dev.adc()
        self.assertAlmostEqual(ch0.freq_hz, 1000.0, delta=0.5)
        self.assertAlmostEqual(ch1.freq_hz, 5000.0, delta=0.5)
        self.assertAlmostEqual(ch0.peak, 8000.0, delta=150)
        self.assertAlmostEqual(ch1.peak, 2000.0, delta=150)

    def test_changing_the_input_changes_the_reading(self):
        dev, board = sim_device()
        board.tones = [(2000.0, 4000.0, 0.0), (2000.0, 4000.0, 0.0)]
        self.assertAlmostEqual(dev.adc()[0].freq_hz, 2000.0, delta=0.5)
        board.tones = [(3000.0, 4000.0, 0.0), (3000.0, 4000.0, 0.0)]
        self.assertAlmostEqual(dev.adc()[0].freq_hz, 3000.0, delta=0.5)

    def test_wave_and_scope(self):
        dev, _ = sim_device()
        samples = dev.wave(100)
        self.assertEqual(len(samples), 100)
        screen = cli.render_scope(dev.adc(), samples, width=40, height=9)
        self.assertIn("Hz", screen)
        self.assertEqual(len(screen.splitlines()), 2 + 1 + 9 + 1)
        with self.assertRaises(DeviceError):
            dev.wave(0)

    def test_status_and_scan(self):
        dev, _ = sim_device()
        self.assertEqual(dev.status()["I2S"], "OK")
        self.assertEqual(dev.scan(), [0x18, 0x60])


class TunerTests(unittest.TestCase):
    def test_meets_proposal_criterion_in_every_scenario(self):
        for name in sim.SCENARIOS:
            dev, _ = sim_device(name, noise=0.002)
            r = Tuner(dev).run()
            self.assertTrue(r.improvement_db >= 6 or r.final.db <= -10, name)
            self.assertEqual(dev.get_bias(), (r.final.series_mv, r.final.shunt_mv))

    def test_found_point_is_close_to_true_optimum(self):
        dev, board = sim_device("nominal")
        r = Tuner(dev).run()
        grid = range(3000, 8001, 50)
        true_best = min(abs(board.link.s11(13.56e6, a, b)) for a, b in itertools.product(grid, grid))
        self.assertLessEqual(abs(r.final.s11), true_best * 1.5 + 1e-3)

    def test_bias_stays_inside_limits(self):
        dev, _ = sim_device("closer")
        r = Tuner(dev).run()
        for p in r.history:
            self.assertTrue(3000 <= p.series_mv <= 8000 and 3000 <= p.shunt_mv <= 8000)

    def test_time_limit_stops_search(self):
        ticks = itertools.count(step=1.0)          # every clock() call = 1 s later
        dev, _ = sim_device()
        r = Tuner(dev, time_limit_s=10, clock=lambda: next(ticks)).run()
        self.assertEqual(r.stop_reason, "time limit")
        self.assertLess(r.evaluations, 20)

    def test_error_returns_board_to_safe(self):
        dev, board = sim_device()
        dev.set_bias(0, 5000)
        original = board._cmd_MEAS
        calls = {"n": 0}

        def flaky(args):
            calls["n"] += 1
            if calls["n"] > 5:
                raise sim._Err("HW", "codec timeout")
            return original(args)

        board._cmd_MEAS = flaky
        with self.assertRaises(DeviceError):
            Tuner(dev).run()
        self.assertEqual(board.bias_mv, [3000, 3000])


class LogTests(unittest.TestCase):
    def test_every_measurement_logged(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "run.jsonl"
            log = JsonlLog(path)
            dev, _ = sim_device()
            r = Tuner(dev, log=log, label="unit test").run()
            log.close()
            rows = read(path)
            self.assertEqual(len(rows), r.evaluations)
            for key in ("timestamp", "label", "series_mv", "shunt_mv", "freq_hz",
                        "s11_re", "s11_im", "s11_db", "status"):
                self.assertIn(key, rows[0])
            self.assertEqual(rows[0]["label"], "unit test")


if __name__ == "__main__":
    unittest.main()
