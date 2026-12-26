"""Read-only Steam input checks and version-aware snapshot comparisons."""

import hashlib
import json
import re
from collections import Counter
from pathlib import Path

from . import profile, sources, sprites

GAMEPLAY = ("game_model", "game_data", "localization")
ART = ("sprite_atlases", "asset_library", "asset_references")


def game_data(source):
    root = Path(source).resolve()
    data = root if root.name.lower() == "bloonstd6_data" else root / "BloonsTD6_Data"
    if not data.is_dir():
        raise ValueError("Expected a Steam game folder containing BloonsTD6_Data")
    return data


def steam_build(data):
    manifest = data.parent.parent.parent / "appmanifest_960090.acf"
    if not manifest.is_file():
        return None
    fields = dict(re.findall(r'"([^"]+)"\s*"([^"]*)"', manifest.read_text(encoding="utf-8-sig")))
    if fields.get("installdir", "").casefold() != data.parent.name.casefold():
        return None
    return fields.get("buildid")


def fingerprint(source):
    """Compare contents by role. Unity's hash suffix and file timestamps can change."""
    data = game_data(source)
    build_id = steam_build(data)
    files = {k: [sources.gameplay_bundle(data, k)] for k in GAMEPLAY}
    files.update({k: sprites.bundles(data, k) for k in ART})
    catalog = data / "StreamingAssets/aa/catalog.bin"
    files["catalog"] = [catalog] if catalog.is_file() else []
    hashes = {k: sorted(sources.digest(p) for p in paths) for k, paths in files.items()}
    if steam_build(data) != build_id:
        raise ValueError("Steam build changed during inspection. Retry after the update finishes.")
    return {"steamBuild": build_id, "hashes": hashes}


def model_digest(source, expected):
    import UnityPy

    bundle = sources.gameplay_bundle(game_data(source), "game_model")
    payload = bundle.read_bytes()
    if hashlib.sha256(payload).hexdigest() != expected:
        raise ValueError("Model bundle changed during inspection")
    env = UnityPy.load(payload)
    matches = []
    for obj in env.objects:
        if obj.type.name != "TextAsset":
            continue
        asset = obj.read()
        if asset.m_Name.split(".")[0] == "sim_model":
            raw = asset.m_Script
            if isinstance(raw, str):
                raw = raw.encode("utf8", "surrogateescape")
            matches.append(hashlib.sha256(raw).hexdigest())
    if len(matches) != 1:
        raise ValueError("Expected one sim_model in installed game_model bundle")
    return matches[0]


def baseline(folder):
    if folder is None:
        return None
    folder = Path(folder)
    doc = json.loads((folder / "manifest.json").read_bytes())
    meta = doc["metadata"]
    if meta.get("installation"):
        return meta["installation"]
    # Old direct builds retained only the gameplay bundles. Never infer their
    # art state from the current installation or the encoded website images.
    hashes = {}
    for key in GAMEPLAY:
        items = [digest for path, digest in doc["checksums"].items()
                 if path.startswith(f"raw/{key}_assets_all_") and path.endswith(".bundle")]
        if len(items) == 1:
            hashes[key] = items
    if len(hashes) != len(GAMEPLAY):
        raise ValueError("Update checks require a direct Steam snapshot")
    return {"steamBuild": None, "hashes": hashes}


def latest(root):
    for path in sorted(Path(root).glob("*/manifest.json"), reverse=True):
        if path.parent.name.startswith("."):
            continue
        try:
            baseline(path.parent)
        except ValueError:
            continue
        return path.parent
    return None


def difference(before, after):
    old, new = before["hashes"], after["hashes"]
    changed = sorted(k for k in old.keys() & new.keys() if old[k] != new[k])
    unknown = sorted(old.keys() ^ new.keys())
    a, b = before.get("steamBuild"), after.get("steamBuild")
    return {"changed": changed, "uncompared": unknown, "beforeBuild": a, "afterBuild": b,
            "buildChanged": a != b if a and b else None}


