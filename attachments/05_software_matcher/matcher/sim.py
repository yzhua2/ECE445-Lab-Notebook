"""Fake board for testing the PC software without hardware.

SimBoard answers the same text commands as the real firmware (PROTOCOL.md).
Its S11 comes from a simple circuit model of the coil link and the
varactor matching network, so the tuning algorithm sees a realistic
"landscape". The numbers are illustrative, not a prediction of the real
coils: re-fit them once the real coils have been measured.

Circuit (source on the left):

    50 ohm ──┬── C_series ── TX coil ~~ (coupling k) ~~ RX coil + load
             │
          C_shunt
             │
            GND
"""

import math
import random

from . import protocol

FIRMWARE_VERSION = "ece445-matcher-sim 0.2"

# Reasonable SWEEP point limits, matching PROTOCOL.md.
MIN_POINTS = 2
MAX_POINTS = 201
MAX_AVG = 64
FREQ_MIN_HZ = 500_000          # same limits as the firmware (board.h)
FREQ_MAX_HZ = 100_000_000

# Codec capture, same as the firmware: 1920 frames at 48 kHz.
FS_HZ = 48_000
CAPTURE_N = 1920
WAVE_DEFAULT = 240


def varactor_pf(bias_v):
    """One MAVR-000404-0287FT diode: 18 pF at 4 V, hyperabrupt-like curve."""
    return 18.0 * ((1 + 4 / 0.7) / (1 + bias_v / 0.7)) ** 1.1


class CoilLink:
    """Physical model. All parameters can be changed to mimic a test condition."""

    def __init__(
        self,
        coupling_k=0.12,        # changes with coil distance / angle / sideways offset
        tissue_ohm=0.0,          # extra loss near the RX coil (tissue-like material)
        tx_l_h=1.0e-6,
        tx_r_ohm=0.5,
        rx_l_h=0.5e-6,
        rx_r_ohm=0.3,
        rx_load_ohm=10.0,
        rx_tuned_hz=13.56e6,
        series_fixed_pf=10.0,
        shunt_fixed_pf=360.0,
        varactors_per_channel=16,
    ):
        self.coupling_k = coupling_k
        self.tissue_ohm = tissue_ohm
        self.tx_l_h = tx_l_h
        self.tx_r_ohm = tx_r_ohm
        self.rx_l_h = rx_l_h
        self.rx_r_ohm = rx_r_ohm
        self.rx_load_ohm = rx_load_ohm
        self.rx_c_f = 1 / ((2 * math.pi * rx_tuned_hz) ** 2 * rx_l_h)
        self.series_fixed_pf = series_fixed_pf
        self.shunt_fixed_pf = shunt_fixed_pf
        self.varactors_per_channel = varactors_per_channel

    def channel_pf(self, channel, bias_mv):
        fixed = self.series_fixed_pf if channel == protocol.SERIES else self.shunt_fixed_pf
        return fixed + self.varactors_per_channel * varactor_pf(bias_mv / 1000)

    def s11(self, freq_hz, series_mv, shunt_mv, z0=50.0):
        w = 2 * math.pi * freq_hz
        m = self.coupling_k * math.sqrt(self.tx_l_h * self.rx_l_h)
        z_rx = (self.rx_r_ohm + self.tissue_ohm + self.rx_load_ohm
                + 1j * w * self.rx_l_h + 1 / (1j * w * self.rx_c_f))
        z_coil = self.tx_r_ohm + 1j * w * self.tx_l_h + (w * m) ** 2 / z_rx
        c_s = self.channel_pf(protocol.SERIES, series_mv) * 1e-12
        c_p = self.channel_pf(protocol.SHUNT, shunt_mv) * 1e-12
        z_branch = 1 / (1j * w * c_s) + z_coil
        z_shunt = 1 / (1j * w * c_p)
        z_in = z_shunt * z_branch / (z_shunt + z_branch)
        return (z_in - z0) / (z_in + z0)


