"""Coût réel d'un calcul en batterie : l'énergie restante est lue au début et à la fin.

Le portable ne travaille que sur batterie (il se recharge en veille). Avant le 26 décembre 2026, seule l'interface
notait la batterie d'un calcul, en pour-cent entiers, et rien n'était noté pour un calcul lancé par la commande :
après cinq reconstructions, aucun coût n'était mesuré. La mesure se fait maintenant dans le calcul lui-même,
quel que soit celui qui le lance, et va dans son rapport.

`capacity` ne donne que des pour-cent entiers ; `energy_now` (µWh) donne l'énergie au centième de wattheure, d'où
un coût juste même pour un calcul court. La mesure compte toute la machine pendant le calcul (écran, autres
programmes), pas le calcul seul : c'est bien ce que la batterie perd quand on le lance.
"""
from __future__ import annotations

import time
from pathlib import Path

SUPPLIES = Path("/sys/class/power_supply")


def _number(path: Path) -> float | None:
    try:
        return float(path.read_text().strip())
    except (OSError, ValueError):
        return None


def read(root: Path = SUPPLIES) -> dict:
    """État de la batterie : {"on_ac", "percent", "wh", "full_wh"} ; tout à None sans batterie lisible."""
    on_ac, percent, wh, full_wh = None, None, None, None
    if root.is_dir():
        for p in sorted(root.iterdir()):
            online = _number(p / "online")
            if online is not None:
                on_ac = bool(on_ac) or online == 1
            if not p.name.startswith("BAT"):
                continue
            now, full, capacity = _number(p / "energy_now"), _number(p / "energy_full"), _number(p / "capacity")
            if now is not None and full:
                wh, full_wh, percent = round(now / 1e6, 2), round(full / 1e6, 2), round(100 * now / full, 1)
            elif capacity is not None:
                percent = capacity
    return {"on_ac": on_ac, "percent": percent, "wh": wh, "full_wh": full_wh}


class Meter:
    """Mesure d'un calcul : `with Meter() as m: …`, puis `m.result()`."""

    def __init__(self, read=read, clock=time.time):
        self._read, self._clock = read, clock
        self.start: dict | None = None
        self.end: dict | None = None

    def __enter__(self) -> "Meter":
        self.start, self._t0 = self._read(), self._clock()
        return self

    def __exit__(self, *exc) -> None:
        self.end, self._t1 = self._read(), self._clock()

    def result(self) -> dict | None:
        """{"seconds", "battery": [début, fin] en %, "percent" perdus, "wh" dépensés, "watts" moyens, "on_ac"} ;
        None sans batterie. Sur secteur à un moment (`on_ac`), ce n'est pas un coût : `usable` est faux."""
        if not self.start or not self.end or self.start["percent"] is None or self.end["percent"] is None:
            return None
        seconds = round(self._t1 - self._t0, 1)
        out = {"seconds": seconds, "battery": [self.start["percent"], self.end["percent"]],
               "percent": round(self.start["percent"] - self.end["percent"], 1),
               "on_ac": bool(self.start["on_ac"] or self.end["on_ac"])}
        if self.start["wh"] is not None and self.end["wh"] is not None:
            out["wh"] = round(self.start["wh"] - self.end["wh"], 2)
            if seconds >= 30:
                out["watts"] = round(out["wh"] * 3600 / seconds, 1)
        out["usable"] = not out["on_ac"] and out["percent"] >= 0
        return out


def phrase(cost: dict | None) -> str | None:
    """« batterie 92,4 → 87,1 % (−5,3 %, 4,03 Wh, 21,5 W en moyenne) », pour la fin d'un calcul."""
    if not cost:
        return None

    def fr(v, digits=1):
        return f"{v:.{digits}f}".replace(".", ",")

    a, b = cost["battery"]
    if cost["on_ac"]:
        return f"batterie {fr(a)} → {fr(b)} % (sur secteur : pas une mesure de coût)"
    extra = [f"−{fr(cost['percent'])} %"] + ([f"{fr(cost['wh'], 2)} Wh"] if "wh" in cost else []) \
        + ([f"{fr(cost['watts'])} W en moyenne"] if "watts" in cost else [])
    return f"batterie {fr(a)} → {fr(b)} % ({', '.join(extra)})"


def summary(runs: list[dict]) -> dict:
    """Ce que les calculs déjà faits apprennent, pour annoncer le suivant.

    `runs` : [{"photos", "seconds", "power": résultat de Meter ou None}], un par reconstruction complète.
    Rend {"runs", "min_per_photo": [plus court, plus long] ou None, "measured": nombre de coûts mesurés,
    "percent_per_min": moyenne ou None}. Un calcul de moins de 2 minutes ne dit rien du coût (la batterie bouge
    trop peu) ; il compte quand même pour la durée.
    """
    rates = [r["seconds"] / 60 / r["photos"] for r in runs if r.get("photos") and r.get("seconds")]
    drains = []
    for r in runs:
        p = r.get("power") or {}
        if p.get("usable") and p.get("seconds", 0) >= 120 and p.get("percent", 0) > 0:
            drains.append(p["percent"] / (p["seconds"] / 60))
    return {"runs": len(rates),
            "min_per_photo": [round(min(rates), 2), round(max(rates), 2)] if rates else None,
            "measured": len(drains),
            "percent_per_min": round(sum(drains) / len(drains), 2) if drains else None}
