"""Save every measurement to a JSON-lines file (one JSON object per line).

Fields follow the proposal: timestamp, test-condition label, both bias
settings, frequency, complex S11, score (dB) and status.
"""

import json
import time
from pathlib import Path


class JsonlLog:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._f = self.path.open("a", encoding="utf-8")

    def __call__(self, point, label="", status="ok"):
        self.write(
            timestamp=time.time(),
            label=label,
            stage=point.stage,
            series_mv=point.series_mv,
            shunt_mv=point.shunt_mv,
            freq_hz=point.freq_hz,
            s11_re=point.s11.real,
            s11_im=point.s11.imag,
            s11_db=round(point.db, 3),
            status=status,
        )

    def write(self, **record):
        self._f.write(json.dumps(record) + "\n")
        self._f.flush()

    def error(self, label, message):
        self.write(timestamp=time.time(), label=label, status="error", message=message)

    def close(self):
        self._f.close()


def read(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]
