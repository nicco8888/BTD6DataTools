"""Editorial crosspath reviews, separate from extracted facts and user notes."""
import hashlib
import json
from pathlib import Path

from .crosspaths import main_codes

ROOT = Path(__file__).parent
DIFFICULTIES = {"easy": 85, "medium": 100, "hard": 108, "impoppable": 120,
                "chimps": 108, "halfCash": 108}
# These reviewed defaults purchase independent coverage. With an existing buff,
# prioritize their separately reviewed damage/rate alternative when safe.
SUPPORT_ALTERNATIVES = {
    "Dart Monkey": {"1-0-0": "Camo"},
    "Ice Monkey": {c: "Lead" for c in ("0-0-3", "0-0-4", "0-0-5")},
    "Spike Factory": {c: "Lead" for c in ("0-0-3", "0-0-4", "0-0-5")},
    "Heli Pilot": {c: "Camo" for c in ("1-0-0", "2-0-0", "3-0-0")},
    "Desperado": {c: "Camo" for c in ("1-0-0", "0-0-1", "0-0-2", "0-0-3", "0-0-4", "0-0-5")},
    "Dartling Gunner": {c: "Camo" for c in ("0-0-1", "0-0-2", "0-0-3", "0-0-4", "0-0-5")},
}


def price(value, difficulty):
    # Round each purchase independently, not the sum of the build.
    return value if difficulty == "medium" else ((int(value) * DIFFICULTIES[difficulty] + 250) // 500) * 5


def apply_prices(builds):
    for code, row in builds.items():
        if code == "paragon":
            parts = [row["cost"]]
        else:
            parts = [builds["0-0-0"]["cost"]]
            for lane, tier in enumerate(map(int, code.split("-"))):
                for n in range(1, tier + 1):
                    parts.append(builds["-".join(str(n if i == lane else 0) for i in range(3))]["cost"])
        row["prices"] = {d: price(row["cost"], d) for d in DIFFICULTIES}
        row["totals"] = {d: sum(price(p, d) for p in parts) for d in DIFFICULTIES}
        # The extracted medium total is authoritative, including any special cases.
        if row["total"] is not None:
            row["totals"]["medium"] = row["total"]


def read_reviews():
    rows = {}
    for line in (ROOT / "strategy_data.txt").read_text(encoding="utf-8-sig").splitlines():
        if not line.strip():
            continue
        if line.startswith("["):
            owner = line[1:-1]
            continue
        codes, role, why, alternate = line.split("|")
        main, preferred, other = codes.split()
        main = "-".join(main)

        def cross(token):
            if token == "00":
                return main
            lane, tier = map(int, token)
            digits = main.split("-")
            if not 1 <= lane <= 3 or tier not in (1, 2) or digits[lane - 1] != "0":
                raise ValueError((owner, main, token))
            digits[lane - 1] = str(tier)
            return "-".join(digits)

        key = owner, main
        if key in rows or main not in main_codes() or preferred == other:
            raise ValueError(key)
        rows[key] = {"preferred": cross(preferred), "alternative": cross(other),
                     "role": role, "why": why, "alternateWhy": alternate}
    return rows


def fingerprint(builds, code):
    relevant = set(builds[code]["options"])
    for option in list(relevant):
        for lane, tier in enumerate(map(int, option.split("-"))):
            relevant.update("-".join(str(n if i == lane else 0) for i in range(3)) for n in range(1, tier + 1))
    data = [builds[code]["signature"], [{k: builds[opt].get(k) for k in ("name", "desc", "cost", "effects", "abilities")}
                                        for opt in sorted(relevant)]]
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def attach(towers):
    reviews = read_reviews()
    baseline_path = ROOT / "strategy_review.json"
    baseline = json.loads(baseline_path.read_text(encoding="utf8")) if baseline_path.exists() else {}
    for owner, tower in towers.items():
        builds = tower["builds"]
        apply_prices(builds)
        for code in main_codes():
            review = reviews.get((owner, code))
            if review is None or code not in builds:
                continue
            row = builds[code]
            if any(review[k] not in row["options"] for k in ("preferred", "alternative")):
                continue
            row["strategy"] = {**review, "stale": baseline.get(owner + "/" + code) != fingerprint(builds, code),
                               "supportAlternative": SUPPORT_ALTERNATIVES.get(owner, {}).get(code),
                               "incomeOnly": owner == "Banana Farm"}
