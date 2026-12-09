"""R4 board demo menu (no U4 needed).
Usage: python3 demo_r4.py [/dev/cu.usbmodemXXXX]
Each menu item sends real firmware commands and prints the board's reply.
"""
import glob
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sercmd import open_port, read_for  # noqa: E402

MENU = [
    ("1", "Board info + I2C scan (U3 = 0x60)", ["HELP", "SCAN", "CHECK U3"]),
    ("2", "U3 clock -> 6 MHz", ["RF OFF", "CLOCK 6000000"]),
    ("3", "U3 clock -> 10 MHz", ["RF OFF", "CLOCK 10000000"]),
    ("4", "U3 clock -> 8 MHz", ["RF OFF", "CLOCK 8000000"]),
    ("5", "RF 13.560 MHz + LO 13.561 MHz (IF 1 kHz)", ["CLOCK 10000000", "RF 13560000 1000"]),
    ("6", "RF 10.000 MHz + LO 10.001 MHz (IF 1 kHz)", ["CLOCK 10000000", "RF 10000000 1000"]),
    ("7", "RF / LO off", ["RF OFF"]),
    ("8", "Status", ["STATUS"]),
]
SHOW = ("OK,", "ERROR,", "ACK,", "NACK,", "INFO,CLOCK_TARGET", "INFO,RF_TARGET",
        "INFO,LO_TARGET", "INFO,IF_NOMINAL", "U4_BENCH", "STATUS,CLOCK_STATE",
        "STATUS,CLOCK_REQUESTED", "STATUS,RF_HZ", "STATUS,LO_HZ", "STATUS,IF_HZ")


def send(fd, cmd):
    os.write(fd, (cmd + "\r\n").encode("ascii"))
    reply = read_for(fd, 3.0)
    print(f"  > {cmd}")
    lines = [l for l in reply.splitlines() if l.startswith(SHOW)]
    print("\n".join("    " + l for l in lines) if lines else "    (no reply - check wires / power)")


def main():
    ports = sys.argv[1:] or sorted(glob.glob("/dev/cu.usbmodem*"))
    if not ports:
        sys.exit("No /dev/cu.usbmodem* port. Plug in the Nucleo USB.")
    fd = open_port(ports[0])
    print(f"Port: {ports[0]}")
    while True:
        print()
        for key, label, _ in MENU:
            print(f"  {key}. {label}")
        print("  q. quit")
        choice = input("Choose: ").strip().lower()
        if choice == "q":
            break
        item = next((m for m in MENU if m[0] == choice), None)
        if not item:
            continue
        print(f"\n== {item[1]} ==")
        for cmd in item[2]:
            send(fd, cmd)
    os.close(fd)


if __name__ == "__main__":
    main()
