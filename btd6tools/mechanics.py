"""Version-scoped damage screening. Never promote computed results to playtests."""

from collections import Counter, defaultdict
from . import references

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
    "to the recorded paths. Conditional means a documented effect must already be active. "
    "Supported means a modeled buff changes a blocked check to Pass. Review means missing evidence. "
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
        if owner == "Monkey Sub" and row["Build or level"] != "paragon":
            assumed[341795] = "surfaced, target within the Sub's own range"
    if owner == "Mortar Monkey" and blast:
        assumed[313561] = "target in the shell's blast area"
    if info["attack"] == "AttackModel_Attack Wall of Fire_":
        assumed[353554] = "on-track target"
    glue = (main and owner == "Glue Gunner" and row["Kind"] == "Periodic"
            and "AddBehaviorToBloonModel_GlueDot" in chain and len(projectiles) == 1)
    if glue:
        assumed[338663] = "fresh target without existing glue, enough time for a tick"
    notes = []
    code = row["Build or level"]
    indirect = not info["attack"]
    if not active:
        if owner == "Monkey Sub" and "PreEmptiveStrikeProjectile" in row["Reference chain"] and info.get("moabOnly"):
            assumed[313561] = "automatic entrance missile reaches its target"
            assumed[327821] = "automatic entrance missile"
            assumed[318825] = "MOAB-class entrance missile"
            if " / ProjectileModel_TargetDamage / DamageModel_" in row["Reference chain"]:
                indirect = False
                blast = True
        if owner == "Monkey Buccaneer" and code == "paragon" and info["attack"].startswith("AttackModel_Turret"):
            assumed[348392] = "target within the firing arc of a ship turret"
            blast = projectiles == ["ProjectileModel_Projectile", "ProjectileModel_Explosion"] and info["triggers"] == [323193]
        if owner == "Monkey Buccaneer" and code == "paragon" and "BuccaneerParagonPlane" in chain and info["attack"] == "AttackModel_Attack_":
            blast = True
            notes.append("deployed aircraft reaches the target")
        if owner == "Engineer Monkey" and "SentryParagon" in chain and info["attack"] == "AttackModel_Attack_" and len(projectiles) == 2:
            blast = True
            notes.append("deployed sentry reaches the target")
        if owner == "Ice Monkey" and "Ice:Regular:Shards" in chain:
            assumed[334573] = "fresh carrier without existing Brittle"
            assumed[334675] = "eligible carrier freezes before popping"
        if owner in ("Monkey Ace", "Monkey Buccaneer") and "Anti-MoabMissile" in info["attack"] and info.get("moabOnly") and set(info["filterTypes"].values()) == {318825}:
            assumed[318825] = "missile launches against MOAB-class targets"
        if (owner == "Sniper Monkey" and code == "paragon"
                and info["attack"] == "AttackModel_Attack_SniperParagonAttack"
                and projectiles == ["ProjectileModel_Projectile"]):
            assumed[327821] = "visible target in direct line of fire"
        if owner == "Glue Gunner" and main and projectiles[:1] == ["ProjectileModel_Projectile"]:
            assumed[338663] = "fresh target without existing glue"
            if glue:
                assumed[338663] += ", enough time for a tick"
        if owner == "Etienne" and "Drone" in chain:
            assumed[368734] = "drone attacking within Etienne's radius"
        if owner == "Ice Monkey" and main and projectiles[-1:] == ["ProjectileModel_BaseProjectile"]:
            assumed[334573] = "fresh target without an existing Brittle effect"
            assumed[334675] = "target is not already frozen"
            if projectiles[0] == "ProjectileModel_Cryo" and info["triggers"] == [323193]:
                blast = True
        if owner == "Silas" and main and "Type 370506" in chain and projectiles == [
                "ProjectileModel_BaseProjectile", "ProjectileModel_Explosion"]:
            blast = True
        if owner == "Etienne" and "UCAVPerma" in chain and "ProjectileModel_UCAVMissile" in chain:
            blast = info["triggers"] == [323193] and projectiles[-1:] == ["ProjectileModel_Explosion"]
        if owner == "Quincy" and int(code) >= 7 and projectiles == [
                "ProjectileModel_ExplodingProjectile", "ProjectileModel_Explosion"]:
            blast = info["triggers"] == [296290]
            notes.append("exploding arrow every second shot" if int(code) >= 17 else "exploding arrow every third shot")
        if owner == "AdmiralBrickell" and info["attack"] == "AttackModel_AttackSeaMine_" and projectiles == [
                "ProjectileModel_SeaMineThrowing", "ProjectileModel_SeaMineSet",
                "ProjectileModel_SeaMineSeeking", "ProjectileModel_Explosion"]:
            blast = info["triggers"] == [323193, 296290]
            assumed[313561] = "deployed sea mine acquires a target in range"
        if owner == "Beast Handler" and main and projectiles == [
                "ProjectileModel_Projectile", "ProjectileModel_Explosion", "ProjectileModel_ThrashingProjectileExplosion"]:
            blast = "Piranha" in chain and "Type 364903" in chain
            notes.append("target inside thrashing radius during an active grab")
        if owner == "Monkey Ace" and "SpectreAttack" in info["attack"] and projectiles[-1:] == ["ProjectileModel_BombExplosion"]:
            blast = info["triggers"] == [323193]
        if owner == "Bomb Shooter" and code == "paragon" and "ParagonAttack" in info["attack"]:
            blast = projectiles == ["ProjectileModel_Recursive", "ProjectileModel_Explosion"] and info["triggers"] == [296290]
        if owner == "Beast Handler" and main and len(projectiles) == 2:
            if ("Piranha" in chain and info["triggers"] == [296290] and projectiles[-1] == "ProjectileModel_Explosion"
                    or ("Microraptor" in chain or code == "0-0-0") and info["triggers"] == [323193]
                    and projectiles[-1] == "ProjectileModel_Splash"):
                blast = True
                assumed[327821] = "beast placed with a clear shot in range"
        if owner == "Skywarden" and "Type 362038" in chain and projectiles[-1:] == ["ProjectileModel_Explosion"]:
            blast = info["attack"] == "AttackModel_Attack_SkywardenAttack" and len(projectiles) == 2
        if owner == "Monkey Sub" and projectiles == ["ProjectileModel_Pulse"] and code[0] in "45":
            indirect = False
            notes.append("submerged reactor pulse on a fresh target inside the radius")
        if owner == "Bloonscrapper" and projectiles == ["ProjectileModel_ShredHitProjectile"] and "Type 364948" in chain:
            indirect = False
            notes.append("ordinary Bloon successfully pulled into the shredder")
        if owner == "Engineer Monkey" and "SentryBoom" in chain and projectiles[-1:] == ["ProjectileModel_Explosion"]:
            blast = info["triggers"] == [323193]
            assumed[313561] = "deployed explosive sentry in range"
        if owner == "Monkey Buccaneer" and main and projectiles == ["ProjectileModel_Projectile", "ProjectileModel_Explosion"]:
            blast = info["triggers"] == [323193]
        if owner == "Heli Pilot" and "BallisticMissile" in info["attack"] and projectiles[-1:] == ["ProjectileModel_Explosion"]:
            blast = info["triggers"] == [323193]
        if owner == "Monkey Ace" and "PineappleBombs" in info["attack"] and projectiles[-1:] == ["ProjectileModel_Explosion"]:
            blast = info["triggers"] == [296290]
            assumed[313561] = "pineapple lands on the track near the target"
        if owner == "Rosalia" and "ProjectileModel_GrenadeProjectile" in chain and projectiles[-1:] == ["ProjectileModel_Explosion"]:
            blast = info["triggers"] == [323193]
        if owner == "CaptainChurchill" and "CreateProjectileOnExhaustPierceModel_MainProjectileCPOEP" in chain:
            blast = projectiles[-1:] == ["ProjectileModel_Explosion"]
            notes.append("shell exhausts its pierce near the target")
    assumptions = sorted({assumed[v] for v in info["filterTypes"].values() if v in assumed} | set(notes))
    reasons = []
    # A damage-type filter fully covered by this hit's mask adds no new immunity.
    covered = {k for k, mask in info.get("damageFilters", {}).items()
               if mask and mask & row["Blocked mask"] == mask}
    if owner == "Ice Monkey" and main and projectiles[:1] == ["ProjectileModel_Cryo"]:
        covered.update(map(str, info.get("emptyTags", ())))
    # A type filter can only affect the properties it tests. Its behavior
    # on a matching target may depend on a linked damage model.
    if any(v not in assumed and k not in info["excluded"] and k not in covered
           and not (0 < info.get("damageFilters", {}).get(k, 0) <= 127)
           for k, v in info["filterTypes"].items()):
        reasons.append("unresolved target or collision filter")
    if indirect:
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
    if (owner == "Desperado" and evidence["Target filter"] == "Open"
            and row["Build or level"][2] in "12345" and camo == "Review"
            and info["attack"] in ("AttackModel_Attack_", "AttackModel_AttackRifle_")):
        camo, reason = "Open", "Eagle Eye and open attack targeting"
    if owner == "Spike Factory" and "ProjectileModel_Projectile" in row["Reference chain"]:
        camo, reason = "Open", "track contact, no target lock required"
    reasons, assumptions = restrictions(row, info, abilities)
    uncertain = 0
    for mask in info.get("damageFilters", {}).values():
        if 0 < mask <= 127:
            uncertain |= mask & ~row["Blocked mask"]
    chain_text = row["Reference chain"]
    condition = None
    refs = []
    moab_only = False
    if not abilities:
        if owner in ("Monkey Ace", "Monkey Buccaneer") and "Anti-MoabMissile" in info["attack"] and info.get("moabImpact"):
            moab_only = True
            assumptions.append("MOAB-class filter on the explosion itself")
        if owner == "AdmiralBrickell" and info["attack"] == "AttackModel_AttackSeaMine_" and " / ProjectileModel_SeaMineSeeking / DamageModel_SeaMineSeeking_" in chain_text and set(info["filterTypes"].values()) == {313561}:
            # The seeking object's hit differs from the later explosion.
            # Keep it conditional even with confirmed mine detection.
            condition = "a deployed sea mine's seeking projectile makes contact with the target"
        if owner == "Monkey Village" and row["Build or level"][0] == "5" and chain_text.endswith(" / ProjectileModel_Projectile / DamageModel_Projectile_") and camo == "Review" and not info["filters"]:
            camo, reason = "Open", "Primary Expertise ballista's own detection"
            refs.append("village")
        if owner == "Sniper Monkey" and row["Build or level"] == "paragon" and info["attack"] == "AttackModel_Attack_SniperParagonAttack" and chain_text.endswith(" / ProjectileModel_Projectile / DamageModel_Projectile_") and camo == "Review":
            camo, reason = "Open", "S.P.I.D.E.R. main shot detection"
            refs.append("sniper")
        if owner == "AdmiralBrickell" and int(row["Build or level"]) >= 7 and info["attack"] == "AttackModel_AttackSeaMine_" and camo == "Review":
            camo, reason = "Open", "level 7 mine detection"
            refs.append("brickell")
        if owner == "Monkey Sub" and "PreEmptiveStrikeProjectile" in chain_text and info.get("moabOnly"):
            if chain_text.endswith(" / ProjectileModel_TargetDamage / DamageModel_TargetDamage_"):
                camo, reason = "Open", "automatic MOAB entrance missile bypasses detection"
                moab_only = True
                refs.append("sub")
        if owner == "Monkey Buccaneer" and row["Build or level"] == "paragon" and info["attack"].startswith("AttackModel_Turret") and not reasons:
            if camo == "Review":
                camo, reason = "Open", "Navarch turret detection"
            refs.append("navarch")
        if owner == "Silas" and "SilasIceFragmentsModel_IceFragments" in chain_text:
            condition = "an Ice Monkey in Silas's range attacks and its granted fragment reaches the target"
            refs.append("silas")
        if owner == "Corvus" and " / Trample / ProjectileModel_Trample / " in chain_text:
            condition = "Trample is manually cast and crosses the target"
            refs.append("corvus")
        if owner == "Ice Monkey" and "Ice:Regular:Shards" in chain_text and reasons == ["secondary projectile"]:
            condition = "an eligible frozen Bloon pops and its shard reaches a nearby target"
        if owner == "Desperado" and "DesertPhantomFireExplode" in chain_text and reasons == ["secondary projectile"]:
            condition = "a shrapnel-marked Bloon triggers the chain explosion near the target"
        if owner == "Boomerang Monkey" and "Dot:BoomerangMoabRicochet" in chain_text:
            condition = "a MOAB-class target has received Glaive Lord's tearing effect"
            moab_only = True
        if owner == "Sauda" and "BloonModel_Bleed" in chain_text and reasons == ["dependent periodic damage"]:
            condition = "Sauda has already applied bleed and a tick occurs"
        if owner == "Wizard Monkey" and "Attack Dragon's Breath" in chain_text and reasons == ["dependent periodic damage"]:
            condition = "Dragon's Breath has already applied burn and a tick occurs"
        if owner == "Corvus" and "ProjectileModel_Lightning" in chain_text and reasons == ["secondary projectile"]:
            condition = "the spirit's projectile exhausts its pierce and creates lightning near the target"
    if not abilities and reasons == ["dependent periodic damage"]:
        if owner == "Mortar Monkey" and chain_text.endswith(" / Dot:Mortar"):
            condition = "Burny Stuff has already applied and ticks on the target"
    if not abilities and reasons == ["secondary projectile"]:
        if owner == "Skywarden" and "ChilledModel_ChilledModel / ProjectileModel_IceShard" in chain_text:
            condition = "a shard from a chilled Bloon reaches the target"
        elif owner == "Wizard Monkey" and info["attack"] == "AttackModel_Attack Fireball_" and "ProjectileModel_Explosion" in chain_text:
            condition = "a nearby Fireball has detonated and its blast reaches the target"
        elif owner == "Glue Gunner" and "Glue:Linger / ProjectileModel_Linger" in chain_text:
            condition = "a lingering glue projectile reaches the target"
    if owner == "Bloonscrapper" and not abilities and "Type 364948 / ProjectileModel_ShredHitProjectile" in row["Reference chain"]:
        camo, reason = info.get("carrierCamo") or "Review", "suction targeting filters"
    if owner == "Monkey Sub" and "SubmergeEffectModel_" in row["Reference chain"] and not abilities:
        camo, reason = "Open", "submerged detection within reactor radius"
    if (owner == "Beast Handler" and "GyrfalconPatternModel_" in row["Reference chain"]
            and row["Build or level"][-1] in "2345" and camo == "Review"):
        camo, reason = "Open", "Horned Owl detection, bird attack only"
    return {
        "effect": chain[-1], "attack": info["attack"], "mask": row["Blocked mask"],
        "target": evidence["Target filter"], "collision": evidence["Collision filter"],
        "camo": camo, "camoBasis": reason, "ability": abilities[0] if abilities else None,
        "filters": info["filters"], "conditional": bool(reasons),
        "filterTypes": info["filterTypes"], "triggers": info["triggers"],
        "excludedTags": sorted(set(info["excluded"].values())),
        "review": reasons, "assumptions": assumptions,
        "uncertainMask": uncertain, "condition": condition,
        "moabOnly": moab_only, "references": references.evidence(refs),
        "wallTarget": info["wallTarget"],
        "requiresThawed": 334675 in info["filterTypes"].values() and owner == "Ice Monkey",
        "shred": owner == "Bloonscrapper" and "ProjectileModel_ShredHitProjectile" in row["Reference chain"],
    }


