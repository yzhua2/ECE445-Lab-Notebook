"""Command-line entry point.

Examples:
    python -m matcher --sim nominal ping
    python -m matcher --port /dev/tty.usbmodem1103 status
    python -m matcher --port /dev/tty.usbmodem1103 scope
    python -m matcher --sim tissue tune --label "tissue 5 ohm"
    python -m matcher --sim nominal demo
    python -m matcher --port /dev/tty.usbmodem1103 meas
"""

import argparse
import csv
import sys
import time
from datetime import datetime
from pathlib import Path

from . import sim
from .datalog import JsonlLog
from .device import Device, SerialTransport, SimTransport
from .protocol import ADC_FULL_SCALE, DeviceError, ProtocolError
from .tuner import Tuner, s11_db

LOG_DIR = Path(__file__).resolve().parent.parent / "logs"


def open_device(args):
    if args.port:
        return Device(SerialTransport(args.port, args.baud))
    return Device(SimTransport(sim.make_board(args.sim, noise=args.noise)))


def fmt(s11):
    return f"S11 = {s11.real:+.4f} {s11.imag:+.4f}j  ({s11_db(s11):6.2f} dB)"


def cmd_ping(dev, args):
    dev.ping()
    print("OK -", dev.version())


def cmd_meas(dev, args):
    if args.freq:
        dev.set_freq(args.freq)
    f, g = dev.measure(args.avg)
    print(f"{f} Hz  {fmt(g)}  bias={dev.get_bias()} mV")


def cmd_sweep(dev, args):
    for f, g in dev.sweep(args.start, args.stop, args.points):
        print(f"{f:>11} Hz  {fmt(g)}")


def cmd_bias(dev, args):
    if args.mv is not None:
        dev.set_bias(args.channel, args.mv)
    print("bias (series, shunt) =", dev.get_bias(), "mV")


def cmd_safe(dev, args):
    dev.safe()
    print("SAFE. bias =", dev.get_bias(), "mV")


def cmd_status(dev, args):
    for key, value in dev.status().items():
        print(f"{key:<7}{value}")


def cmd_reinit(dev, args):
    dev.reinit()
    print("chips re-initialised")


def cmd_scan(dev, args):
    found = dev.scan()
    names = {0x18: "codec TLV320AIC3204", 0x60: "clock Si5351"}
    if not found:
        print("no I2C device answered")
    for addr in found:
        print(f"0x{addr:02x}  {names.get(addr, '?')}")
    for addr, name in names.items():
        if addr not in found:
            print(f"0x{addr:02x}  {name}: MISSING")


CHANNEL_NAMES = ("ch0 reference (IN2)", "ch1 reflect   (IN3)")


def tone_line(t):
    return (f"{CHANNEL_NAMES[t.channel]}: {t.freq_hz:9.2f} Hz   peak {t.peak:7.0f} counts "
            f"({100 * t.peak / ADC_FULL_SCALE:5.1f} % FS)   rms {t.rms:7.1f}   dc {t.dc:7.1f}")


def cmd_adc(dev, args):
    for t in dev.adc():
        print(tone_line(t))


def cmd_wave(dev, args):
    samples = dev.wave(args.count)
    if args.csv:
        with open(args.csv, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["sample", "t_us", "ch0", "ch1"])
            for k, (a, b) in enumerate(samples):
                w.writerow([k, round(k * 1e6 / sim.FS_HZ, 2), a, b])
        print(f"{len(samples)} samples written to {args.csv}")
    else:
        for a, b in samples:
            print(a, b)


