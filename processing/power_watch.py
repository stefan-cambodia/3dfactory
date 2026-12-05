"""Surveillance de la batterie pendant un calcul lourd : arrêt propre avant que la machine ne s'éteigne.

Le portable travaille sur batterie (il se recharge en veille). Rien ne le met en veille quand elle baisse :
à 2 %, UPower déclenche son action critique, et la mise en veille prolongée est impossible ici (échange en
zram, pas de partition de reprise), donc la machine s'arrêterait net, le calcul perdu et le disque de données
(exFAT, sans journal) mal démonté.

Deux seuils (config/settings.yaml, `resources`) :

- `stop_battery_percent` (15 par défaut) : arrêt **entre deux étapes**. L'étape en cours finit et écrit son
  résultat ; la suivante ne commence pas.
- `kill_battery_percent` (8 par défaut) : arrêt **tout de suite**. L'outil en cours est arrêté (conteneur
  OpenMVS tué) et son résultat partiel effacé, pour que la relance refasse cette étape. Une étape qui tourne
  dans ce processus même (pycolmap) ne peut pas être interrompue de l'extérieur : le processus se termine
  (code 75), après avoir enregistré son rapport ; ses marqueurs de reprise font refaire l'étape.

Une fois rechargé, relancer la même commande : les étapes finies ne sont pas refaites. Branché sur secteur,
rien n'est arrêté.

Les fonctions de la chaîne consultent la surveillance en cours par `current()`, sans paramètre à faire suivre.
"""
from __future__ import annotations

import os
import threading
import time

EXIT_CODE = 75          # EX_TEMPFAIL : à relancer plus tard
_current: "BatteryWatch | None" = None


def read_battery() -> tuple[float | None, bool | None]:
    """(pourcentage, sur secteur) ; (None, None) sans batterie lisible."""
    try:
        import psutil
        b = psutil.sensors_battery()
    except Exception:
        return None, None
    if b is None:
        return None, None
    return float(b.percent), bool(b.power_plugged)


class BatteryWatch:
    def __init__(self, stop_percent: float = 15, kill_percent: float = 8, interval: float = 30.0, *,
                 read=read_battery, on_hard_exit=None, log=print):
        self.stop_percent, self.kill_percent, self.interval = stop_percent, kill_percent, interval
        self._read, self._on_hard_exit, self._log = read, on_hard_exit, log
        self._stop_evt, self._kill_evt, self._end = threading.Event(), threading.Event(), threading.Event()
        self._killers: list = []
        self._lock = threading.Lock()
        self.percent: float | None = None
        self.reason: str | None = None

    # -- lecture
    def stop_requested(self) -> bool:
        return self._stop_evt.is_set()

    def kill_requested(self) -> bool:
        return self._kill_evt.is_set()

    # -- un outil externe en cours : de quoi l'arrêter
    def killer(self, fn):
        """Contexte : `fn()` arrête l'outil lancé dans ce bloc, si le seuil d'arrêt immédiat est franchi."""
        watch = self

        class _Ctx:
            def __enter__(self):
                with watch._lock:
                    watch._killers.append(fn)
                if watch.kill_requested():
                    fn()
                return self

            def __exit__(self, *exc):
                with watch._lock:
                    watch._killers.remove(fn)

        return _Ctx()

    # -- boucle
    def check(self) -> None:
        percent, plugged = self._read()
        self.percent = percent
        if percent is None or plugged:
            return
        if percent <= self.stop_percent and not self._stop_evt.is_set():
            self.reason = f"batterie à {percent:.0f} %, sous {self.stop_percent:g} %"
            self._log(f"arrêt demandé : {self.reason} ; l'étape en cours finit, la suivante ne commence pas")
            self._stop_evt.set()
        if percent <= self.kill_percent and not self._kill_evt.is_set():
            self.reason = f"batterie à {percent:.0f} %, sous {self.kill_percent:g} %"
            self._log(f"arrêt immédiat : {self.reason}")
            self._stop_evt.set()
            self._kill_evt.set()
            with self._lock:
                killers = list(self._killers)
            if killers:
                for fn in killers:
                    fn()
            else:
                self.hard_exit()

    def hard_exit(self) -> None:
        """Aucun outil externe à arrêter : le calcul tourne dans ce processus, on le termine."""
        if self._on_hard_exit is not None:
            try:
                self._on_hard_exit(self.reason)
            except Exception as exc:     # l'arrêt passe avant tout
                self._log(f"rapport non enregistré : {exc}")
        self._log(f"processus arrêté ({self.reason}) ; relancer la même commande une fois rechargé")
        os._exit(EXIT_CODE)

    def _loop(self):
        while not self._end.wait(self.interval):
            self.check()

    def __enter__(self):
        global _current
        self.check()
        self._thread = threading.Thread(target=self._loop, daemon=True, name="batterie")
        self._thread.start()
        _current = self
        return self

    def __exit__(self, *exc):
        global _current
        self._end.set()
        _current = None


def current() -> BatteryWatch | None:
    return _current


def stop_requested() -> bool:
    return _current is not None and _current.stop_requested()


def reason() -> str | None:
    return _current.reason if _current is not None else None


def wait_or_kill(proc, kill, poll: float = 2.0):
    """Attend un sous-processus en lisant sa sortie ; l'arrête par `kill()` si l'arrêt immédiat est demandé.

    Rend (stdout, stderr, tué).
    """
    import subprocess

    watch = _current
    killed = False
    while True:
        try:
            out, err = proc.communicate(timeout=poll)
            return out, err, killed
        except subprocess.TimeoutExpired:
            if watch is not None and watch.kill_requested() and not killed:
                killed = True
                kill()
