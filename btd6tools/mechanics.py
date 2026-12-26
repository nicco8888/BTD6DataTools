"""Version-scoped damage screening. Never promote computed results to playtests."""

from collections import Counter, defaultdict

# The properties are simultaneous requirements on one positive damage path.
TARGETS = {
    "Red": (0, False), "Camo": (0, True), "Lead": (1, False),
    "Black": (2, False), "White": (4, False), "Zebra": (6, False),
    "Purple": (8, False), "Frozen": (16, False), "Glass": (64, False),
    "DDT": (3, True),
}
TOWER_SETS = {1: "Primary", 2: "Military", 4: "Magic", 8: "Support"}
KNOWLEDGE = {
    "HardTacks": 16, "HotMagic": 16, "StrikeDownTheFalse": 8,
    "BionicAugmentation": 0,
}
NOTICE = (
    "Pass means a damage path clears the modeled checks. Blocked applies only "
    "to the recorded paths. Review means missing or conditional evidence. "
    "These results do not establish in-game performance."
)


def modifiers(owner, code, category):
    if code == "paragon" or "-" not in code:
        return []
    top, middle, _ = map(int, code.split("-"))
    keys = []
    if owner == "Tack Shooter":
        keys.append("HardTacks")
    if category == "Magic":
        keys.append("HotMagic")
    if owner == "Super Monkey" and top == 3:
        keys.append("StrikeDownTheFalse")
    if owner == "Boomerang Monkey" and middle in (4, 5):
        keys.append("BionicAugmentation")
    return keys


# For these attacks the blast is the primary damage carrier. Match both the
# creation behavior and child projectile so unrelated splashes stay conditional.
BLASTS = {
    "Bomb Shooter": (323193, "Explosion"),
    "Alchemist": (296290, "AcidSplash"),
    "Mermonkey": (352970, "TridentAOE"),
    "Mortar Monkey": (296290, "Explosion"),
    "Dartling Gunner": (352970, "Blast"),
    "StrikerJones": (323193, "BaseExplosion"),
    "AdmiralBrickell": (296290, "BaseProjectileAOE"),
    "Ninja Monkey": (323193, "Explosion"),
}


def restrictions(row, info, active):
    chain = row["Reference chain"].split(" / ")
    owner = row["Owner"]
    projectiles = [part for part in chain if part.startswith("ProjectileModel_")]
    main = not active and info["attack"] in ("AttackModel_Attack_", "AttackModel_BaseAttack_")
    carrier = BLASTS.get(owner)
    if owner == "Bomb Shooter" and projectiles[:1] == ["ProjectileModel_Recursive"]:
        carrier = (296290, "Explosion")
    blast = bool(main and carrier and len(projectiles) == 2
                 and info["triggers"] == [carrier[0]]
                 and projectiles[-1] == "ProjectileModel_" + carrier[1])
    frag = (main and owner == "Bomb Shooter" and info["triggers"] == [323193]
            and projectiles == ["ProjectileModel_Projectile", "ProjectileModel_Frag"]
            and "CreateProjectileOnContactModel_frag" in chain)
    # Scope assumptions to the main shot, an in-range target, unobstructed
    # terrain and a fresh target. Never disable these blocks for other attacks.
    assumed = {}
    if main and len(projectiles) == 1 and row["Kind"] == "Hit":
        if owner in ("Sniper Monkey", "Desperado", "Ezili"):
            assumed[327821] = "visible target in direct line of fire"
        if owner == "Monkey Sub" and row["Build or level"][0] in "012":
            assumed[341795] = "surfaced, target within the Sub's own range"
    if owner == "Mortar Monkey" and blast:
        assumed[313561] = "target in the shell's blast area"
    if info["attack"] == "AttackModel_Attack Wall of Fire_":
        assumed[353554] = "on-track target"
    glue = (main and owner == "Glue Gunner" and row["Kind"] == "Periodic"
            and "AddBehaviorToBloonModel_GlueDot" in chain and len(projectiles) == 1)
    if glue:
        assumed[338663] = "fresh target without existing glue, enough time for a tick"
    assumptions = sorted({assumed[v] for v in info["filterTypes"].values() if v in assumed})
    reasons = []
    if any(v not in assumed and k not in info["excluded"] for k, v in info["filterTypes"].items()):
        reasons.append("unresolved target or collision filter")
    if not info["attack"]:
        reasons.append("indirect attack")
    if row["Kind"] == "Periodic" and not glue:
        reasons.append("dependent periodic damage")
    if len(projectiles) > 1 and not (blast or frag):
        reasons.append("secondary projectile")
    if frag:
        assumptions.append("bomb makes contact and a sharp fragment reaches the target")
    if blast:
        assumptions.append("primary blast reaches target")
    return reasons, assumptions