def screen(path, mask, camo, remove=0, detection=False, target=None):
    tags = {"DDT": {"Ddt", "Moabs"}, "Camo": {"Red"}, "Frozen": {"Red"},
            "Zebra": {"Zebra", "Ice"}, "White": {"White", "Ice"}}
    excluded = set(path.get("excludedTags", []))
    if path.get("moabOnly") and target != "DDT":
        return "Blocked", "attack requires a MOAB-class target"
    if path.get("requiresThawed") and mask & 16:
        return "Blocked", "already frozen, requires Re-Freeze"
    if "ReactorDamage" in excluded and "submerged" in path["camoBasis"]:
        excluded.remove("ReactorDamage")
    if excluded & tags.get(target, {target}):
        return "Blocked", "excluded target tag"
    if camo and "Camo" in excluded:
        return "Blocked", "excluded Camo tag"
    blocked = path["mask"] & mask & ~remove
    if blocked:
        return "Blocked", f"immune property bits {blocked}"
    if excluded - {"Moabs", "Bad", "Boss", "Miniboss", "Golden", "Rock", "Ddt", "Lead", "Ceramic", "Zomg"}:
        return "Review", "additional target tag"
    if camo and not detection:
        if path["camo"] != "Open":
            return path["camo"], "Camo " + path["camoBasis"]
    if path.get("shred") and target == "DDT":
        return "Review", "shred requires an eligible MOAB-class target"
    if path.get("uncertainMask", 0) & mask:
        return "Review", "additional damage filter for this property"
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
             ability=None, triggered=False, explain=False):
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
        if triggered and p.get("condition"):
            p = {**p, "conditional": False, "review": [],
                 "assumptions": [*p["assumptions"], p["condition"]]}
        state, why = screen(p, mask, camo or native_camo, remove, detection, target)
        states.append(state)
        if explain:
            paths.append({**p, "result": state, "reason": why})
    result = combine(states)
    # Special cases are derived at decode time. Do not infer an immunity from
    # an empty list on historical snapshots or unfamiliar towers.
    ordinary = row.get("ordinary") if ability is None else None
    if ordinary == "support" and not states:
        result = "Blocked"
    if ordinary == "psionic":
        level = int(row["Build"])
        # Psi destroys the targeted layer via a behavior. Its carrier has a
        # zero Damage field. Resonance is a separate secondary hit.
        if target == "DDT":
            result = "Pass" if level >= 20 else (result if states else "Blocked")
        elif mask & row["psionicMask"]:
            result = result if states else "Blocked"
        else:
            result = "Pass"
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
    cooldowns = {}
    # Local descriptions corroborate the level-specific scope of these rules.
    # This decoder is already guarded by the exact model fingerprint.
    descriptions = {(r["Hero"], r["Level"]): r["Description"].lower() for r in tables["Heroes"]}
    for key, words in {
        ("AdmiralBrickell", 7): ("camo", "detection"),
        ("AdmiralBrickell", 15): ("black", "sea mines"),
        ("Silas", 2): ("ice monkeys", "fragment"),
        ("Corvus", 4): ("trample",),
        ("Sauda", 9): ("bleed", "damage over time"),
    }.items():
        if not all(word in descriptions.get(key, "") for word in words):
            raise ValueError("Local description no longer corroborates " + str(key))
    for a in tables["AbilityLinks"]:
        links[a["Owner"], a["Build or level"]][a["ID"]] = a["Ability"]
        cooldowns[a["ID"]] = a.get("Cooldown field")
    paths = defaultdict(list)
    psi_masks = {}
    for route in tables["DamagePaths"]:
        if (route["Owner"] == "Psi" and route["Scope"] == "Other" and route["Damage field"] == 0
                and route["Reference chain"].endswith(
                    " / AttackModel_Attack_ / WeaponModel_Weapon / ProjectileModel_BaseProjectile / DamageModel_BaseProjectile_")):
            psi_masks[route["Build or level"]] = route["Blocked mask"]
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
        role = None
        if owner == "Psi" and code in psi_masks:
            role = "psionic"
            notes.append("Psi's direct destruction uses the level-specific carrier mask and native Camo targeting. Resonance is separate.")
        elif not any(p["ability"] is None for p in paths[key]) and (
            owner in ("Banana Farm", "Benjamin") or owner == "Monkey Village" and code[0] in "01234"
            or owner == "Glue Gunner" and code[0] in "01" and code[-1] in "01234"
        ):
            role = "support"
            notes.append("No ordinary damage on this build. Economy, slowing and buffs are tracked separately from hits.")
            if owner == "Benjamin" and int(code) >= 7:
                notes.append("Trojan affects child spawning. Its effects are outside the ordinary hit checks.")
        elif not paths[key]:
            notes.append("No positive damage path found. Support and indirect effects need review.")
        if owner == "Spike Factory":
            notes.append("Spike contact with Camo does not grant Camo detection.")
        if code == "paragon":
            notes.append("Paragon support and degree effects are excluded.")
        row = {
            "ordinary": role,
            "psionicMask": psi_masks.get(code) if role == "psionic" else None,
            "Owner": owner, "Build": code, "Category": category,
            "Paths": paths[key], "Notes": notes, "Knowledge": modifiers(owner, code, category),
            "Abilities": [{"id": i, "name": name, "cooldown": cooldowns[i]} for i, name in sorted(links[key].items())],
        }
        row["Base"] = summarize(row)
        row["Triggered"] = changes(row, triggered=True) if any(p["condition"] for p in paths[key]) else {}
        row["Support"] = {}
        if code != "paragon":
            for village in ("radar", "mib"):
                row["Support"][village] = changes(row, village=village)
        row["KnowledgeChanges"] = {
            k: changes(row, knowledge=[k]) for k in row["Knowledge"]
            if k != "BionicAugmentation"
        }
        row["Capabilities"] = capabilities(row)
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


