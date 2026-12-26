"""Derive attack statistics and goal-specific choices from decoded snapshot tables."""

import hashlib
import json
import re
from collections import defaultdict

from .mechanics import BLASTS, TARGETS


def main_codes():
    return ["-".join(str(tier if i == lane else 0) for i in range(3))
            for lane in range(3) for tier in range(1, 6)]


def options(code, builds):
    result = [code]
    if code in ("0-0-0", "paragon"):
        return result
    digits = code.split("-")
    for i, digit in enumerate(digits):
        if digit == "0":
            for tier in ("1", "2"):
                alt = digits.copy()
                alt[i] = tier
                key = "-".join(alt)
                if key in builds:
                    result.append(key)
    return result


def label(chain):
    parts = []
    for item in chain:
        if item in ("Piranha", "Microraptor", "Gyrfalcon", "Drone", "BuccaneerPlane", "Marine",
                    "LordPhoenix", "PermaPhoenix", "Phoenix") or item.startswith("Sentry"):
            parts.append(item)
        if item.startswith(("AttackModel_", "AttackAirUnitModel_", "WeaponModel_",
                            "ProjectileModel_", "AbilityModel_", "Dot:")):
            name = re.sub(r"^(?:\w+?Model_|Dot:)", "", item).strip("_")
            name = re.sub(r"^(Attack |Weapon |Weapon(?=[A-Z]))", "", name)
            name = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name.replace("_", " "))
            if name not in ("Attack", "Weapon", "Projectile", "Base Projectile", ""):
                parts.append(name)
    return " / ".join(dict.fromkeys(parts)) or "Main attack"


def attack_stats(tables):
    # Names alone cannot distinguish Wizard's Fireball and Wall of Fire.
    # Match adjacent weapon/projectile IDs inside each build, then discard IDs
    # so the stable reference paths can be compared across builds.
    weapons = {}
    for w in tables["WeaponLinks"]:
        key = w["Owner"], w["Build or level"], w["Scope"], str(w["Weapon ID"]), str(w["Projectile ID"])
        weapons[key] = w
    result = defaultdict(list)
    pierce = {str(p["ID"]): p["Pierce"] for p in tables.get("ProjectileStats", [])}
    used_projectiles = set()
    bonuses = defaultdict(list)
    for bonus in tables.get("DamageBonuses", []):
        bonuses[bonus["Owner"], bonus["Build"], bonus["Scope"], str(bonus["Projectile"])].append(bonus)
    for detail in tables.get("BuildDetails", []):
        if detail["Stats"]:
            name = {"Banana Farm": "Economy", "Monkey Buccaneer": "Economy",
                    "Monkey Village": "Support"}.get(detail["Tower"], "Control")
            result[detail["Tower"], detail["Build"]].append(record("Other", [name], detail["Stats"]))
    seen = set()
    for r in tables["DamagePaths"]:
        if r["Damage field"] <= 0:
            continue
        owner, build, scope = r["Owner"], r["Build or level"], r["Scope"]
        ids = r["ID chain"].split(" / ")
        chain = r["Reference chain"].split(" / ")[1:]
        rows = result[owner, build]
        for i, pair in enumerate(zip(ids, ids[1:])):
            key = (owner, build, scope, *pair)
            if key in weapons and key not in seen:
                seen.add(key)
                used_projectiles.add((owner, build, scope, pair[1]))
                w = weapons[key]
                stats = {}
                if 0 < w["Interval"] < 10000:
                    stats["Interval (s)"] = w["Interval"]
                if 0 < w["Pierce"] < 100000:
                    stats["Pierce"] = w["Pierce"]
                if w.get("Projectiles"):
                    stats["Projectiles"] = w["Projectiles"]
                if w.get("Burst spacing (s)") is not None:
                    stats["Burst spacing (s)"] = w["Burst spacing (s)"]
                if stats:
                    rows.append(record(scope, chain[:i+1], stats))
        if r["Kind"] == "Periodic":
            stats = {"Damage per tick": r["Damage field"], "Tick interval (s)": r["Tick interval"],
                     "Duration (s)": r["Duration field"]}
        else:
            stats = {"Damage": r["Damage field"]}
        rows.append(record(scope, chain, stats))
        for j, node in enumerate(ids):
            ref = (owner, build, scope, node)
            if ref not in used_projectiles and 0 < pierce.get(node, 0) < 100000:
                used_projectiles.add(ref)
                rows.append(record(scope, chain[:j], {"Child pierce": pierce[node]}))
            for mod in bonuses.pop((owner, build, scope, node), []):
                selector = mod["Target"].replace("Moabs", "MOAB-class")
                prefix = "Type " if mod["Selector"] == "type" else ""
                values = {}
                if mod["Extra"]:
                    values[prefix + selector + " bonus"] = mod["Extra"]
                if mod["Multiplier"] != 1:
                    values[prefix + selector + " multiplier"] = mod["Multiplier"]
                rows.append(record(scope, chain[:j] + ["Modifier " + prefix + selector], values))
    for (owner, _), rows in result.items():
        if owner == "Spike Factory":
            continue
        unique_main = sum(
            row["name"] == "Main attack" and not row["ability"] and "Interval (s)" in row["stats"]
            for row in rows
        ) == 1
        for row in rows:
            stats = row["stats"]
            if "Interval (s)" not in stats or row["ability"] or "Burst spacing (s)" in stats:
                continue
            primary = unique_main and row["name"] == "Main attack"
            sentry = owner == "Engineer Monkey" and " / Sentry" in row["path"] and " / AttackModel_Attack_ / " in row["path"]
            if not (primary or sentry):
                continue
            linked = [other for other in rows if other["path"].startswith(row["path"] + " / ")
                      and " / Modifier " not in other["path"]]
            source = row["path"]
            limit = stats.get("Pierce")
            if len(linked) != 1:
                # Use only the primary blast. Never sum fragments, ticks or
                # nested explosions, or borrow pierce from the carrier.
                blast = (323193, "Explosion") if sentry else BLASTS.get(owner)
                if not blast or not (sentry or " / AttackModel_Attack_ / " in source):
                    continue
                source += f" / Type {blast[0]} / ProjectileModel_{blast[1]}"
                limits = [a["stats"]["Child pierce"] for a in linked
                          if a["path"] == source and "Child pierce" in a["stats"]]
                if len(limits) != 1:
                    continue
                limit = limits[0]
            hits = [a for a in linked if a["path"].startswith(source + " / DamageModel_")
                    and "Damage" in a["stats"]]
            if len(hits) != 1 or not limit:
                continue
            rate = hits[0]["stats"]["Damage"] / stats["Interval (s)"]
            estimate = {"single": round(rate, 2), "full": round(rate * limit, 2),
                        "blast": source != row["path"]}
            if "Projectiles" in stats:
                estimate.update(volley=round(rate * stats["Projectiles"], 2),
                                capacity=round(rate * stats["Projectiles"] * limit, 2))
            row["perUnit" if sentry else "benchmark"] = estimate
    return result