def path_record(row, evidence, info, ability_ids):
    chain = list(map(int, row["ID chain"].split(" / ")))
    abilities = [i for i in chain if i in ability_ids]
    if bool(abilities) != (row["Scope"] == "Ability-linked"):
        raise ValueError("Ability ownership mismatch for " + row["ID chain"])
    owner = row["Owner"]
    camo = evidence["Camo"]
    reason = "filters"
    if owner == "Ninja Monkey" and camo == "Review":
        camo, reason = "Open", "native Ninja detection"
    if owner == "Spike Factory" and "ProjectileModel_Projectile" in row["Reference chain"]:
        camo, reason = "Open", "track contact, no target lock required"
    reasons, assumptions = restrictions(row, info, abilities)
    return {
        "effect": chain[-1], "attack": info["attack"], "mask": row["Blocked mask"],
        "target": evidence["Target filter"], "collision": evidence["Collision filter"],
        "camo": camo, "camoBasis": reason, "ability": abilities[0] if abilities else None,
        "filters": info["filters"], "conditional": bool(reasons),
        "filterTypes": info["filterTypes"], "triggers": info["triggers"],
        "excludedTags": sorted(set(info["excluded"].values())),
        "review": reasons, "assumptions": assumptions,
        "wallTarget": info["wallTarget"],
    }


def screen(path, mask, camo, remove=0, detection=False, target=None):
    tags = {"DDT": {"Ddt", "Moabs"}, "Camo": {"Red"}, "Frozen": {"Red"},
            "Zebra": {"Zebra", "Ice"}, "White": {"White", "Ice"}}
    excluded = set(path.get("excludedTags", []))
    if excluded & tags.get(target, {target}):
        return "Blocked", "excluded target tag"
    if camo and "Camo" in excluded:
        return "Blocked", "excluded Camo tag"
    blocked = path["mask"] & mask & ~remove
    if blocked:
        return "Blocked", f"immune property bits {blocked}"
    if excluded - {"Moabs", "Bad", "Boss", "Miniboss", "Golden", "Rock", "Ddt"}:
        return "Review", "additional target tag"
    if camo and not detection:
        if path["camo"] != "Open":
            return path["camo"], "Camo " + path["camoBasis"]
    if path["conditional"]:
        return "Review", ", ".join(path.get("review", [])) or "dependent effect"
    return "Pass", path["camoBasis"] if camo and not detection else "compatible mask"


def combine(states):
    if "Pass" in states:
        return "Pass"
    if not states or "Review" in states:
        return "Review"
    return "Blocked"


def evaluate(row, target, *, camo=False, frozen=False, knowledge=(), village=None,
             ability=None, explain=False):
    """Evaluate one target. Ability selection isolates its linked damage paths."""
    if target not in TARGETS:
        raise ValueError("Unknown target " + target)
    if village not in (None, "radar", "mib"):
        raise ValueError("Unsupported Village scenario")
    if village and row["Build"] == "paragon":
        raise ValueError("Village buffs are not modeled for Paragons")
    unsupported = set(knowledge) - set(row["Knowledge"])
    if unsupported:
        raise ValueError("Knowledge not modeled for this build: " + ", ".join(sorted(unsupported)))
    selected = None
    if ability is not None:
        selected = next((a for a in row["Abilities"] if a["id"] == ability), None)
        if not selected:
            raise ValueError("No matching ability ID on this build")
    mask, native_camo = TARGETS[target]
    if frozen:
        mask |= 16
    remove = 0
    for key in knowledge:
        remove |= KNOWLEDGE[key]
    if village == "mib":
        remove |= 1 | 2 | 4 | 8 | 16
    # Turbo Charge modifies the ordinary attack instead of spawning a new hit.
    turbo = selected and selected["name"] in ("Turbo Charge", "Perma Charge")
    detection = bool(village or (turbo and "BionicAugmentation" in knowledge))
    scope = None if turbo else ability
    paths = []
    states = []
    for p in row["Paths"]:
        if p["ability"] != scope:
            continue
        state, why = screen(p, mask, camo or native_camo, remove, detection, target)
        states.append(state)
        if explain:
            paths.append({**p, "result": state, "reason": why})
    result = combine(states)
    if not explain:
        return result
    return {
        "result": result, "target": target, "requiredMask": mask,
        "requiresCamo": camo or native_camo, "village": village,
        "knowledge": sorted(knowledge), "ability": selected, "paths": paths,
        "notes": row["Notes"], "notice": NOTICE,
    }