def render_scope(tones, samples, width=72, height=15):
    """Text picture of both channels: '*' = ch0, 'o' = ch1, '#' = both."""
    lines = [tone_line(t) for t in tones]
    if not samples:
        return "\n".join(lines)
    full = max(1, max(abs(v) for pair in samples for v in pair))
    grid = [[" "] * width for _ in range(height)]
    mid = height // 2
    for col in range(width):
        grid[mid][col] = "-"
    for col in range(width):
        k = col * len(samples) // width
        for ch, mark in ((0, "*"), (1, "o")):
            row = mid - round(samples[k][ch] / full * (height // 2))
            row = min(height - 1, max(0, row))
            grid[row][col] = "#" if grid[row][col] in "*o#" and grid[row][col] != mark else mark
    span_ms = len(samples) * 1000 / sim.FS_HZ
    lines.append(f"+{full} counts{'':>{width - 10 - len(str(full))}}  * ch0  o ch1")
    lines += ["".join(r) for r in grid]
    lines.append(f"-{full} counts, {span_ms:.1f} ms across")
    return "\n".join(lines)


def cmd_scope(dev, args):
    """Live view for the progress demo. Ctrl-C to stop."""
    try:
        while True:
            screen = render_scope(dev.adc(), dev.wave(args.samples), args.width, args.height)
            if args.once:
                print(screen)
                return
            print("\033[H\033[2J" + screen, flush=True)
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print()


def run_tune(dev, freq, label, log_path):
    log = JsonlLog(log_path)
    try:
        r = Tuner(dev, freq_hz=freq, log=log, label=label).run()
    except (DeviceError, ProtocolError) as e:
        log.error(label, str(e))
        raise
    finally:
        log.close()
    return r


def cmd_tune(dev, args):
    path = args.log or LOG_DIR / f"tune_{datetime.now():%Y%m%d_%H%M%S}.jsonl"
    r = run_tune(dev, args.freq, args.label, path)
    print(f"start : bias=({r.start.series_mv}, {r.start.shunt_mv}) mV  {fmt(r.start.s11)}")
    print(f"final : bias=({r.final.series_mv}, {r.final.shunt_mv}) mV  {fmt(r.final.s11)}")
    print(f"improved {r.improvement_db:.1f} dB with {r.evaluations} measurements "
          f"in {r.elapsed_s:.2f} s ({r.stop_reason})")
    print("log:", path)


def cmd_demo(dev, args):
    """Simulator only: tune every named scenario and print a summary."""
    path = args.log or LOG_DIR / f"demo_{datetime.now():%Y%m%d_%H%M%S}.jsonl"
    print(f"{'scenario':<12}{'start dB':>10}{'final dB':>10}{'gain dB':>9}{'meas':>6}  pass?")
    for name in sim.SCENARIOS:
        d = Device(SimTransport(sim.make_board(name, noise=args.noise)))
        r = run_tune(d, args.freq, name, path)
        ok = r.improvement_db >= 6 or r.final.db <= -10   # proposal success criterion
        print(f"{name:<12}{r.start.db:>10.1f}{r.final.db:>10.1f}{r.improvement_db:>9.1f}"
              f"{r.evaluations:>6}  {'yes' if ok else 'NO'}")
    print("log:", path)


def main(argv=None):
    p = argparse.ArgumentParser(prog="matcher", description="ECE 445 Team 21 adaptive matcher")
    src = p.add_mutually_exclusive_group()
    src.add_argument("--port", help="serial port of the real board")
    src.add_argument("--sim", default="nominal", choices=sorted(sim.SCENARIOS),
                     help="use the simulated board (default)")
    p.add_argument("--baud", type=int, default=115200)
    p.add_argument("--noise", type=float, default=0.002, help="simulator noise on S11")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("ping")
    s = sub.add_parser("meas")
    s.add_argument("--freq", type=int)
    s.add_argument("--avg", type=int, default=4)
    s = sub.add_parser("sweep")
    s.add_argument("start", type=int)
    s.add_argument("stop", type=int)
    s.add_argument("points", type=int)
    s = sub.add_parser("bias")
    s.add_argument("channel", type=int, choices=[0, 1], help="0 = series, 1 = shunt")
    s.add_argument("mv", type=int, nargs="?")
    sub.add_parser("safe")
    sub.add_parser("status", help="chip status: Si5351, PLL lock, codec, I2S data")
    sub.add_parser("reinit", help="re-run chip setup (e.g. RF board powered after the Nucleo)")
    sub.add_parser("scan", help="list I2C devices (expect 0x18 codec, 0x60 Si5351)")
    sub.add_parser("adc", help="frequency and amplitude seen by both codec channels")
    s = sub.add_parser("wave", help="raw codec samples")
    s.add_argument("count", type=int, nargs="?", default=240)
    s.add_argument("--csv", type=Path, help="save to a CSV file instead of printing")
    s = sub.add_parser("scope", help="live text oscilloscope for the demo")
    s.add_argument("--samples", type=int, default=240, help="samples per screen (240 = 5 ms)")
    s.add_argument("--interval", type=float, default=0.3, help="seconds between updates")
    s.add_argument("--width", type=int, default=72)
    s.add_argument("--height", type=int, default=15)
    s.add_argument("--once", action="store_true", help="draw one screen and exit")
    for name in ("tune", "demo"):
        s = sub.add_parser(name)
        s.add_argument("--freq", type=int, default=13_560_000)
        s.add_argument("--label", default="")
        s.add_argument("--log", type=Path)

    args = p.parse_args(argv)
    dev = open_device(args)
    try:
        globals()["cmd_" + args.cmd](dev, args)
    except (DeviceError, ProtocolError) as e:
        print("error:", e, file=sys.stderr)
        return 1
    finally:
        dev.close()
    return 0