def record(scope, chain, stats):
    return {"path": " / ".join([scope, *chain]), "name": chain[0] if chain[0] in ("Economy", "Support", "Control") else label(chain),
            "ability": scope == "Ability-linked", "stats": stats}


def compare_stats(before, after):
    groups = defaultdict(lambda: [[], []])
    for side, rows in enumerate((before, after)):
        for row in rows:
            groups[row["path"]][side].append(row)
    changes = []
    unmatched = False
    for path, (left, right) in sorted(groups.items()):
        if not left and len(right) == 1 and " / Modifier " in path:
            left = [{"stats": {k: 1 if k.endswith(" multiplier") else 0 for k in right[0]["stats"]}}]
        if len(left) != 1 or len(right) != 1:
            # Duplicate paths have no reliable ordering. Never pair by position.
            if sorted(str(sorted(v["stats"].items())) for v in left) != sorted(
                    str(sorted(v["stats"].items())) for v in right):
                unmatched = True
            continue
        a, b = left[0]["stats"], right[0]["stats"]
        unmatched |= a.keys() != b.keys()
        for stat in sorted(a.keys() & b.keys()):
            if a[stat] == b[stat]:
                continue
            change = {"attack": right[0]["name"], "ability": right[0]["ability"],
                      "stat": stat, "from": a[stat], "to": b[stat]}
            if stat == "Interval (s)" and b[stat] > 0:
                change["ratePercent"] = round(100 * (a[stat] / b[stat] - 1), 1)
            changes.append(change)
    return changes, unmatched