def summarize(row, **options):
    return {key: evaluate(row, key, **options) for key in TARGETS}


def analyze(tables, route_info, tower_sets):
    """Join by entity and effect ID. File order may change between extractions."""
    evidence = {
        (e["Owner"], e["Build or level"], e["Scope"], e["Effect ID"]): e
        for e in tables["FilterEvidence"]
    }
    if len(evidence) != len(tables["FilterEvidence"]):
        raise ValueError("Ambiguous filter evidence")
    links = defaultdict(dict)
    for a in tables["AbilityLinks"]:
        links[a["Owner"], a["Build or level"]][a["ID"]] = a["Ability"]
    paths = defaultdict(list)
    for route in tables["DamagePaths"]:
        if route["Damage field"] <= 0:
            continue
        key = route["Owner"], route["Build or level"]
        effect = int(route["ID chain"].split(" / ")[-1])
        ref = (*key, route["Scope"], effect)
        paths[key].append(path_record(route, evidence.pop(ref), route_info[ref], links[key]))
    if evidence:
        raise ValueError("Unmatched filter evidence")
    rows = []
    entities = [(r["Tower"], r["Build"], TOWER_SETS[tower_sets[r["Model"]]])
                for r in tables["BuildReview"]]
    entities += [(r["Hero"], str(r["Level"]), "Hero") for r in tables["Heroes"]]
    for owner, code, category in entities:
        key = owner, code
        notes = []
        if owner == "Wizard Monkey" and code != "paragon" and any(p["wallTarget"] for p in paths[key]):
            notes.append("Guided Magic enables Wall of Fire targeting.")
        if not paths[key]:
            notes.append("No positive damage path found. Support and indirect effects need review.")
        if owner == "Spike Factory":
            notes.append("Spike contact with Camo does not grant Camo detection.")
        if code == "paragon":
            notes.append("Paragon support and degree effects are excluded.")
        row = {
            "Owner": owner, "Build": code, "Category": category,
            "Paths": paths[key], "Notes": notes, "Knowledge": modifiers(owner, code, category),
            "Abilities": [{"id": i, "name": name} for i, name in sorted(links[key].items())],
        }
        row["Base"] = summarize(row)
        row["Support"] = {}
        if code != "paragon":
            for village in ("radar", "mib"):
                row["Support"][village] = changes(row, village=village)
        row["KnowledgeChanges"] = {
            k: changes(row, knowledge=[k]) for k in row["Knowledge"]
            if k != "BionicAugmentation"
        }
        for ability in row["Abilities"]:
            ability["results"] = summarize(row, ability=ability["id"])
            if "BionicAugmentation" in row["Knowledge"]:
                ability["withBionicAugmentation"] = summarize(
                    row, ability=ability["id"], knowledge=["BionicAugmentation"]
                )
        rows.append(row)
    if sum(len(r["Paths"]) for r in rows) != len(tables["FilterEvidence"]):
        raise ValueError("Damage path ownership mismatch")
    return rows


def changes(row, **options):
    return {k: v for k, v in summarize(row, **options).items() if v != row["Base"][k]}


def audit(rows):
    causes = Counter()
    for row in rows:
        paths = [p for p in row["Paths"] if p["ability"] is None]
        for key, state in row["Base"].items():
            if state != "Review":
                continue
            reasons = set()
            for path in paths:
                outcome, why = screen(path, *TARGETS[key], target=key)
                if outcome == "Review":
                    reasons.update(why.split(", "))
            causes.update(reasons or {"no ordinary damage path"})
    return {
        "reviewReasons": causes,
        "reviewCounting": "A target can have several reasons. Each reason counts once per target and build.",
        "towers": sum(r["Category"] != "Hero" for r in rows),
        "heroLevels": sum(r["Category"] == "Hero" for r in rows),
        "damagePaths": sum(len(r["Paths"]) for r in rows),
        "abilities": sum(len(r["Abilities"]) for r in rows),
        "baseTotals": Counter(v for r in rows for v in r["Base"].values()),
        "byTarget": {target: Counter(r["Base"][target] for r in rows) for target in TARGETS},
        "notice": NOTICE,
    }


