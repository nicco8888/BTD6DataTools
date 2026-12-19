"""Resolve game artwork from the verified model, skin data and Addressables catalog."""

import hashlib
import json
import re
import struct
import zipfile


def addresses(data, wanted):
    """Read GUID keys and their internal asset paths in the Windows v2 catalog."""
    def word(pos):
        if not 0 <= pos <= len(data) - 4:
            raise ValueError("Invalid catalog offset")
        return struct.unpack_from("<I", data, pos)[0]

    def string(pos):
        length = word(pos - 4)
        if length > 4096 or pos + length > len(data):
            raise ValueError("Invalid catalog string")
        return data[pos : pos + length].decode("utf8")

    def path(ptr):
        if not ptr & 0x40000000:
            return string(ptr)
        # Joined strings are stored as a linked list, filename first.
        parts = []
        ptr &= 0x3FFFFFFF
        for _ in range(32):
            parts.append(string(word(ptr)))
            ptr = word(ptr + 4)
            if ptr == 0xFFFFFFFF:
                return "/".join(reversed(parts))
        raise ValueError("Invalid catalog path chain")

    if data[:8] != b"B\x89\xe3\r\x02\0\0\0":
        raise ValueError("Unsupported Addressables catalog")
    start = word(8)
    size = word(start - 4)
    if size % 8 or start + size > len(data):
        raise ValueError("Invalid catalog key table")
    result = {}
    for pos in range(start, start + size, 8):
        key = word(pos)
        value = word(key + 4)
        if value > len(data) - 4:
            continue
        ptr = word(value)
        if not 4 <= ptr <= len(data) - 32 or word(ptr - 4) != 32:
            continue
        guid = data[ptr : ptr + 32].decode("ascii", "ignore")
        if guid in wanted:
            locations = word(pos + 4)
            paths = {
                path(word(word(j)))
                for j in range(locations, locations + word(locations - 4), 4)
            }
            if len(paths) == 1:
                result[guid] = paths.pop()
    return result


def game_art(archive):
    skins = []
    knowledge = {}
    with zipfile.ZipFile(archive) as z:
        for name in z.namelist():
            if not name.startswith("MonoBehaviour/") or not name.endswith(".json"):
                continue
            obj = json.loads(z.read(name))
            if not isinstance(obj, dict):
                continue
            if "StorePortraitsContainer" in obj:
                skins.append(obj)
            if obj.get("m_Name") == "KnowledgeIcons":
                knowledge = {x["knowledge"]: x["icon"]["guidRef"] for x in obj["icons"]}
    return skins, knowledge


def stages(portraits, hero, swaps):
    """Only collapse adjacent levels. Store previews omit some in-game stages."""
    rows = []
    for level in range(1, 21):
        base = portraits[hero, level]
        ref = swaps.get(base, base)
        if rows and rows[-1]["portrait"] == ref:
            rows[-1]["last"] = level
        else:
            rows.append({"first": level, "last": level, "portrait": ref})
    return rows