def suggest(effects):
    """For each observable goal, maximize the gain and break ties by cost."""
    goals = {}

    def offer(goal, gain, reason, e):
        rank = (gain, -e["extra"])
        if goal not in goals or rank > goals[goal][0]:
            goals[goal] = (rank, {"goal": goal, "build": e["build"], "reason": reason,
                                   "confidence": "Limited" if e["review"] else "Moderate"})

    for e in effects:
        # Raw decoded rows and sorted JSON use different key orders.
        for target in TARGETS:
            if target not in e["properties"]:
                continue
            old, new = e["properties"][target]
            if old == "Blocked" and new == "Pass" and target not in ("Red", "Black", "White", "Zebra", "Glass"):
                offer(target + " damage", 1, "A modeled attack now passes the " + target + " check.", e)
        for note in e["notes"]:
            if "Wall of Fire targeting" in note:
                offer("Fire placement", 1, note, e)
        if e["range"] > 0 and e["offense"]:
            offer("Range", e["range"], f'+{e["range"]:g} tower range.', e)
        if e.get("throughput") and e["extra"] > 0:
            a, b = e["throughput"]
            if b > a > 0:
                per_cash = 1000 * (b - a) / e["extra"]
                offer("Crowd efficiency", per_cash,
                      f"Full-pierce estimate rises from {a:g} to {b:g} damage/s. "
                      f"Best modeled gain per $1,000 spent (+{per_cash:.1f} damage/s) if every projectile connects.", e)
        for c in e["changes"]:
            if c["ability"]:
                continue
            stat = c["stat"]
            gain = c["to"] - c["from"]
            if stat == "Interval (s)":
                gain = c["ratePercent"]
                stat = "Firing rate"
            if gain <= 0:
                continue
            if c["attack"] in ("Support", "Economy", "Control"):
                if stat in ("Batches per round", "Cash per batch", "Combined round income"):
                    continue
                if stat in ("Full bank alert", "Automatic withdrawal", "Radar Scanner", "Grow Blocker"):
                    reason = stat + " enabled."
                else:
                    reason = f'{stat} {c["from"]:g} → {c["to"]:g}'
                offer(stat, gain, reason, e)
                if stat == "Batch income per round" and e["extra"] > 0:
                    offer("Fast payback", gain / e["extra"],
                          f'Extra batch income recovers the upgrade cost in {e["extra"] / gain:.1f} rounds at full collection.', e)
                continue
            if stat not in ("Damage", "Pierce", "Child pierce", "Firing rate", "Damage per tick", "Projectiles") and not stat.endswith((" bonus", " multiplier")):
                continue
            reason = f'{c["attack"]} · {c["stat"].lower()} {c["from"]:g} → {c["to"]:g}'
            if stat == "Firing rate":
                reason += f" (+{gain:g}% rate)"
            offer(stat + " · " + c["attack"], gain, reason, e)
    return [entry for _, entry in goals.values()]


# These effects change with placement or the other towers on the map. Attach
# them only when the decoded tier and localized upgrade name agree.
CONTEXT = {
    "Heli Pilot": {
        "Quad Darts": ("Dart volley", "Add a second pair of darts for a four-dart volley. Best when both pairs connect."),
        "Pursuit": ("Automatic tracking", "Let the Heli follow Bloons automatically when manual flight is impractical."),
        "Bigger Jets": ("Repositioning", "Move between separated lanes more quickly."),
        "Faster Darts": ("Fast targets", "Shorten dart flight time when shots have to travel farther."),
    },
    "Desperado": {
        "Quickdraw": ("Distant targets", "Place Desperado away from the track to exploit faster shots at distance."),
        "Standoff": ("Sparse waves", "Fewer Bloons in range improve attack speed. Favor isolated targets."),
        "Eagle Eye": ("Camo access", "Pick up native Camo detection without relying on a Village."),
        "Bullseye": ("Long-range critical hits", "Critical hit chance improves at distance. Avoid assuming every shot crits."),
        "Wanderer": ("Isolated placement", "Keep non-Wanderers outside weapon range to retain the five firing-rate stacks."),
        "Nomad": ("Dense waves", "Attack speed increases with crowd size. The additional life-loss effect requires a leak."),
    },
    "Glue Gunner": {
        "Glue Soak": ("Layer coverage", "Keep glue on the layers underneath when other towers pop the outer layer."),
        "Corrosive Glue": ("Damage over time", "Give glued targets time to take damage before they leave the track."),
        "Glue Splatter": ("Clustered targets", "Spread glue across nearby Bloons in a group."),
        "Stickier Glue": ("Duration", "Keep glue active longer on long stretches of track."),
        "Stronger Glue": ("Slow", "Slow susceptible targets further so nearby towers have more time to attack."),
    },
    "Beast Handler": {
        "Piranha": ("Water coverage", "Use a nearby pool for a separate fish attack. Requires water."),
        "Barracuda": ("Water knockback", "Upgrade the fish for knockback and multi-layer hits near water."),
        "Microraptor": ("Land coverage", "Add a short-range land attack at a nearby bend."),
        "Adasaurus": ("Lead coverage", "The dinosaur can hit Lead within its short reach."),
        "Gyrfalcon": ("Repositioning", "Use the bird to move eligible Bloons toward a drop-off point."),
        "Horned Owl": ("Bird detection", "The bird can detect Camo and grab Ceramic Bloons. Other beasts keep their own filters."),
    },
}


