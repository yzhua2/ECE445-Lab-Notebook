"""Line-based text protocol shared with the board firmware (see PROTOCOL.md)."""

from collections import namedtuple

OK = "OK"
ERR = "ERR"

# Varactor bias channels.
SERIES = 0
SHUNT = 1


class DeviceError(Exception):
    """The board answered with ERR <code> <message>."""

    def __init__(self, code, message=""):
        super().__init__(f"{code} {message}".strip())
        self.code = code
        self.message = message


class ProtocolError(Exception):
    """The reply could not be understood (garbled line, timeout, wrong field count)."""


def is_final(line):
    """True if the line ends a reply."""
    word = line.split(maxsplit=1)[0].upper() if line.strip() else ""
    return word in (OK, ERR)


def check_final(line):
    """Raise DeviceError if the final status line is an ERR."""
    parts = line.split(maxsplit=2)
    if parts[0].upper() == OK:
        return
    code = parts[1] if len(parts) > 1 else "UNKNOWN"
    message = parts[2] if len(parts) > 2 else ""
    raise DeviceError(code, message)


def parse_point(line):
    """'<Hz> <re> <im>' -> (freq_hz, complex S11)."""
    parts = line.split()
    if len(parts) != 3:
        raise ProtocolError(f"expected '<Hz> <re> <im>', got {line!r}")
    try:
        return int(parts[0]), complex(float(parts[1]), float(parts[2]))
    except ValueError as e:
        raise ProtocolError(f"bad number in {line!r}") from e


def format_point(freq_hz, s11):
    return f"{int(freq_hz)} {s11.real:.6f} {s11.imag:.6f}"


def parse_ints(line, count):
    parts = line.split()
    if len(parts) != count:
        raise ProtocolError(f"expected {count} integers, got {line!r}")
    try:
        return tuple(int(p) for p in parts)
    except ValueError as e:
        raise ProtocolError(f"bad integer in {line!r}") from e


# One codec channel from the ADC command. Amplitudes are in ADC counts
# (full scale = 32768 counts).
ToneStats = namedtuple("ToneStats", "channel freq_hz peak rms dc")

ADC_FULL_SCALE = 32768


def parse_tone(line):
    """'<ch> <freq_hz> <peak> <rms> <dc>' -> ToneStats."""
    parts = line.split()
    if len(parts) != 5:
        raise ProtocolError(f"expected '<ch> <freq> <peak> <rms> <dc>', got {line!r}")
    try:
        return ToneStats(int(parts[0]), *(float(p) for p in parts[1:]))
    except ValueError as e:
        raise ProtocolError(f"bad number in {line!r}") from e


def parse_status(line):
    """'SI5351=OK PLL=LOCKED ...' -> dict."""
    out = {}
    for item in line.split():
        key, sep, value = item.partition("=")
        if not sep:
            raise ProtocolError(f"expected KEY=VALUE items, got {line!r}")
        out[key] = value
    return out


def parse_scan(line):
    """'0x18 0x60' or 'NONE' -> list of int addresses."""
    if line.strip().upper() == "NONE":
        return []
    try:
        return [int(p, 16) for p in line.split()]
    except ValueError as e:
        raise ProtocolError(f"bad address in {line!r}") from e
