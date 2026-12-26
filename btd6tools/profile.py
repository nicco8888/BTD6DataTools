"""Profile for one verified model layout. Absolute offsets are byte offsets.
Reference groups lead from tower headers to attacks, weapons and effects.
No binary offsets in this module are assumed valid for other patches.
"""

import bisect
import collections
import hashlib
import re
import struct

MODEL_HASH = "8f84ef5e734ceae46062a183cb45b65fa0a89cd8ff4c473c7a150aaef0d106a7"


def decode(b: bytes, loc: dict[str, str], *, artwork=None, route_info=None, tower_sets=None) -> dict:
    """Return record tables without accessing files or modifying user data."""
    if hashlib.sha256(b).hexdigest() != MODEL_HASH:
        raise ValueError("Unsupported model fingerprint")
    tables = {}

    def write(name, cols, items):
        keys = cols.split("|")
        tables[name] = [dict(zip(keys, item, strict=True)) for item in items]

    def join(values):
        return " / ".join(map(str, values))

    roster = [
        "Dart Monkey",
        "Boomerang Monkey",
        "Bomb Shooter",
        "Tack Shooter",
        "Ice Monkey",
        "Glue Gunner",
        "Desperado",
        "Sniper Monkey",
        "Monkey Sub",
        "Monkey Buccaneer",
        "Heli Pilot",
        "Mortar Monkey",
        "Dartling Gunner",
        "Wizard Monkey",
        "Super Monkey",
        "Ninja Monkey",
        "Alchemist",
        "Druid",
        "Mermonkey",
        "Skywarden",
        "Banana Farm",
        "Spike Factory",
        "Monkey Village",
        "Engineer Monkey",
        "Beast Handler",
        "Monkey Ace",
        "Bloonscrapper",
    ]

    def i(o):
        return struct.unpack_from("<i", b, o)[0]

    def f(o):
        return struct.unpack_from("<f", b, o)[0]

    def string(p):
        n = b[p]
        p += 1
        if n >= 128:
            n = n - 128 + 128 * b[p]
            p += 1
        return b[p : p + n].decode(), p + n

    def headers(p):
        res = []
        for j in range(i(p - 4)):
            s, p = string(p + 10)
            res.append(s)
        return res, p

    def refs(p):
        start = i(p)
        d = {}
        last = start + i(p - 4)
        for idx in range(start, last):
            if not (i(p) == idx):
                raise ValueError(
                    "Layout mismatch at " + str(locals().get("p", "unknown"))
                )
            p += 4
            items = []
            while i(p) != idx + 1 and idx < last - 1:
                items.append(i(p))
                p += 4
            d[idx] = items
        return d

    def wread():
        p = 8249782
        for j in range(4780):
            s, q = string(p + 48)
            yield p, s
            p = q

    def pread():
        p = 8886884
        for j in range(7476):
            _asset, q = string(p)
            s, r = string(q + 1)
            yield p, s, r
            p = r + 50 + (0 if b[r + 44] else 1 + b[r + 45])

    ws = list(wread())
    ps = list(pread())
    p = 15612911
    bloons = {}
    for j in range(235):
        n, p = string(p + 1)
        base, p = string(p + 1)
        a, p = string(p)
        icon, p = string(p)
        bloons[n] = (
            base,
            i(p + 24),
            i(p + 54),
            f(p + 66),
            f(p + 97),
            i(p + 111),
            p,
            icon,
        )
        p += 116

    def pack(k):
        return struct.pack("<i", k)

    o = 1323752
    blocks = {}
    names = {}
    parent = {}
    while o > 0 and o < 16000000:
        k, num = i(o), i(o + 4)
        if num < 1 or num > 50000:
            break
        pos = o + 8
        if i(pos) > 4000:
            nxt = b.find(pack(k + num), pos)
            while nxt > 0 and not 0 < i(nxt + 4) < 30000:
                nxt = b.find(pack(k + num), nxt + 1)
            blocks[k] = (o, num, pos, nxt)
            o = nxt
            continue
        try:
            for a in range(k, k + num):
                parent[a] = i(pos + 5)
                names[a], pos = string(pos + 10) if not b[pos + 9] else ("", pos + 10)
        except (IndexError, struct.error, UnicodeDecodeError):
            break
        nxt = b.find(pack(k + num), pos)
        while nxt > 0 and not (
            0 < i(nxt + 4) < 50000 and 0 < i(nxt + 8) < 4000 or (nxt == 12959391)
        ):
            nxt = b.find(pack(k + num), nxt + 1)
        blocks[k] = (o, num, pos, nxt)
        o = nxt
        if nxt == -1:
            break
    links = refs(16847473)

    def kids(a):
        return links.get(parent.get(a), [])

    ids = {names[a]: a for a in range(138766, 140813)}

    def walk(a, d=0, path=(), stop=()):
        if d > 14 or a in path or a not in parent:
            return
        if block(a) in stop:
            return
        yield path + (a,)
        for v in kids(a):
            yield from walk(v, d + 1, path + (a,), stop)

    idx = list(blocks)

    def block(a):
        return idx[bisect.bisect_right(idx, a) - 1]

    def nullable(p):
        return string(p + 1) if not b[p] else ("", p + 1)

    def dots():
        p = 12879805
        for j in range(442):
            a, q = string(p + 20)
            yield 315610 + j, p, f(p), i(p + 8), f(p + 16), f(q)
            p = q + 18
        if not (p == 12897427):
            raise ValueError("Layout mismatch at " + str(locals().get("p", "unknown")))

    def abilities():
        p = 12112850
        for j in range(1151):
            start = p
            cat, p = nullable(p)
            name, p = nullable(p)
            desc, p = nullable(p)
            img, p = string(p)
            if artwork is not None:
                artwork["abilities"][298418 + j] = img or None
            ref = i(p)
            alias, p = nullable(p + 6)
            yield 298418 + j, start, name, ref, alias, f(p + 45)
            p += 49
        if not (p == 12306450):
            raise ValueError("Layout mismatch at " + str(locals().get("p", "unknown")))

    def lists():
        p = b.find(b"\x02\0\0\0\0\x03Bad\0\x05Moabs", 361200)
        for k in range(21170, 22596):
            n = i(p)
            p += 4
            if not (0 <= n < 10000):
                raise ValueError(
                    "Layout mismatch at " + str(locals().get("p", "unknown"))
                )
            vals = []
            for j in range(n):
                s, p = nullable(p)
                vals.append(s)
            yield k, vals

    mk, _ = headers(15898151)
    modnames = {}
    modinfo = {}

    def readmods():
        p = 15909277
        while 376901 <= i(p) <= 377387 and 0 < i(p + 4) < 500:
            k, num = i(p), i(p + 4)
            hh, q = headers(p + 8)
            np = b.find(pack(k + num), q)
            while np > 0 and not (0 < i(np + 4) < 500 and 0 < i(np + 8) < 4000):
                np = b.find(pack(k + num), np + 1)
            for j, h in enumerate(hh):
                modnames[k + j] = h
                modinfo[k + j] = (k, num, q, np)
            if np < 0:
                break
            p = np

    # Child lists and knowledge prerequisites are expressed as string-array references.
    seq = dict(lists())
    children = {}
    for j, n in enumerate(bloons):
        refs_ = [
            i(15669945 + 4 * (v - 372717))
            for v in kids(372032 + j)
            if 372717 <= v < 372797
        ]
        if not (len(refs_) <= 1):
            raise ValueError("Layout mismatch at " + str(locals().get("p", "unknown")))
        children[n] = seq[refs_[0]] if refs_ else []
    if not (sum(bool(v) for v in children.values()) == 80):
        raise ValueError("Layout mismatch at " + str(locals().get("p", "unknown")))

    def rbe(n):
        return bloons[n][2] + sum(map(rbe, children[n]))

    standard = [
        "Red",
        "Blue",
        "Green",
        "Yellow",
        "Pink",
        "Black",
        "White",
        "Purple",
        "Lead",
        "Zebra",
        "Rainbow",
        "Ceramic",
        "Moab",
        "Bfb",
        "Zomg",
        "Ddt",
        "Bad",
    ]
    if not (rbe("Moab") == 616 and rbe("Ceramic") == 104):
        raise ValueError("Layout mismatch at " + str(locals().get("p", "unknown")))
    br = []
    for n, (base, m, h, _, speed, variant, q, icon) in bloons.items():
        br.append(
            [
                n,
                base,
                h,
                round(speed / 25, 5),
                m,
                join(seq[i(q + 4)]),
                join(
                    f"{c} x{child}"
                    for child, c in collections.Counter(children[n]).items()
                ),
                rbe(n) if base in standard else "",
                icon,
            ]
        )
    write(
        "Bloons",
        "ID|Family|Base HP|Speed vs Red|Properties|Tags|Children|Static RBE|Icon reference",
        br,
    )
    # Freeplay entries describe a pool, not a deterministic schedule.
    fh, end = headers(15821604)
    gh, p = headers(15859257)
    pool = []
    for j, title in enumerate(fh):
        if not (i(end + 12 * j + 8) == 376082 + j):
            raise ValueError("Layout mismatch at " + str(locals().get("p", "unknown")))
        bloon, p = nullable(p)
        amount = i(p + 8)
        p += 12
        hit = re.search(r"\[(\d+)-(\d+)\]", title)
        pool.append(
            [
                bloon,
                amount,
                *(hit.groups() if hit else ("", "")),
                "Test" if "Test" in title else "",
                title,
            ]
        )
    if not (p == 15898143):
        raise ValueError("Layout mismatch at " + str(locals().get("p", "unknown")))
    write("Freeplay", "Bloon|Count|Raw min|Raw max|Test marker|Source name", pool)
    readmods()
    p = 15905168
    knowledge = []
    for j, n in enumerate(mk):
        a = 15901680 + 24 * j
        refs_ = links.get(i(p + 5), [])
        other, p = string(p + 10)
        if not (other == n and all(x in mk for x in seq[i(a + 16)])):
            raise ValueError("Layout mismatch at " + str(locals().get("p", "unknown")))
        knowledge.append(
            [
                n,
                loc[n],
                ["Primary", "Military", "Magic", "Support", "Heroes", "Powers"][
                    i(a + 4)
                ],
                loc[n + "Description"],
                join(loc[x] for x in seq[i(a + 16)]),
                i(a + 8),
                i(a + 12),
                join(refs_),
                join(modnames.get(x, "") for x in refs_),
                {
                    "HardTacks": i(15909860),
                    "HotMagic": i(15909864),
                    "StrikeDownTheFalse": i(15915760),
                }.get(n, ""),
            ]
        )
    write(
        "Knowledge",
        "ID|Name|Group|Description|Linked prerequisites|Point gate candidate|Money field|Modifier IDs|Modifier names|Removed mask candidate",
        knowledge,
    )
    dot = {v[0]: v[1:] for v in dots()}
    ability = {v[0]: v[1:] for v in abilities()}
    write(
        "AbilityModels",
        "ID|Offset|Name|Behavior ID|Alias|Cooldown field",
        [[k, *v] for k, v in ability.items()],
    )
    write(
        "PeriodicModels",
        "ID|Name|Offset|Tick damage|Mask|Interval|Duration field",
        [
            [k, names[k], v[0], v[1], v[2], round(v[3], 6), round(v[4], 6)]
            for k, v in dot.items()
        ],
    )
    # Only keep damage routes outside filter references and radius links.
    routes = []
    support = []
    weapons = []
    index = []
    fan = []
    active = []

    def inspect(owner, code, key):
        seen = set()
        regular = conditional = 0
        abil = []
        periodic = 0
        for path in walk(key, stop=(325183, 332422, 287130, 266643)):
            v = path[-1]
            kind = block(v)
            if v in seen:
                continue
            seen.add(v)
            isactive = any(x in ability for x in path)
            scope = "Ability-linked" if isactive else "Other"
            if v in ability:
                o, n, _ref, alias, cd = ability[v]
                abil.append(n or names[v])
                active.append([owner, code, n, alias, round(cd, 5), v, o])
            if 299569 <= v < 299579:
                o = 12306568
                for _ in range(v - 299569):
                    o = b.index(b"morph_mutator", o) + 17
                fan.append(
                    [
                        owner,
                        code,
                        f(o),
                        i(o + 8),
                        f(o + 12),
                        round(f(o + 16), 8),
                        i(o + 20),
                        v,
                        o,
                    ]
                )
            if "SupportModel" in names[v] or "BuffIndicatorModel" in names[v]:
                support.append([owner, code, scope, names[v], v])
            if kind == 226269:
                wp, wn = ws[v - 226269]
                pid = i(wp + 24)
                _, pn, r = ps[pid - 235929]
                weapons.append(
                    [
                        owner,
                        code,
                        scope,
                        wn,
                        pn,
                        round(f(wp + 34), 6),
                        round(f(r + 4), 4),
                        v,
                        pid,
                    ]
                )
            if kind not in (258114, 315610):
                continue
            if kind == 315610:
                off, dmg, mask, interval, duration = dot[v]
                interval = round(interval, 6)
                duration = round(duration, 6)
                periodic += 1
            else:
                off = 9933514 + 21 * (v - 258114)
                dmg = f(off)
                mask = i(off + 11)
                interval = duration = ""
            if dmg > 0:
                if isactive:
                    conditional += 1
                else:
                    regular += 1
            routes.append(
                [
                    owner,
                    code,
                    scope,
                    "Periodic" if kind == 315610 else "Hit",
                    names[v],
                    round(dmg, 6),
                    mask,
                    interval,
                    duration,
                    join(x for x in path),
                    join(names[x] or ("Type " + str(block(x))) for x in path),
                    off,
                ]
            )
        return regular, conditional, periodic, join(abil)

    for owner in roster:
        prefix = owner.replace(" ", "")
        for n, key in ids.items():
            if n.split("-")[0] != prefix:
                continue
            suffix = n[len(prefix) + 1 :] or "000"
            if suffix != "Paragon" and not re.fullmatch("[0-5]{3}", suffix):
                continue
            code = "paragon" if suffix == "Paragon" else "-".join(suffix)
            reg, act, periodic, abil = inspect(owner, code, key)
            note = (
                "Linked damage" if reg else "Ability only" if act else "No damage link"
            )
            index.append([owner, code, n, note, reg, act, periodic, abil])
    if not (len(index) == 1742):
        raise ValueError("Layout mismatch at " + str(locals().get("p", "unknown")))
    write(
        "BuildReview",
        "Tower|Build|Model|Evidence|Other positive records|Ability positive records|Periodic records|Abilities",
        index,
    )
    heroes = []
    for m in re.compile(rb"MonkeyIcons\[([A-Za-z]+)Icon\]").finditer(
        b, 1988626, 2131743
    ):
        o = m.start() - 25
        level = i(o + 10)
        if i(o + 18) != 16 or not 1 <= level <= 20:
            continue
        hero = m[1].decode().replace("GreenFoot", "Greenfoot")
        if artwork is not None:
            _, cursor = string(m.end())
            portrait, _ = string(cursor)
            artwork["heroes"][hero, level] = portrait
        key = next(
            j
            for j in range(140813, 141448)
            if names[j] == hero + (" " + str(level) if level > 1 else "")
        )
        reg, act, periodic, abil = inspect(hero, str(level), key)
        heroes.append(
            [
                hero,
                level,
                round(f(o), 3),
                round(f(o + 4), 3),
                abil,
                loc[hero + " Level " + str(level) + " Description"],
                reg,
                act,
                key,
            ]
        )
    if not (len({(r[0], r[1]) for r in heroes}) == 360):
        raise ValueError("Layout mismatch at " + str(locals().get("p", "unknown")))
    write(
        "Heroes",
        "Hero|Level|Base price|Range field|Abilities|Description|Other positive records|Ability positive records|ID",
        heroes,
    )
    write(
        "DamagePaths",
        "Owner|Build or level|Scope|Kind|Effect|Damage field|Blocked mask|Tick interval|Duration field|ID chain|Reference chain|Offset",
        routes,
    )
    write(
        "WeaponLinks",
        "Owner|Build or level|Scope|Weapon|Projectile|Interval|Pierce|Weapon ID|Projectile ID",
        weapons,
    )
    write("SupportLinks", "Owner|Build or level|Scope|Label|ID", support)
    write(
        "AbilityLinks",
        "Owner|Build or level|Ability|Alias|Cooldown field|ID|Offset",
        active,
    )
    write(
        "FanClub",
        "Owner|Build|Duration field|Target cap|Range field|Rate factor|Blocked mask|ID|Offset",
        fan,
    )

    # Candidate ordinary hits. Preserve separate filter decisions and never fill
    # an unobserved attack with a negative answer.
    filters = refs(16594133)

    def camofilter(ids):
        flags = []
        for v in ids:
            if 243405 <= v < 258114:
                o = 9659845 + 2 * (v - 243405)
                if b[o + 1]:
                    return "Review"
                flags.append(b[o])
        return "Blocked" if 1 in flags else "Open" if flags else "Review"

    def check_filters(path):
        af = []
        pf = []
        for x in path:
            if block(x) in (221718, 349193):
                for y in kids(x):
                    if block(y) == 287130:
                        af.extend(kids(y))
            if block(x) == 235929:
                for y in kids(x):
                    if block(y) == 266643:
                        pf.extend(kids(y))
        return camofilter(af), camofilter(pf)

    props = ["Camo", "Lead", "Purple", "Black", "White", "Zebra", "Frozen", "DDT"]

    def status(path, mask):
        af, pf = check_filters(path)
        camo = (
            "Blocked"
            if "Blocked" in (af, pf)
            else "Open"
            if af == pf == "Open"
            else "Review"
        )
        return (
            [camo]
            + ["Blocked" if mask & v else "Open" for v in (1, 8, 2, 4, 6, 16)]
            + ["Blocked" if mask & 3 else camo]
        )

    candidates = collections.defaultdict(list)
    filterrows = []
    excluded = {}
    empty_tags = set()
    moab_only = set()
    if route_info is not None:
        # FilterOutTagModel stores a nullable tag and a secondary selector.
        # Only use the common selector. Keep other forms for review.
        _, count, cursor, boundary = blocks[319218]
        for ident in range(319218, 319218 + count):
            tag, cursor = nullable(cursor)
            if tag and (i(cursor) == 18356 or (tag == "Lead" and i(cursor) == 19733)):
                excluded[ident] = tag
            elif tag == "" and i(cursor) == 18356:
                empty_tags.add(ident)
            cursor += 4
        if cursor != boundary:
            raise ValueError("FilterOutTagModel boundary mismatch")
        _, count, cursor, boundary = blocks[316888]
        for ident in range(316888, 316888 + count):
            tag, cursor = nullable(cursor)
            if tag in ("Ceramic", "Bad", "Zomg"):
                excluded[ident] = tag
        if cursor != boundary:
            raise ValueError("Bloon type filter boundary mismatch")
        _, count, cursor, boundary = blocks[318825]
        for ident in range(318825, 318825 + count):
            selector = i(cursor)
            tag, cursor = nullable(cursor + 4)
            if selector == 1 and tag == "Moabs" and b[cursor:cursor+2] == b"\x00\x01":
                moab_only.add(ident)
            cursor += 2
        if cursor != boundary:
            raise ValueError("MOAB filter boundary mismatch")
    for (
        owner,
        code,
        scope,
        kind,
        effect,
        dmg,
        mask,
        interval,
        duration,
        chain,
        label,
        off,
    ) in routes:
        path = list(map(int, chain.split(" / ")))
        if dmg <= 0:
            continue
        if route_info is not None:
            # Retain restrictions the original Camo-only screen cannot interpret.
            extra = set()
            impact_filters = set()
            attack = None
            for x in path:
                if block(x) in (221718, 349193):
                    attack = x
                for y in kids(x):
                    if block(y) in (287130, 266643):
                        extra.update(z for z in kids(y) if block(z) != 243405)
                if block(x) == 235929:
                    impact_filters = {z for y in kids(x) if block(y) == 266643 for z in kids(y)}
            route_info[owner, code, scope, path[-1]] = {
                "emptyTags": extra & empty_tags,
                "moabOnly": extra & moab_only,
                "moabImpact": impact_filters & moab_only,
                "damageFilters": {str(z): i(blocks[325183][2] + 8 * (z - 325183))
                                  for z in extra if block(z) == 325183},
                "carrierCamo": camofilter([
                    w for v in kids(path[0]) if block(v) in (221718, 349193)
                    and names[v] in ("AttackModel_Attack_", "AttackAirUnitModel_AttackAirUnit_")
                    for y in kids(v) if block(y) == 287130 for w in kids(y)
                ]) if owner == "Bloonscrapper" else None,
                "filters": sorted(extra),
                "filterTypes": {str(z): block(z) for z in sorted(extra)},
                "excluded": {str(z): excluded[z] for z in sorted(extra) if z in excluded},
                "triggers": [block(z) for z in path if block(z) in (323193, 296290, 352970)],
                "attack": names[attack] if attack is not None else "",
                "wallTarget": attack is not None
                and "Wall of Fire" in names[attack]
                and any(block(x) == 351923 for x in kids(attack)),
            }
        states = status(path, mask)
        filterrows.append(
            [owner, code, scope, path[-1], effect, *check_filters(path), *states]
        )
        if scope == "Other":
            candidates[owner, code].append(states)

    def combine(options):
        return [
            "Open"
            if any(r[j] == "Open" for r in options)
            else "Review"
            if not options or any(r[j] == "Review" for r in options)
            else "Blocked"
            for j in range(8)
        ]

    pred = []
    for owner, code, n, _, reg, act, per, abil in index:
        states = combine(candidates[owner, code])
        pred.append([owner, code, reg, act, *states, abil])
    write(
        "FilterEvidence",
        "Owner|Build or level|Scope|Effect ID|Effect|Target filter|Collision filter|"
        + "|".join(props),
        filterrows,
    )
    write(
        "BuildScreens",
        "Tower|Build|Other damage links|Ability damage links|"
        + "|".join(props)
        + "|Abilities",
        pred,
    )

    # Tower records have four variable strings before their targeting label.
    p = 1528095
    bases = {}
    for obj in range(138766, 140813):
        name = names[obj]
        if name in ids and ids[name] == obj:
            bases[name] = (int(f(p)), round(f(p + 4), 5), i(p + 10))
            if tower_sets is not None:
                tower_sets[name] = i(p + 18)
        q = p + 24
        for _ in range(4):
            _, q = string(q)
        _, q = string(q + 47)
        p = q + 31
    if p != 1988626:
        raise ValueError("Tower section boundary mismatch")

    # Header names and numeric records are serialized in matching order.
    order = roster.copy()
    order.remove("Monkey Ace")
    order.insert(10, "Monkey Ace")
    tokens = b[15550230:15570770].split(bytes([109, 6]) + bytes(8))[1:]
    hits = [
        m.start() - 8
        for m in re.compile(rb" [a-f0-9]{32}").finditer(b, 15570770, 15604435)
        if m.start() - 8 < 15604435
    ]
    upgrades = []
    prices = {}
    for token, off in zip(tokens, hits):
        key = token[1 : 1 + token[0]].decode()
        cost, xp = struct.unpack_from("<ii", b, off)
        path, tier = struct.unpack_from("<ii", b, off + 41)
        if path == tier == 0:
            current = order.pop(0)
        code = (
            "paragon"
            if path == -1
            else "-".join(str(tier + 1 if path == k else 0) for k in range(3))
        )
        if (current, code) in prices or not (
            0 <= cost <= 10000000 and 0 <= xp <= 10000000
        ):
            raise ValueError("Upgrade ordering mismatch")
        prices[current, code] = cost
        display = "Smart Spikes" if key == "Directed Spikes" else key
        upgrades.append(
            [
                current,
                code,
                key,
                loc.get(display, display),
                loc.get(display + " Description", ""),
                cost,
                xp,
            ]
        )
    if len(prices) != 419 or order:
        raise ValueError("Unexpected upgrade count")
    write("Upgrades", "Tower|Build|Key|Name|Description|Cost|XP", upgrades)
    for row in tables["BuildReview"]:
        model = row["Model"]
        base, radius, tier = bases[model]
        code = row["Build"]
        owner = row["Tower"]
        total = None
        if code != "paragon":
            digits = list(map(int, code.split("-")))
            if tier != max(digits):
                raise ValueError("Tier mismatch: " + model)
            total = base
            for lane, level in enumerate(digits):
                for value in range(1, level + 1):
                    single = "-".join(str(value if k == lane else 0) for k in range(3))
                    total += prices[owner, single]
        row.update(
            BasePrice=base if code != "paragon" else None,
            Range=radius,
            EstimatedTotal=total,
        )
    from . import details
    details.extract(tables, blocks, names, kids, block, walk, ids, ws, ps, i, f, nullable, string)
    return tables