class SimBoard:
    """Answers protocol commands like the real firmware would."""

    def __init__(self, link=None, limits_mv=(3000, 8000), noise=0.0, seed=None):
        self.link = link or CoilLink()
        self.min_mv, self.max_mv = limits_mv
        self.noise = noise                      # std-dev added to re/im of each reading
        self._rng = random.Random(seed)
        self.freq_hz = 13_560_000
        self.bias_mv = [self.min_mv, self.min_mv]   # power-up = SAFE
        self.measurements = 0                   # counts MEAS + SWEEP points
        # What the fake codec "hears" for ADC / WAVE (like a signal generator
        # feeding the empty mixer pads): (freq Hz, peak counts, phase rad) per channel.
        self.tones = [(1000.0, 8000.0, 0.0), (1000.0, 4000.0, math.pi / 6)]
        self.adc_noise = 20.0                   # counts, std-dev

    def _reading(self, freq_hz, avg=1):
        self.measurements += 1
        g = self.link.s11(freq_hz, *self.bias_mv)
        if self.noise:
            n = self.noise / math.sqrt(avg)
            g += complex(self._rng.gauss(0, n), self._rng.gauss(0, n))
        return g

    def handle(self, line):
        """Return the reply lines for one command line."""
        parts = line.strip().split()
        if not parts:
            return ["ERR SYNTAX empty command"]
        cmd, args = parts[0].upper(), parts[1:]
        try:
            handler = getattr(self, "_cmd_" + cmd.replace("?", "_Q"), None)
            if handler is None:
                return [f"ERR UNKNOWN {parts[0]}"]
            return handler(args) + ["OK"]
        except _Err as e:
            return [f"ERR {e.code} {e.msg}".rstrip()]

    # ----- commands -----
    def _cmd_PING(self, args):
        _nargs(args, 0)
        return []

    def _cmd_VERSION(self, args):
        _nargs(args, 0)
        return [FIRMWARE_VERSION]

    def _cmd_LIMITS_Q(self, args):
        _nargs(args, 0)
        return [f"{self.min_mv} {self.max_mv}"]

    def _cmd_FREQ(self, args):
        _nargs(args, 1)
        f = _int(args[0])
        _range(FREQ_MIN_HZ <= f <= FREQ_MAX_HZ, f"freq {f} Hz")
        self.freq_hz = f
        return []

    def _cmd_FREQ_Q(self, args):
        _nargs(args, 0)
        return [str(self.freq_hz)]

    def _cmd_MEAS(self, args):
        if len(args) > 1:
            raise _Err("SYNTAX", "MEAS [avg]")
        avg = _int(args[0]) if args else 1
        _range(1 <= avg <= MAX_AVG, f"avg {avg}")
        return [protocol.format_point(self.freq_hz, self._reading(self.freq_hz, avg))]

    def _cmd_SWEEP(self, args):
        _nargs(args, 3)
        start, stop, points = (_int(a) for a in args)
        _range(FREQ_MIN_HZ <= start <= stop <= FREQ_MAX_HZ, "freq range")
        _range(MIN_POINTS <= points <= MAX_POINTS, f"points {points}")
        step = (stop - start) / (points - 1)
        out = []
        for i in range(points):
            f = round(start + i * step)
            out.append(protocol.format_point(f, self._reading(f)))
        return out

    def _cmd_BIAS(self, args):
        _nargs(args, 2)
        ch, mv = _int(args[0]), _int(args[1])
        if ch not in (protocol.SERIES, protocol.SHUNT):
            raise _Err("RANGE", f"channel {ch}")
        _range(self.min_mv <= mv <= self.max_mv, f"bias {mv} mV")
        self.bias_mv[ch] = mv
        return []

    def _cmd_BIAS_Q(self, args):
        _nargs(args, 0)
        return [f"{self.bias_mv[0]} {self.bias_mv[1]}"]

    def _cmd_SAFE(self, args):
        _nargs(args, 0)
        self.bias_mv = [self.min_mv, self.min_mv]
        return []

    # ----- bring-up / demo commands -----
    def _cmd_STATUS(self, args):
        _nargs(args, 0)
        return ["SI5351=OK PLL=LOCKED CODEC=OK I2S=OK"]

    def _cmd_REINIT(self, args):
        _nargs(args, 0)
        return []

    def _cmd_SCAN(self, args):
        _nargs(args, 0)
        return ["0x18 0x60"]

    def _capture(self, n=CAPTURE_N):
        chans = []
        for f, amp, ph in self.tones:
            chans.append([max(-32768, min(32767, round(
                amp * math.cos(2 * math.pi * f * k / FS_HZ + ph)
                + self._rng.gauss(0, self.adc_noise)))) for k in range(n)])
        return chans

    def _cmd_ADC(self, args):
        _nargs(args, 0)
        out = []
        for ch, x in enumerate(self._capture()):
            dc = sum(x) / len(x)
            rms = math.sqrt(sum((v - dc) ** 2 for v in x) / len(x))
            peak = (max(x) - min(x)) / 2
            out.append(f"{ch} {_zero_cross_freq(x, dc, peak):.2f} {peak:.1f} {rms:.1f} {dc:.1f}")
        return out

    def _cmd_WAVE(self, args):
        if len(args) > 1:
            raise _Err("SYNTAX", "WAVE [count]")
        n = _int(args[0]) if args else WAVE_DEFAULT
        _range(1 <= n <= CAPTURE_N, "count")
        left, right = self._capture()
        return [f"{left[k]} {right[k]}" for k in range(n)]


def _zero_cross_freq(x, dc, peak):
    """Same estimator as firmware dsp_stats(): rising crossings with hysteresis."""
    h = max(peak * 0.25, 8.0)
    armed, times = False, []
    prev = x[0] - dc
    for k in range(1, len(x)):
        v = x[k] - dc
        if v < -h:
            armed = True
        if armed and prev < 0 <= v:
            times.append(k - 1 + (-prev) / (v - prev))
            armed = False
        prev = v
    if len(times) < 2:
        return 0.0
    return (len(times) - 1) * FS_HZ / (times[-1] - times[0])


class _Err(Exception):
    def __init__(self, code, msg=""):
        self.code, self.msg = code, msg


def _nargs(args, n):
    if len(args) != n:
        raise _Err("SYNTAX", f"expected {n} argument(s)")


def _int(text):
    try:
        return int(text)
    except ValueError:
        raise _Err("SYNTAX", f"not an integer: {text}")


def _range(ok, what):
    if not ok:
        raise _Err("RANGE", what)


# Named test conditions, roughly matching the proposal's test plan.
SCENARIOS = {
    "nominal": dict(coupling_k=0.12, tissue_ohm=0.0),
    "closer": dict(coupling_k=0.18, tissue_ohm=0.0),
    "farther": dict(coupling_k=0.08, tissue_ohm=0.0),
    "tissue": dict(coupling_k=0.12, tissue_ohm=5.0),
    "far_tissue": dict(coupling_k=0.08, tissue_ohm=2.0),
}


def make_board(scenario="nominal", noise=0.002, seed=None):
    return SimBoard(CoilLink(**SCENARIOS[scenario]), noise=noise, seed=seed)
