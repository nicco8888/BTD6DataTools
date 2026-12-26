"""Additional fields for the verified profile. Offsets never apply to unknown models."""

from collections import defaultdict


def extract(tables, blocks, names, kids, block, walk, ids, ws, ps, i, f, nullable, string):
    def fixed(v, stride, header=4):
        k = block(v)
        _, count, start, end = blocks[k]
        if (end - start) != count * (stride + header):
            raise ValueError(f"Unexpected record size for {k}")
        return start + count * header + stride * (v - k)

    def check(k, cursor):
        if cursor != blocks[k][3]:
            raise ValueError(f"Unexpected table boundary for {k}")

    modifiers = {}
    for k, width in [(293427, 15), (342399, 13)]:
        _, count, p, end = blocks[k]
        p += 4 * count
        for v in range(k, k + count):
            tag, q = nullable(p)
            modifiers[v] = ("tag" if k == 293427 else "type", tag, round(f(q+4), 5), round(f(q+8), 5))
            p = q + width
        check(k, p)

    # Shared support metadata precedes a second array of effect-specific values.
    support = {}
    for k, prefix, suffix in [(322989, 5, 8), (357147, 8, 6), (357023, 4, 1),
                               (358208, 1, 0), (363314, 0, 5), (363274, 4, 1)]:
        _, count, p, end = blocks[k]
        for _ in range(count):
            _, q = nullable(p + 12)
            _, q = nullable(q)
            p = q + 6
        for v in range(k, k + count):
            key, q = nullable(p + prefix)
            support[v] = (key, round(f(p), 5) if prefix >= 4 else None)
            p = q + suffix
        check(k, p)
    _, count, p, end = blocks[356914]
    for _ in range(count):
        _, q = nullable(p)
        _, q = nullable(q)
        p = q + 5
    for v in range(356914, 356914 + count):
        key, q = nullable(p + 8)
        if key in ("DiscountZoneMajor", "DiscountZoneMinor"):
            support[v] = (key, round(f(p), 5))
        _, q = nullable(q + 9)
        p = q + 13
    check(356914, p)

    banks = {}
    _, count, p, end = blocks[362435]
    for v in range(362435, 362435 + count):
        banks[v] = (int(f(p)), round(100 * f(p+4), 4))
        _, q = string(p + 8)
        _, q = string(q)
        p = q + 9
    check(362435, p)

    for w in tables["WeaponLinks"]:
        off = ws[w["Weapon ID"] - 226269][0]
        emission = i(off + 8)
        kind = block(emission)
        shots = None
        spacing = None
        if kind == 231049:
            shots = 1
        elif kind == 297002:
            shots = i(fixed(emission, 14) + 10)
        elif kind == 340379:
            shots = i(fixed(emission, 26) + 4)
        elif kind == 330187:
            shots = i(fixed(emission, 14) + 4)
        elif kind == 302338:
            shots = i(fixed(emission, 17) + 8)
        elif kind == 354410:
            # Base headers, then the entire inherited arc array, then suffixes.
            _, count, start, end = blocks[kind]
            if end - start != count * (4 + 14 + 8):
                raise ValueError("Unexpected inherited arc layout")
            shots = i(start + count * 4 + (emission - kind) * 14 + 10)
        elif kind == 368299:
            shots = i(fixed(emission, 8))
        elif kind == 341682:
            start = fixed(emission, 16)
            shots = i(start)
            spacing = round(f(start + 4), 6)
            if not 0 <= spacing < 60:
                raise ValueError("Invalid burst spacing")
        if shots is not None and not 1 <= shots <= 64:
            raise ValueError("Invalid emission count")
        w["Emission type"] = kind
        w["Projectiles"] = shots
        w["Burst spacing (s)"] = spacing

    bonuses, seen = [], set()
    projectiles = {}
    for r in tables["DamagePaths"]:
        if r["Damage field"] <= 0:
            continue
        chain = list(map(int, r["ID chain"].split(" / ")))
        projectile = next((v for v in reversed(chain) if block(v) == 235929), None)
        if projectile is None:
            continue
        projectiles[projectile] = round(f(ps[projectile - 235929][2] + 4), 4)
        for v in kids(projectile):
            if v not in modifiers:
                continue
            key = (r["Owner"], r["Build or level"], r["Scope"], projectile, v)
            if key in seen:
                continue
            seen.add(key)
            kind, tag, multiplier, extra = modifiers[v]
            if tag and (multiplier != 1 or extra):
                bonuses.append(dict(Owner=key[0], Build=key[1], Scope=key[2], Projectile=projectile,
                                    Selector=kind, Target=tag, Multiplier=multiplier, Extra=extra))
    tables["DamageBonuses"] = bonuses
    tables["ProjectileStats"] = [{"ID": v, "Pierce": value} for v, value in sorted(projectiles.items())]

    def round_cash(root):
        return sum(f(fixed(v, 46, 0)) for v in kids(root) if block(v) == 348265)

    for hero in tables["Heroes"]:
        hero["Base round income"] = round_cash(hero["ID"]) if hero["Hero"] == "Benjamin" else 0
    rows = []
    for build in tables["BuildReview"]:
        owner, code = build["Tower"], build["Build"]
        root = ids[build["Model"]]
        stats = {}
        units = set()
        ordinary = defaultdict(set)
        for path in walk(root, stop=(325183, 332422, 287130, 266643)):
            v = path[-1]
            active = any(block(z) == 298418 for z in path)
            if block(v) == 138766 and v != root:
                units.add(("Ability" if active else "Ordinary", names[v]))
            if not active:
                ordinary[block(v)].add(v)
        if owner == "Banana Farm":
            def one(k):
                if len(ordinary[k]) != 1:
                    raise ValueError(f"Expected one farm record for {code}, type {k}")
                return next(iter(ordinary[k]))

            amount = i(fixed(one(341717), 4, 0))
            cash = fixed(one(340887), 26)
            if f(cash) != f(cash + 4):
                raise ValueError("Variable farm income")
            unit = round(f(cash) * (1 + f(cash + 8)), 4)
            stats["Batches per round"] = amount
            stats["Cash per batch"] = unit
            if ordinary[362435]:
                cap, interest = banks[one(362435)]
                stats.update({"Deposits before interest": amount * unit, "Bank capacity": cap,
                              "Interest (%)": interest, "Full bank alert": int(code[-1]) >= 1,
                              "Automatic withdrawal": code[-1] == "2"})
            else:
                stats["Batch income per round"] = amount * unit
                stats["Auto-collection (%)"] = round(100 * f(cash + 12), 3)
                if ordinary[340748]:
                    stats["Collection window (s)"] = round(f(fixed(one(303012), 13) + 5), 3)
        if owner in ("Monkey Buccaneer", "Banana Farm"):
            cash = round_cash(root)
            if cash:
                stats["Fixed round income"] = cash
                if "Batch income per round" in stats:
                    stats["Combined round income"] = cash + stats["Batch income per round"]
        if owner == "Monkey Village":
            stats = {"Aura radius": build["Range"], "Jungle Drums rate bonus (%)": 0,
                     "Radar Scanner": 0, "Grow Blocker": 0, "MIB": 0, "Discount through tier 3 (%)": 0}
            for v in kids(root):
                key, value = support.get(v, ("", None))
                if key == "Village:Rate":
                    stats["Jungle Drums rate bonus (%)"] = round(100 * (1 / value - 1), 2)
                if key == "Village:Visibility":
                    stats["Radar Scanner"] = 1
                if key == "Village:DamageType":
                    stats["MIB"] = 1
                if key in ("DiscountZoneMajor", "DiscountZoneMinor"):
                    stats["Discount through tier 3 (%)"] += round(100 * value, 2)
                if block(v) == 360844:
                    stats["Grow Blocker"] = 1
                if key in ("Range:Support", "Village:PrimaryTraining:Range",
                           "Village:PrimaryTraining:ProjectileSpeed", "Village:PrimaryTraining:Pierce"):
                    field = {"Range:Support": "Nearby range (%)",
                             "Village:PrimaryTraining:Range": "Primary range (%)",
                             "Village:PrimaryTraining:ProjectileSpeed": "Primary projectile speed (%)",
                             "Village:PrimaryTraining:Pierce": "Primary pierce"}[key]
                    stats[field] = round(value * (100 if "%" in field else 1), 3)
        if owner in ("Glue Gunner", "Bloonscrapper"):
            for v in sorted(ordinary[235929]):
                field = {"ProjectileModel_Projectile": "Glue pierce",
                         "ProjectileModel_Splat": "Splatter pierce"} if owner == "Glue Gunner" else {
                             "ProjectileModel_BaseProjectile": "Intake pierce",
                             "ProjectileModel_SuctionProjectile": "Suction pierce"}
                if names[v] in field:
                    value = round(f(ps[v-235929][2]+4), 4)
                    if 0 < value < 100000:
                        stats[field[names[v]]] = value
        rows.append(dict(Tower=owner, Build=code, Stats=stats,
                         Units=[dict(scope=scope, name=name) for scope, name in sorted(units)]))
    tables["BuildDetails"] = rows
