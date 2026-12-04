"""Mesures communes aux chaînes : pic de mémoire, résultat JSON d'un sous-programme."""
from __future__ import annotations

import json
import threading


class PeakMemory:
    """Pic de mémoire résidente de ce processus et de ses descendants, relevé toutes les 0,2 s.

    Remplace ru_maxrss, qui attribue à chaque enfant la mémoire du parent au moment du fork.
    Les conteneurs Docker ne sont pas des descendants : leur pic est lu dans leur cgroup.
    """

    def __init__(self, interval: float = 0.2):
        import psutil
        self._me = psutil.Process()
        self._interval = interval
        self._stop = threading.Event()
        self.peak = 0

    def _sample(self):
        import psutil
        total = 0
        for p in [self._me] + self._me.children(recursive=True):
            try:
                total += p.memory_info().rss
            except psutil.Error:
                pass
        self.peak = max(self.peak, total)

    def _loop(self):
        while not self._stop.wait(self._interval):
            self._sample()

    def __enter__(self):
        self._sample()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *exc):
        self._stop.set()
        self._thread.join()
        self._sample()

    @property
    def gib(self) -> float:
        return round(self.peak / 2**30, 2)


def last_result(output: str) -> dict | None:
    for line in reversed(output.splitlines()):
        if line.startswith("RESULT "):
            try:
                return json.loads(line[7:])
            except ValueError:
                continue
    return None