def capabilities(row):
    """Classify ordinary, conditional, supported and unresolved checks.

    Preserve the original three-state screening for trials and comparisons.
    A supported check must be known blocked in the absence of support.
    """
    result = dict(row["Base"])
    for k, state in result.items():
        if state == "Review" and row.get("Triggered", {}).get(k) == "Pass":
            result[k] = "Conditional"
        elif state == "Blocked" and any(delta.get(k) == "Pass" for group in
                (row.get("Support", {}), row.get("KnowledgeChanges", {}))
                for delta in group.values()):
            result[k] = "Supported"
    return result


def audit(rows):
    causes = Counter()
    groups = defaultdict(list)
    statuses = Counter()
    conditional_cases = set()
    for row in rows:
        caps = capabilities(row)
        statuses.update(caps.values())
        conditional_cases.update((row["Owner"], row["Build"], k) for k, v in caps.items() if v == "Conditional")
        paths = [p for p in row["Paths"] if p["ability"] is None]
        for key, state in row["Base"].items():
            if state != "Review":
                continue
            reasons = set()
            evidence = []
            for path in paths:
                outcome, why = screen(path, *TARGETS[key], target=key)
                if outcome == "Review":
                    reasons.update(why.split(", "))
                    evidence.append((path["attack"], path["mask"], path["camo"], why,
                                     tuple(sorted(path.get("filterTypes", {}).values())),
                                     tuple(path.get("triggers", ())), tuple(path.get("excludedTags", ()))))
            causes.update(reasons or {"no ordinary damage path"})
            groups[row["Owner"], key, tuple(sorted(evidence))].append(row["Build"])
    work = []
    for (owner, target, evidence), builds in groups.items():
        work.append({
            "owner": owner, "target": target, "builds": builds,
            "reasons": sorted({record[3] for record in evidence}) or ["no ordinary damage path"],
            "attacks": sorted({record[0] or "Indirect effect" for record in evidence}),
        })
    return {
        "reviewGroups": sorted(work, key=lambda g: (-len(g["builds"]), g["owner"], g["target"])),
        "reviewReasons": causes,
        "capabilityTotals": statuses,
        "unresolvedGroups": sorted([{**g, "builds": remaining} for g in work
                                    if (remaining := [b for b in g["builds"]
                                                      if (g["owner"], b, g["target"]) not in conditional_cases])],
                                   key=lambda g: (-len(g["builds"]), g["owner"], g["target"])),
        "reviewCounting": "Raw screen reasons include conditional checks. A target can have several reasons; each counts once per target and build. The unresolved queue excludes documented conditional outcomes.",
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
        if set(options) - {"camo", "frozen", "knowledge", "village", "ability", "triggered"}:
            raise ValueError(f"Unsupported conditions in trial {i}")
        if any(not isinstance(options.get(k, False), bool) for k in ("camo", "frozen", "triggered")):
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
    details = {(r["Tower"], r["Build"]): r["Stats"] for r in tables["BuildDetails"]}
    for owner, code, field, expected in [
        ("Banana Farm", "3-0-0", "Batches per round", 16),
        ("Banana Farm", "4-0-0", "Cash per batch", 300),
        ("Banana Farm", "4-0-0", "Batches per round", 5),
        ("Banana Farm", "0-1-0", "Collection window (s)", 30),
        ("Banana Farm", "0-3-0", "Interest (%)", 15),
        ("Monkey Village", "0-0-1", "Discount through tier 3 (%)", 10),
        ("Monkey Village", "0-2-0", "Radar Scanner", 1),
    ]:
        check(f"{owner} {code} {field}", upgrades[owner, code]["Description"],
              expected, details[owner, code].get(field))
    for owner, code, count in [("Heli Pilot", "1-0-0", 4), ("Dart Monkey", "0-3-0", 3)]:
        shots = [w["Projectiles"] for w in tables["WeaponLinks"]
                 if w["Owner"] == owner and w["Build or level"] == code and w["Scope"] == "Other"]
        check(f"{owner} {code} volley", upgrades[owner, code]["Description"],
              count, sum(shots) if all(shots) else None)
    return checks
