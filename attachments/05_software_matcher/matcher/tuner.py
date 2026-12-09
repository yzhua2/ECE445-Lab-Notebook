"""Automatic matching: find the two varactor bias voltages that give the lowest S11.

Method (from the proposal): a coarse grid over the whole safe range, then a
finer local search around the best grid point.
"""

import math
import time
from dataclasses import dataclass, field

from .protocol import SERIES, SHUNT


def s11_db(s11):
    """|S11| in dB. Lower (more negative) = better match."""
    return 20 * math.log10(max(abs(s11), 1e-12))


@dataclass
class Point:
    series_mv: int
    shunt_mv: int
    freq_hz: int
    s11: complex
    stage: str

    @property
    def db(self):
        return s11_db(self.s11)


@dataclass
class TuneResult:
    start: Point
    best: Point
    final: Point
    evaluations: int
    elapsed_s: float
    stop_reason: str
    history: list = field(default_factory=list)

    @property
    def improvement_db(self):
        return self.start.db - self.final.db


class Tuner:
    def __init__(
        self,
        device,
        freq_hz=13_560_000,
        coarse_points=7,       # grid is coarse_points x coarse_points
        min_step_mv=25,        # stop the fine search when the step gets this small
        avg=4,                 # averages per measurement
        time_limit_s=60.0,     # proposal: one tuning cycle within 60 s
        log=None,              # callable(Point, label) for every measurement
        label="",
        clock=time.monotonic,
    ):
        self.device = device
        self.freq_hz = int(freq_hz)
        self.coarse_points = coarse_points
        self.min_step_mv = min_step_mv
        self.avg = avg
        self.time_limit_s = time_limit_s
        self.log = log
        self.label = label
        self.clock = clock

    def run(self):
        dev = self.device
        t0 = self.clock()
        try:
            vmin, vmax = dev.limits()
            dev.set_freq(self.freq_hz)
            cache = {}
            history = []
            current = list(dev.get_bias())

            def measure(series_mv, shunt_mv, stage):
                if current[SERIES] != series_mv:
                    dev.set_bias(SERIES, series_mv)
                    current[SERIES] = series_mv
                if current[SHUNT] != shunt_mv:
                    dev.set_bias(SHUNT, shunt_mv)
                    current[SHUNT] = shunt_mv
                freq, s11 = dev.measure(self.avg)
                p = Point(series_mv, shunt_mv, freq, s11, stage)
                history.append(p)
                if self.log:
                    self.log(p, self.label)
                return p

            def evaluate(series_mv, shunt_mv, stage):
                key = (_clamp(series_mv, vmin, vmax), _clamp(shunt_mv, vmin, vmax))
                if key not in cache:
                    if self.clock() - t0 > self.time_limit_s:
                        raise _TimeUp
                    cache[key] = measure(*key, stage)
                return cache[key]

            start = measure(current[SERIES], current[SHUNT], "start")
            best = start
            stop_reason = "converged"
            try:
                # 1) coarse grid
                grid = _linspace(vmin, vmax, self.coarse_points)
                for vs in grid:
                    for vp in grid:
                        p = evaluate(vs, vp, "coarse")
                        if p.db < best.db:
                            best = p
                # 2) fine pattern search around the best point
                step = (vmax - vmin) / (self.coarse_points - 1) / 2
                while step >= self.min_step_mv:
                    moved = False
                    for ds, dp in _NEIGHBOURS:
                        p = evaluate(best.series_mv + ds * step, best.shunt_mv + dp * step, "fine")
                        if p.db < best.db:
                            best, moved = p, True
                    if not moved:
                        step /= 2
            except _TimeUp:
                stop_reason = "time limit"

            # leave the board at the best setting and confirm it
            final = measure(best.series_mv, best.shunt_mv, "final")
            return TuneResult(start, best, final, len(history), self.clock() - t0,
                              stop_reason, history)
        except Exception:
            try:
                dev.safe()
            except Exception:
                pass
            raise


_NEIGHBOURS = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)]


class _TimeUp(Exception):
    pass


def _clamp(mv, lo, hi):
    return int(round(min(max(mv, lo), hi)))


def _linspace(lo, hi, n):
    return [round(lo + i * (hi - lo) / (n - 1)) for i in range(n)]
