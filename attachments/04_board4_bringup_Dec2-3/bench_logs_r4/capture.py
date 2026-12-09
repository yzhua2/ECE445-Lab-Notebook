"""Run CAPTURE on the board, save the samples to CSV and print a summary.
Usage: python3 capture.py /dev/cu.usbmodem1103 out.csv [expected_hz]
"""
import math
import os
import select
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sercmd import open_port  # noqa: E402

FS = 48000.0


def stats(x):
    n = len(x)
    mean = sum(x) / n
    ac = [v - mean for v in x]
    rms = math.sqrt(sum(v * v for v in ac) / n)
    # Rising zero crossings with hysteresis, linear interpolation.
    h = max((max(x) - min(x)) / 8, 4)
    armed, t = False, []
    for k in range(1, n):
        if ac[k] < -h:
            armed = True
        if armed and ac[k - 1] < 0 <= ac[k]:
            t.append(k - 1 + (-ac[k - 1]) / (ac[k] - ac[k - 1]))
            armed = False
    f = (len(t) - 1) * FS / (t[-1] - t[0]) if len(t) >= 2 else 0.0
    return mean, rms, max(x) - min(x), f


def main():
    port, out = sys.argv[1], sys.argv[2]
    fd = open_port(port)
    os.write(fd, b"CAPTURE\r\n")
    buf, end = b"", time.monotonic() + 20
    while time.monotonic() < end:
        r, _, _ = select.select([fd], [], [], 0.1)
        if r:
            try:
                buf += os.read(fd, 65536)
            except BlockingIOError:
                pass
            if b"END,OK" in buf or b"ERROR," in buf and buf.endswith(b"\n"):
                break
    os.close(fd)
    text = buf.decode("ascii", "replace")
    lines = text.splitlines()
    if any(l.startswith("ERROR,") for l in lines):
        print("\n".join(l for l in lines if not l[:1].isdigit()))
        return
    rows = []
    for l in lines:
        p = l.split(",")
        if len(p) == 3 and p[0].isdigit():
            rows.append((int(p[0]), int(p[1]), int(p[2])))
    with open(out, "w") as f:
        f.write("frame,left,right\n")
        for r in rows:
            f.write(f"{r[0]},{r[1]},{r[2]}\n")
    print("\n".join(l for l in lines if l.startswith(("INFO", "BEGIN", "END"))))
    print(f"frames received: {len(rows)}  (saved {out})")
    if rows:
        for name, idx in (("left  (U7 path)", 1), ("right (U8 path)", 2)):
            m, rms, pp, fr = stats([r[idx] for r in rows])
            print(f"{name}: mean {m:8.1f}  AC RMS {rms:8.1f}  pk-pk {pp:6d}  freq {fr:8.1f} Hz")
        print("first 5 frames:", rows[:5])


if __name__ == "__main__":
    main()
