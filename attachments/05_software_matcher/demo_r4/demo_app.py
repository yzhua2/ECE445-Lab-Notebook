"""ECE 445 Team 21 - R4 board demo console (runs in the browser, stdlib only).

Usage (from software/demo_r4):
    python3 demo_app.py                 # auto-picks /dev/cu.usbmodem*
    python3 demo_app.py /dev/cu.usbmodemXXXX

Opens http://127.0.0.1:8445 . The serial port is opened once and kept open.
If the Nucleo's ST-LINK stops passing PC->board data, replug the Nucleo USB
and press "Reconnect" on the page.
"""
import glob
import json
import os
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
from sercmd import open_port, read_for  # noqa: E402
from matcher import sim  # noqa: E402
from matcher.device import Device, SimTransport  # noqa: E402
from matcher.tuner import Tuner, s11_db  # noqa: E402

PORT_HTTP = 8445

# Only these command lists can be sent from the page.
PRESETS = {
    "hello": ["HELP", "SCAN"],
    "clk6": ["RF OFF", "CLOCK 6000000"],
    "clk10": ["RF OFF", "CLOCK 10000000"],
    "clk8": ["RF OFF", "CLOCK 8000000"],
    # 12 MHz on U3 upset the Nucleo's USB (12 Mbit/s full speed) on 2026-12-03,
    # so the demo avoids it. RF only needs the Si5351 PLL configured.
    "rf1356": ["CLOCK 10000000", "RF 13560000 1000"],
    "rf10": ["CLOCK 10000000", "RF 10000000 1000"],
    "rfoff": ["RF OFF"],
    "status": ["STATUS"],
}


class Board:
    def __init__(self, path):
        self.path = path
        self.fd = None
        self.lock = threading.Lock()

    def ports(self):
        return sorted(glob.glob("/dev/cu.usbmodem*"))

    def reconnect(self):
        with self.lock:
            if self.fd is not None:
                try:
                    os.close(self.fd)
                except OSError:
                    pass
                self.fd = None
            ports = self.ports()
            if self.path not in ports:
                self.path = ports[0] if ports else None
            if not self.path:
                return False, "No /dev/cu.usbmodem* port. Plug in the Nucleo USB."
            try:
                self.fd = open_port(self.path)
            except OSError as e:
                return False, f"Cannot open {self.path}: {e}"
            # A bare newline flushes any half-received line on the board, so the
            # first real command is not glued to junk (seen as UNKNOWN_COMMAND).
            os.write(self.fd, b"\r\n")
            read_for(self.fd, 0.5, stop_prefixes=())  # drop boot text / that reply
            return True, f"Opened {self.path}"

    def run(self, cmds):
        out = []
        with self.lock:
            if self.fd is None:
                return False, [{"cmd": c, "lines": [], "ok": False} for c in cmds]
            all_ok = True
            for c in cmds:
                try:
                    os.write(self.fd, (c + "\r\n").encode("ascii"))
                    text = read_for(self.fd, 3.0)
                except OSError as e:
                    text = f"ERROR,SERIAL,{e}"
                lines = [l for l in text.splitlines() if l.strip()]
                ok = any(l.startswith("OK,") for l in lines)
                all_ok &= ok
                out.append({"cmd": c, "lines": lines, "ok": ok})
            return all_ok, out


def run_tune(scenario):
    if scenario not in sim.SCENARIOS:
        raise ValueError("unknown scenario")
    freq = 13_560_000
    span = (12_060_000, 15_060_000, 121)
    before = Device(SimTransport(sim.make_board(scenario, noise=0.002, seed=1)))
    sweep_before = before.sweep(*span)
    dev = Device(SimTransport(sim.make_board(scenario, noise=0.002, seed=2)))
    r = Tuner(dev, freq_hz=freq).run()
    sweep_after = dev.sweep(*span)
    pts = lambda sw: [[f, round(s11_db(g), 2)] for f, g in sw]
    return {
        "scenario": scenario,
        "freq_hz": freq,
        "start_db": round(r.start.db, 2),
        "final_db": round(r.final.db, 2),
        "gain_db": round(r.improvement_db, 2),
        "evaluations": r.evaluations,
        "start_bias": [r.start.series_mv, r.start.shunt_mv],
        "final_bias": [r.final.series_mv, r.final.shunt_mv],
        "pass": bool(r.improvement_db >= 6 or r.final.db <= -10),
        "history": [[p.series_mv, p.shunt_mv, round(p.db, 2), p.stage] for p in r.history],
        "sweep_before": pts(sweep_before),
        "sweep_after": pts(sweep_after),
        "limits": list(dev.limits()),
    }


BOARD = None


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self.send(200, (HERE / "demo_app.html").read_bytes(), "text/html; charset=utf-8")
        elif self.path == "/api/info":
            self.send(200, {"port": BOARD.path, "open": BOARD.fd is not None,
                            "scenarios": list(sim.SCENARIOS)})
        else:
            self.send(404, {"error": "not found"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            req = json.loads(self.rfile.read(n) or b"{}")
        except json.JSONDecodeError:
            return self.send(400, {"error": "bad json"})
        if self.path == "/api/reconnect":
            ok, msg = BOARD.reconnect()
            return self.send(200, {"ok": ok, "msg": msg, "port": BOARD.path})
        if self.path == "/api/preset":
            cmds = PRESETS.get(req.get("name"))
            if not cmds:
                return self.send(400, {"error": "unknown preset"})
            ok, out = BOARD.run(cmds)
            return self.send(200, {"ok": ok, "results": out})
        if self.path == "/api/tune":
            try:
                return self.send(200, run_tune(req.get("scenario", "nominal")))
            except Exception as e:  # report simulator errors to the page
                return self.send(500, {"error": str(e)})
        self.send(404, {"error": "not found"})


def main():
    global BOARD
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    ports = args or sorted(glob.glob("/dev/cu.usbmodem*"))
    BOARD = Board(ports[0] if ports else None)
    ok, msg = BOARD.reconnect()
    print(msg)
    srv = ThreadingHTTPServer(("127.0.0.1", PORT_HTTP), Handler)
    url = f"http://127.0.0.1:{PORT_HTTP}/"
    print("Demo console:", url, " (Ctrl-C to quit)")
    if "--no-browser" not in sys.argv:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
