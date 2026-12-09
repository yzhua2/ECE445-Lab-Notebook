"""Talk to the board (real or simulated) using the text protocol."""

import time

from . import protocol
from .protocol import ProtocolError

DEFAULT_TIMEOUT_S = 2.0
CAPTURE_TIME_S = 0.05            # one codec capture = 40 ms on the firmware
SWEEP_TIME_PER_POINT_S = 0.1     # 10 ms settle + one capture + reply
WAVE_TIME_PER_LINE_S = 0.002     # ~14 bytes per line at 115200 baud


class SerialTransport:
    """Real board over USB serial. Needs `pip install pyserial`."""

    def __init__(self, port, baudrate=115200):
        import serial  # imported here so the simulator works without pyserial

        self._ser = serial.Serial(port, baudrate=baudrate, timeout=0.05)
        self._buf = b""

    def write_line(self, line):
        self._ser.write((line + "\n").encode("ascii"))

    def read_line(self, timeout_s):
        deadline = time.monotonic() + timeout_s
        while b"\n" not in self._buf:
            if time.monotonic() > deadline:
                return None
            self._buf += self._ser.read(256)
        raw, self._buf = self._buf.split(b"\n", 1)
        return raw.decode("ascii", errors="replace").strip("\r")

    def close(self):
        self._ser.close()


class SimTransport:
    """Simulated board running in the same process (see sim.py)."""

    def __init__(self, board):
        self.board = board
        self._pending = []

    def write_line(self, line):
        self._pending.extend(self.board.handle(line))

    def read_line(self, timeout_s):
        return self._pending.pop(0) if self._pending else None

    def close(self):
        pass


class Device:
    """High-level commands. Every method raises DeviceError on ERR and
    ProtocolError on timeout or an unreadable reply."""

    def __init__(self, transport):
        self.transport = transport

    def command(self, line, timeout_s=DEFAULT_TIMEOUT_S):
        """Send one command; return its data lines (final OK line removed)."""
        self.transport.write_line(line)
        data = []
        while True:
            reply = self.transport.read_line(timeout_s)
            if reply is None:
                raise ProtocolError(f"timeout waiting for reply to {line!r}")
            if not reply.strip():
                continue
            if protocol.is_final(reply):
                protocol.check_final(reply)
                return data
            data.append(reply)

    def _one_line(self, line):
        data = self.command(line)
        if len(data) != 1:
            raise ProtocolError(f"{line!r} should return 1 data line, got {len(data)}")
        return data[0]

    def ping(self):
        self.command("PING")

    def version(self):
        return self._one_line("VERSION")

    def limits(self):
        """(min_mV, max_mV) allowed for BIAS."""
        return protocol.parse_ints(self._one_line("LIMITS?"), 2)

    def set_freq(self, freq_hz):
        self.command(f"FREQ {int(freq_hz)}")

    def get_freq(self):
        return protocol.parse_ints(self._one_line("FREQ?"), 1)[0]

    def measure(self, avg=1):
        """(freq_hz, complex S11) at the current frequency."""
        data = self.command(f"MEAS {int(avg)}", DEFAULT_TIMEOUT_S + avg * CAPTURE_TIME_S)
        if len(data) != 1:
            raise ProtocolError(f"MEAS should return 1 data line, got {len(data)}")
        return protocol.parse_point(data[0])

    def sweep(self, start_hz, stop_hz, points):
        """List of (freq_hz, complex S11)."""
        timeout = DEFAULT_TIMEOUT_S + points * SWEEP_TIME_PER_POINT_S
        data = self.command(f"SWEEP {int(start_hz)} {int(stop_hz)} {int(points)}", timeout)
        if len(data) != points:
            raise ProtocolError(f"SWEEP asked for {points} points, got {len(data)}")
        return [protocol.parse_point(line) for line in data]

    def set_bias(self, channel, mv):
        self.command(f"BIAS {int(channel)} {int(round(mv))}")

    def get_bias(self):
        """(series_mV, shunt_mV)."""
        return protocol.parse_ints(self._one_line("BIAS?"), 2)

    def safe(self):
        self.command("SAFE")

    # ----- bring-up / demo commands (PROTOCOL.md v0.2) -----
    def status(self):
        """Dict like {'SI5351': 'OK', 'PLL': 'LOCKED', 'CODEC': 'OK', 'I2S': 'OK'}."""
        return protocol.parse_status(self._one_line("STATUS"))

    def reinit(self):
        self.command("REINIT")

    def scan(self):
        """7-bit I2C addresses that answered, e.g. [0x18, 0x60]."""
        return protocol.parse_scan(self._one_line("SCAN"))

    def adc(self):
        """One capture of both codec channels -> [ToneStats(ch 0), ToneStats(ch 1)]."""
        data = self.command("ADC")
        if len(data) != 2:
            raise ProtocolError(f"ADC should return 2 data lines, got {len(data)}")
        return [protocol.parse_tone(line) for line in data]

    def wave(self, count=240):
        """Raw samples [(left, right), ...] from one capture."""
        data = self.command(f"WAVE {int(count)}", DEFAULT_TIMEOUT_S + count * WAVE_TIME_PER_LINE_S)
        if len(data) != count:
            raise ProtocolError(f"WAVE asked for {count} lines, got {len(data)}")
        return [protocol.parse_ints(line, 2) for line in data]

    def close(self):
        self.transport.close()