def contextual(tower, main, effects, upgrades):
    result = []
    for e in effects:
        tier = "-".join(b if a == "0" else "0" for a, b in zip(main.split("-"), e["build"].split("-")))
        name = upgrades.get((tower, tier))
        if name in CONTEXT.get(tower, {}):
            goal, reason = CONTEXT[tower][name]
            result.append({"build": e["build"], "goal": goal, "reason": reason,
                           "confidence": "Limited", "basis": name})
    return result


def analyze(tables):
    attacks = attack_stats(tables)
    upgrades = {(r["Tower"], r["Build"]): r["Name"] for r in tables.get("Upgrades", [])}
    unit_map = {(r["Tower"], r["Build"]): r["Units"] for r in tables.get("BuildDetails", [])}
    capacity = {key: a["benchmark"]["capacity"] for key, rows in attacks.items() for a in rows
                if "capacity" in a.get("benchmark", {})}
    models = {(r["Owner"], r["Build"]): r for r in tables["Mechanics"]}
    towers = defaultdict(dict)
    for row in tables["BuildReview"]:
        towers[row["Tower"]][row["Build"]] = row
    stats, comparisons, suggestions = [], [], []
    for tower, builds in towers.items():
        for code in builds:
            stats.append({"Tower": tower, "Build": code, "Attacks": attacks[tower, code],
                          "Units": unit_map.get((tower, code), [])})
        for main in main_codes():
            if main not in builds:
                continue
            base = models[tower, main]
            effects = []
            for code in options(main, builds)[1:]:
                model = models[tower, code]
                changes, unmatched = compare_stats(attacks[tower, main], attacks[tower, code])
                props = {k: [v, model["Base"][k]] for k, v in base["Base"].items()
                         if v != model["Base"][k]}
                effects.append({
                    "build": code,
                    "extra": builds[code]["EstimatedTotal"] - builds[main]["EstimatedTotal"],
                    "range": round(builds[code]["Range"] - builds[main]["Range"], 4),
                    "changes": changes, "properties": props, "unmatched": unmatched,
                    "throughput": [capacity[tower, main], capacity[tower, code]]
                    if not unmatched and (tower, main) in capacity and (tower, code) in capacity else None,
                    "notes": [n for n in model["Notes"] if n not in base["Notes"]],
                    "offense": any(v == "Pass" for v in model["Base"].values()),
                    "review": unmatched or ("Pass" not in model["Base"].values() and tower not in ("Banana Farm", "Monkey Village"))
                              or any("Review" in m["Base"].values() for m in (base, model))
                              or any(old == "Pass" for old, new in props.values()),
                })
            key = {"Tower": tower, "Build": main}
            comparisons.append({**key, "Effects": effects})
            choices = suggest(effects)
            choices.extend(contextual(tower, main, effects, upgrades))
            suggestions.append({**key, "Choices": choices})
    return {"AttackStats": stats, "CrosspathEffects": comparisons, "CrosspathSuggestions": suggestions}


def signature(builds, main):
    # Ignore IDs, artwork, and editorial text when flagging saved decisions.
    evidence = [{k: builds[code].get(k) for k in ("total", "range", "base", "attacks", "notes", "support", "mk", "triggered", "capabilities")}
                for code in builds[main]["options"]]
    return hashlib.sha256(json.dumps(evidence, sort_keys=True).encode()).hexdigest()