def plan(tables, refs, skins, knowledge):
    assets = {}

    def add(ref, group):
        if ref:
            assets.setdefault(ref, group)
        return ref or None

    bloons = {}
    for row in tables["Bloons"]:
        ref = row["Icon reference"]
        group = "bosses" if re.fullmatch("[a-f0-9]{32}", ref) else "bloons"
        bloons[row["ID"]] = {"icon": add(ref, group)}
    for key, item in bloons.items():
        # Diamondback's segments have no standalone icon in the model.
        parent = re.sub(r"^Diamondback(Head|Middle|Tail)", "Diamondback", key)
        if not item["icon"] and parent != key and parent in bloons:
            item["fallback"] = parent
    properties = {
        name: add(f"Assets/ResizedImages/UI/TriggerIcons/{name}BloonIcon.png", "properties")
        for name in ("Camo", "Regrow", "Fortified", "Lead", "Purple", "White", "Black")
    }
    mk = {r["ID"]: add(knowledge[r["ID"]], "knowledge") for r in tables["Knowledge"]}
    abilities = {str(k): add(v, "abilities") for k, v in refs["abilities"].items()}
    ability_refs = set(abilities.values())
    heroes = {}
    english = {r["ID"]: r["Text"] for r in tables["English"]}
    for skin in sorted(skins, key=lambda s: (s["m_Name"] != s["baseTowerName"], s["m_Name"])):
        hero, name = skin["baseTowerName"], skin["m_Name"]
        swaps = {}
        for field in ("SwapSpriteContainer", "SwapShopSpriteContainer", "SwapShopPortraitContainer"):
            for pair in skin[field]["items"]:
                src = pair["assetToReplace"]["guidRef"]
                dst = pair["assetReplacement"]["guidRef"]
                if src and dst:
                    swaps[src] = dst
        levels = stages(refs["heroes"], hero, swaps)
        for stage in levels:
            add(stage["portrait"], "heroes")
        for src, dst in swaps.items():
            group = "abilities" if src in ability_refs else "hero-extras"
            add(src, group)
            add(dst, group)
        heroes.setdefault(hero, {})[name] = {
            "default": hero == name,
            "name": english.get(skin["skinName"] or hero, name),
            "icon": add(skin["icon"]["guidRef"], "hero-icons"),
            "square": add(skin["iconSquare"]["guidRef"], "hero-icons"),
            "stages": levels,
            "swaps": swaps,
            "store": [
                {"level": x["levelTxt"], "portrait": add(x["asset"]["guidRef"], "heroes")}
                for x in skin["StorePortraitsContainer"]["items"]
            ],
        }
    if set(heroes) != {r["Hero"] for r in tables["Heroes"]} or any(
        hero not in variants for hero, variants in heroes.items()
    ):
        raise ValueError("Missing default hero artwork data")
    return {
        "schema": 1, "bloons": bloons, "properties": properties,
        "knowledge": mk, "abilities": abilities, "heroes": heroes,
    }, assets


def model_texture(name):
    """These textures wrap meshes and must not be displayed as flat portraits."""
    return re.fullmatch(
        r"(?:(?:Moab|Bfb|Bad|Zomg|Ddt(?:Camo)?)(?:Standard|Damage(?:State)?[1-4])Diffuse"
        r"|(?:Blastapopoulos|Dreadbloon)(?:Base|Elite)Texture(?:DS[1-4])?"
        r"|Vortex(?:Elite)?Texture(?:DS[1-4])?|Lych(?:Mini)?Texture(?:DS[1-4])?"
        r"|Bloonarius(?:Texture|Elite)(?:DS)?|Phayze Texture(?: Elite|DMG[1-4]Mask)?"
        r"|Diamondback(?:Texture|World(?:Elite)?Diffuse))", name
    )


def filename(name, key):
    slug = re.sub("[^a-z0-9]+", "-", name.lower()).strip("-")[:60]
    return slug + "-" + hashlib.sha256(key.encode()).hexdigest()[:12]


def supplemental(path):
    """Shop, spell and alternate button art can exist outside AbilityModel."""
    prefix = "Assets/ResizedImages/UI/UpgradeIcons/"
    if not path.startswith(prefix) or not path.endswith(".png"):
        return None
    folder, _, name = path[len(prefix):-4].partition("/")
    if folder == "Geraldo":
        return "shop", name
    if folder == "Corvus" and not name.endswith("AA") and name != "CorvusSpellbook":
        return "spells", name
    if name.endswith("AA"):
        return "buttons", folder + "/" + name
    return None


def metadata(obj, image):
    return {
        "bundle": obj.assets_file.parent.name,
        "id": str(obj.path_id), "type": obj.type.name, "name": obj.peek_name(),
        "width": image.width, "height": image.height,
    }


def candidates(env):
    """Use exact container paths and atlas membership, never global name guesses."""
    objects = {o.path_id: o for o in env.objects if o.type.name in ("Sprite", "Texture2D")}
    for path, ptr in env.container.items():
        obj = objects.get(ptr.path_id)
        if obj is not None:
            yield path, obj
    for obj in env.objects:
        if obj.type.name == "SpriteAtlas":
            atlas = obj.read()
            if atlas.m_Name not in ("Bloons", "UiBloonIcons", "MonkeyKnowledgeUi",
                                    "PowerIcons", "MonkeyIcons", "UiEmoteIcons"):
                continue
            for ptr in atlas.m_PackedSprites:
                sprite = objects.get(ptr.path_id)
                if sprite is not None:
                    yield f"{atlas.m_Name}[{sprite.peek_name()}]", sprite
    for obj in objects.values():
        if obj.type.name == "Texture2D" and model_texture(obj.peek_name()):
            yield "mesh:" + obj.peek_name(), obj


