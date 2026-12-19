"""Resolve the tower artwork catalog from local Unity objects or an earlier PNG dump."""

import csv
import json
import logging
from pathlib import Path

log = logging.getLogger(__name__)


def signature(image):
    # A small color sample against a neutral background distinguishes identical names.
    from PIL import Image

    pic = image.convert("RGBA")
    bg = Image.new("RGB", pic.size, (100, 100, 100))
    bg.paste(pic, mask=pic.getchannel("A"))
    return bg.resize((8, 8), Image.Resampling.BOX).tobytes()


def bundles(data, prefix):
    paths = sorted(data.rglob(prefix + "_assets_all_*.bundle"))
    return [p for p in paths if p.parent.name.lower() == "full"] or paths


def unity_images(data, wanted, *, with_object=False):
    files = bundles(data, "sprite_atlases") + bundles(data, "asset_library")
    # The special portrait lives in asset_references. Load it separately so
    # unrelated objects there cannot compete with the regular tower artwork.
    special = {"555-SuperMonkey"}.intersection(wanted)
    references = bundles(data, "asset_references") if special else []
    if not files and not references:
        raise ValueError("No tower artwork bundles")
    if files:
        yield from _bundle_images(files, wanted, with_object)
    if references:
        yield from _bundle_images(references, special, with_object)


def _bundle_images(files, wanted, with_object):
    import UnityPy

    env = UnityPy.load(*(str(p) for p in files))
    errors = 0
    for obj in env.objects:
        if obj.type.name not in {"Texture2D", "Sprite"}:
            continue
        try:
            name = obj.peek_name()
            if name not in wanted:
                continue
            pic = obj.read().image
        except Exception as exc:  # noqa: BLE001 - Unity decoding can fail per object
            errors += 1
            if errors <= 3:
                log.warning("Artwork object %s: %s", obj.path_id, exc)
            continue
        yield (name, pic, obj) if with_object else (name, pic)
    if errors:
        log.warning("%d artwork objects could not be read", errors)


def png_images(src, wanted):
    from PIL import Image

    src = src.resolve()
    with (src / "inventory.csv").open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            name = row["Name"]
            if name not in wanted:
                continue
            p = (src / row["Relative file"].replace("\\", "/")).resolve()
            if src not in p.parents or p.suffix.lower() != ".png" or not p.is_file():
                continue
            with Image.open(p) as im:
                yield name, im.copy()


def collect(source, target, *, png=False, library=None):
    catalog = json.loads(
        Path(__file__).with_name("catalog.json").read_text(encoding="utf8")
    )
    wanted = {}
    for rel, info in catalog["matches"].items():
        for name in info["names"]:
            wanted.setdefault(name, []).append((rel, bytes.fromhex(info["sample"])))
    if png:
        stream = png_images(source, wanted)
    else:
        stream = unity_images(source, wanted, with_object=library is not None)
    inventory = {}
    best = {}
    for name, im, *objects in stream:
        sig = signature(im)
        ranked = sorted(
            (sum(abs(a - b) for a, b in zip(sig, ref)) / len(ref), rel)
            for rel, ref in wanted[name]
        )
        if len(ranked) > 1 and ranked[1][0] - ranked[0][0] < 1:
            continue
        for delta, rel in ranked[:1]:
            score = (delta, -im.width * im.height)
            if delta > 12 or (rel in best and best[rel] <= score):
                continue
            p = target / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            pic = im.convert("RGBA")
            if library is not None and objects:
                from .artwork import metadata

                raw = (library / rel).with_suffix(".png")
                raw.parent.mkdir(parents=True, exist_ok=True)
                pic.save(raw, compress_level=1)
                inventory[rel] = {
                    **metadata(objects[0], im),
                    "file": raw.relative_to(library).as_posix(),
                }
            limit = 256 if "/icons/" in rel else 512
            pic.thumbnail((limit, limit), 3)
            pic.save(p, "WEBP", quality=92, method=4)
            best[rel] = score
    if inventory:
        (library / "manifest.json").write_text(json.dumps(inventory), encoding="utf8")
    rows = []
    for row in catalog["rows"]:
        if row["portrait"] not in best:
            continue
        if row["icon"] not in best:
            row["icon"] = None
        rows.append(row)
    if best:
        (target / "manifest.json").write_text(
            json.dumps(rows, ensure_ascii=False), encoding="utf8"
        )
    return len(best), sorted(catalog["matches"].keys() - best.keys())