def inspect(source, folder=None):
    current = fingerprint(source)
    previous = baseline(folder)
    model = model_digest(source, current["hashes"]["game_model"][0])
    report = {
        "baseline": str(folder) if folder else None,
        "modelSHA256": model, "supported": model == profile.MODEL_HASH,
        "steamBuild": current["steamBuild"],
        "missing": [key for key, hashes in current["hashes"].items() if not hashes],
    }
    if previous is None:
        report["status"] = "initial"
    else:
        report.update(difference(previous, current))
        old = json.loads((Path(folder) / "manifest.json").read_bytes())["metadata"]
        report["modelChanged"] = old["modelSHA256"] != model
        if report["modelChanged"] or report["changed"] or report["buildChanged"]:
            report["status"] = "changed"
        elif report["uncompared"]:
            report["status"] = "incomplete-baseline"
        else:
            report["status"] = "unchanged"
    return report, current


def image_diff(before, after, left_meta, right_meta):
    def images(folder):
        checks = json.loads((Path(folder) / "manifest.json").read_bytes())["checksums"]
        return {k: v for k, v in checks.items() if k.startswith("web/") and k.endswith(".webp")}

    a, b = images(before), images(after)
    if not a or not b:
        return {"status": "unavailable"}
    complete = not (left_meta["artReview"] or right_meta["artReview"])
    collections_a = {key.split("/")[1] for key in a}
    collections_b = {key.split("/")[1] for key in b}
    unmatched = collections_a ^ collections_b
    complete = complete and not unmatched
    report = {"status": "complete" if complete else "partial",
              "uncomparedCollections": sorted(unmatched),
              "changed": sorted(k for k in a.keys() & b.keys() if a[k] != b[k])}
    if complete:
        report["added"] = sorted(b.keys() - a.keys())
        report["removed"] = sorted(a.keys() - b.keys())
    return report


def summarize(result):
    counts = Counter(change["table"] for change in result["changes"])
    transitions = Counter()
    for change in result["changes"]:
        if change["table"] == "Mechanics" and "Base" in change.get("fields", {}):
            old, new = (json.loads(v) if v else {} for v in change["fields"]["Base"])
            for target in old.keys() & new.keys():
                if old[target] != new[target]:
                    transitions[f"{old[target]} to {new[target]}"] += 1
    return {"byTable": dict(sorted(counts.items())),
            "mechanicsTransitions": dict(sorted(transitions.items())),
            "added": sum("added" in c for c in result["changes"]),
            "removed": sum("removed" in c for c in result["changes"]),
            "modified": sum("fields" in c for c in result["changes"])}


# Evidence rows can repeat. Compare their multiplicity without depending on
# internal indices, binary offsets or the order Unity enumerates objects.
EVIDENCE = {
    "WeaponLinks": ("Scope", "Weapon", "Projectile", "Interval", "Pierce"),
    "DamagePaths": ("Scope", "Kind", "Effect", "Damage field", "Blocked mask",
                    "Tick interval", "Duration field", "Reference chain"),
    "AbilityLinks": ("Ability", "Alias", "Cooldown field"),
    "SupportLinks": ("Scope", "Label"),
    "Freeplay": ("Source name", "Bloon", "Count", "Raw min", "Raw max", "Test marker"),
}


def evidence_diff(before, after):
    report = {"tables": {}, "skipped": []}
    for table, fields in EVIDENCE.items():
        paths = [Path(folder) / "web" / (table + ".json") for folder in (before, after)]
        if not all(p.is_file() for p in paths):
            report["skipped"].append(table)
            continue
        if table != "Freeplay":
            fields = ("Owner", "Build or level") + fields
        left, right = (
            Counter(tuple(row[k] for k in fields) for row in json.loads(p.read_bytes()))
            for p in paths
        )
        report["tables"][table] = {
            label: [{"row": dict(zip(fields, key)), "copies": count}
                    for key, count in sorted(delta.items(), key=lambda item: repr(item[0]))]
            for label, delta in (("added", right - left), ("removed", left - right))
        }
    return report