def compare_trials(rows, trials):
    index = {(r["Owner"], r["Build"]): r for r in rows}
    results = []
    for i, trial in enumerate(trials, 1):
        row = index.get((trial["owner"], trial["build"]))
        hit = trial["damage"]
        options = trial.get("options", {})
        if row is None or not isinstance(hit, bool):
            raise ValueError(f"Invalid owner, build or damage in trial {i}")
        if set(options) - {"camo", "frozen", "knowledge", "village", "ability"}:
            raise ValueError(f"Unsupported conditions in trial {i}")
        if any(not isinstance(options.get(k, False), bool) for k in ("camo", "frozen")):
            raise ValueError(f"Invalid property flag in trial {i}")
        predicted = evaluate(row, trial["target"], **options)
        status = "Review" if predicted == "Review" else (
            "Match" if (predicted == "Pass") == hit else "Conflict"
        )
        results.append({"trial": i, "predicted": predicted, "damage": hit, "status": status})
    return results


def validate(tables, loc):
    """Compare selected interpretations to separate model fields and English text."""
    rows = {(r["Owner"], r["Build"]): r for r in tables["Mechanics"]}
    upgrades = {(r["Tower"], r["Build"]): r for r in tables["Upgrades"]}
    knowledge = {r["ID"]: r for r in tables["Knowledge"]}
    bloons = {r["ID"]: r for r in tables["Bloons"]}
    checks = []

    def check(name, source, expected, actual):
        checks.append({
            "Check": name, "Source": source, "Expected": str(expected),
            "Actual": str(actual), "Status": "Match" if actual == expected else "Review",
        })

    for target, model in (("Red", "Red"), ("Camo", "RedCamo"), ("Lead", "Lead"),
                          ("Black", "Black"), ("White", "White"), ("Purple", "Purple"),
                          ("Zebra", "Zebra"), ("Glass", "GlassBloon"), ("DDT", "DdtCamo")):
        record = bloons[model]
        check("Properties " + target, model, TARGETS[target],
              (record["Properties"], "Camo" in record["Tags"].split(" / ")))
    for owner, code, target in [
        ("Dart Monkey", "0-0-2", "Camo"), ("Dart Monkey", "4-0-0", "Lead"),
        ("Wizard Monkey", "0-0-2", "Camo"), ("Super Monkey", "0-0-2", "Camo"),
        ("Spike Factory", "2-0-0", "Lead"), ("Spike Factory", "2-0-0", "Frozen"),
        ("Boomerang Monkey", "0-0-2", "Lead"), ("Boomerang Monkey", "0-0-2", "Frozen"),
        ("Sniper Monkey", "1-0-0", "Lead"), ("Sniper Monkey", "1-0-0", "Frozen"),
        ("Sniper Monkey", "0-1-0", "Camo"), ("Mortar Monkey", "0-0-1", "Camo"),
        ("Monkey Sub", "0-2-0", "Lead"), ("Monkey Sub", "0-2-0", "Frozen"),
    ]:
        desc = upgrades[owner, code]["Description"]
        value = rows[owner, code]["Base"][target] if target in desc else "Text changed"
        check(f"{owner} {code} {target}", desc, "Pass", value)
    ninja = loc.get("NinjaMonkey Description", "")
    check("Ninja native detection", ninja, "Pass",
          rows["Ninja Monkey", "0-0-0"]["Base"]["Camo"] if "Camo" in ninja else "Text changed")
    for key, mask in KNOWLEDGE.items():
        if mask:
            check(key + " mask", knowledge[key]["Description"], mask,
                  knowledge[key]["Removed mask candidate"])
    for (owner, code), row in rows.items():
        if code == "0-0-0":
            label = loc.get(owner.replace(" ", "") + " Short Description")
            if label and label.endswith(" Monkey"):
                check("Class " + owner, label, label.removesuffix(" Monkey"), row["Category"])
        if owner != "Wizard Monkey" or code == "paragon":
            continue
        top, middle, _ = map(int, code.split("-"))
        if middle >= 2:
            check("Wall of Fire " + code, "Wall of Fire targeting behavior block 351923",
                  top > 0, any(p["wallTarget"] for p in row["Paths"]))
    return checks
