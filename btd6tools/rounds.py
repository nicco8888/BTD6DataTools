"""Compact round reference from checksum-verified extracted tables."""
import re
from collections import defaultdict
from functools import lru_cache

STANDARD = {"DefaultRoundSet": "Standard", "AlternateRoundSet": "Alternate Bloons Rounds"}


def reference(rounds, bloons):
    models = {b["ID"]: b for b in bloons}

    @lru_cache(None)
    def cash(bloon, trail=()):
        if bloon not in models or bloon in trail:
            return None
        total = 1
        for child in filter(None, models[bloon].get("Children", "").split(" / ")):
            match = re.fullmatch(r"(\d+) x(.+)", child)
            if not match:
                return None
            count, name = match.groups()
            value = cash(name, (*trail, bloon))
            if value is None:
                return None
            total += int(count) * value
        return total

    sets = defaultdict(dict)
    ids = {g["bloon"] for r in rounds for g in r["Groups"]}
    info = {}
    for name in sorted(ids):
        b = models.get(name, {})
        family = b.get("Family", name)
        tags = b.get("Tags", "").split(" / ")
        info[name] = {"family": family, "tags": tags, "rbe": b.get("Static RBE"),
                      "cash": cash(name)}
    for r in rounds:
        n, groups = r["Round"], r["Groups"]
        full = [info[g["bloon"]]["cash"] for g in groups]
        income = None
        if r["Set"] in STANDARD and groups and all(v is not None for v in full):
            scale = 1 if n <= 50 else .5 if n <= 60 else .2 if n <= 85 else .1 if n <= 100 else .05 if n <= 120 else .04
            income = round(sum(g["count"] * v for g, v in zip(groups, full)) * scale + 100 + n, 2)
        sets[r["Set"]][str(n)] = {"groups": groups, "cash": income}
    return {"sets": dict(sets), "bloons": info, "labels": STANDARD}
