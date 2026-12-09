"""Send text commands to the board over a serial port and print the replies.
No pyserial needed: uses termios directly.
Usage: python3 sercmd.py /dev/cu.usbmodem1103 "HELP" "CHECK U3" ...
"""
import os
import select
import sys
import termios
import time


def open_port(path, baud=termios.B115200):
    fd = os.open(path, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
    attr = termios.tcgetattr(fd)
    attr[0] = 0                                   # iflag: raw
    attr[1] = 0                                   # oflag: raw
    attr[2] = termios.CS8 | termios.CREAD | termios.CLOCAL
    attr[3] = 0                                   # lflag: raw
    attr[4] = baud
    attr[5] = baud
    termios.tcsetattr(fd, termios.TCSANOW, attr)
    termios.tcflush(fd, termios.TCIOFLUSH)
    return fd


def read_for(fd, seconds, stop_prefixes=("OK,", "ERROR,")):
    buf = b""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        r, _, _ = select.select([fd], [], [], 0.05)
        if r:
            try:
                chunk = os.read(fd, 4096)
            except BlockingIOError:
                chunk = b""
            buf += chunk
            lines = buf.decode("ascii", "replace").splitlines()
            if lines and buf.endswith(b"\n") and lines[-1].startswith(stop_prefixes):
                break
    return buf.decode("ascii", "replace")


def main():
    path = sys.argv[1]
    fd = open_port(path)
    boot = read_for(fd, 0.5, stop_prefixes=())
    if boot.strip():
        print("[already in buffer]\n" + boot)
    for cmd in sys.argv[2:]:
        os.write(fd, (cmd + "\r\n").encode("ascii"))
        print(f"> {cmd}")
        print(read_for(fd, 3.0).rstrip() or "(no reply in 3 s)")
    os.close(fd)


if __name__ == "__main__":
    main()