def collect(data, archive, tables, refs, web, library, progress):
    import UnityPy
    from PIL import Image

    from .sprites import bundles

    doc, groups = plan(tables, refs, *game_art(archive))
    catalog = (data / "StreamingAssets/aa/catalog.bin").read_bytes()
    mapping = addresses(catalog, groups)
    for ref, group in list(groups.items()):
        if group == "bosses" and ref in mapping:
            defeat = mapping[ref].removesuffix(".png") + "Defeat.png"
            doc.setdefault("defeat", {})[ref] = defeat
            groups[defeat] = "bosses"
    lookup = {}
    for ref in groups:
        lookup.setdefault(mapping.get(ref, ref), []).append(ref)
    files = {}
    inventory = {}
    errors = {}
    library.mkdir(parents=True, exist_ok=True)
    web.mkdir(parents=True, exist_ok=True)

    def scan(bundle):
        env = UnityPy.load(str(bundle))
        options = {}
        for key, obj in candidates(env):
            extra = supplemental(key)
            if extra:
                section, name = extra
                if key not in lookup:
                    lookup[key] = [key]
                    groups[key] = "abilities" if section == "buttons" else section
                doc.setdefault(section, {})[name] = lookup[key][0]
            damage = re.fullmatch(r"Bloons\[(\w+?)(?:Damage|DS)([1-4])\]", key)
            if damage:
                base = f"Bloons[{damage[1]}]"
                if base in groups:
                    doc.setdefault("damage", {}).setdefault(base, {})[damage[2]] = key
                    lookup[key] = [key]
                    groups[key] = "damage"
            if key in lookup or key.startswith("mesh:"):
                options.setdefault(key, []).append(obj)
        for key, choices in options.items():
            if key in inventory:
                continue
            # Standalone textures retain transparent padding. Atlas entries use Sprite.
            for obj in sorted(choices, key=lambda o: o.type.name != "Texture2D"):
                try:
                    pic = obj.read().image.convert("RGBA")
                    if not pic.getbbox() and not key.startswith("mesh:"):
                        raise ValueError("Empty image")
                except Exception as exc:
                    errors[key] = str(exc)[:180]
                    continue
                info = metadata(obj, pic)
                group = "models" if key.startswith("mesh:") else groups[lookup[key][0]]
                stem = group + "/" + filename(info["name"], key)
                raw = library / (stem + ".png")
                raw.parent.mkdir(parents=True, exist_ok=True)
                pic.save(raw, compress_level=1)
                inventory[key] = {**info, "file": stem + ".png"}
                if group != "models":
                    limit = 512 if group in ("bosses", "heroes", "hero-extras") else 256
                    pic.thumbnail((limit, limit), Image.Resampling.LANCZOS)
                    target = web / (stem + ".webp")
                    target.parent.mkdir(parents=True, exist_ok=True)
                    pic.save(target, "WEBP", quality=92, method=4)
                    for ref in lookup[key]:
                        files[ref] = stem + ".webp"
                break

    for prefix in ("sprite_atlases", "asset_library", "asset_references"):
        for bundle in bundles(data, prefix):
            progress("Reading additional artwork from " + bundle.name)
            scan(bundle)
    missing = sorted(set(groups) - files.keys())
    issues = [f"{ref}: {errors.get(mapping.get(ref, ref), 'missing')}" for ref in missing]
    issues.extend(f"{k}: {v}" for k, v in errors.items() if k.startswith("mesh:") and k not in inventory)
    # Guard against silent omissions when a bundle or a full category disappears.
    counts = {
        "hero variants": (sum(len(v) for v in doc["heroes"].values()), 52),
        "Corvus spells": (len(doc.get("spells", {})), 16),
        "Geraldo shop icons": (len(doc.get("shop", {})), 41),
        "damage sprites": (sum(len(v) for v in doc.get("damage", {}).values()), 50),
        "model textures": (sum(k.startswith("mesh:") for k in inventory), 79),
        "boss defeat portraits": (len(doc.get("defeat", {})), 14),
    }
    for label, (found, expected) in counts.items():
        if found < expected:
            issues.append(f"{label}: found {found}, expected at least {expected}")
    doc["files"] = files
    doc["missing"] = missing
    (web / "manifest.json").write_text(json.dumps(doc, sort_keys=True), encoding="utf8")
    (library / "manifest.json").write_text(
        json.dumps({"objects": inventory, "addresses": mapping}, sort_keys=True), encoding="utf8"
    )
    return len(set(files.values())), len(inventory), issues
