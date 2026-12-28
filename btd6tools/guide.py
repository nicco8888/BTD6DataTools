"""Read immutable snapshot tables and assemble the offline decision guide."""

import base64
import hashlib
import io
import json
import re
from collections import defaultdict
from pathlib import Path

from . import crosspaths, mechanics, references, strategy, rounds, intelligence
from .crosspaths import main_codes, options

STATIC = Path(__file__).with_name("ui")


def read(path, default=None):
    return json.loads(path.read_bytes()) if path.is_file() else default


class Snapshot:
    def __init__(self, folder):
        self.folder = Path(folder).resolve()
        self.web = self.folder / "web"
        doc = read(self.folder / "manifest.json")
        self.meta = doc["metadata"]
        self.checks = doc["checksums"]
        self.paths = {
            k[4:] for k in self.checks if k.startswith("web/") and k.endswith(".webp")
        }
        self.rows = {}
        self.towers = {}
        self.heroes = {}
        self.intel = {}
        self.icons = {}
        self.gallery = []
        self.rounds = {}
        self.status = "Ready"
        if self.meta["status"] != "decoded":
            self.status = "Unsupported model. Only the snapshot tools are available."
            return
        if "web/Mechanics.json" not in self.checks:
            self.status = "This snapshot predates mechanics. Build a new snapshot to use the guide."
            return
        rows = self.table("Mechanics")
        if not rows or any("Category" not in row for row in rows):
            self.status = "This snapshot predates tower class corrections. Build a new snapshot to use the guide."
            return
        for row in rows:
            self.rows[row["Owner"], row["Build"]] = row
        self._assemble()

    def get(self, rel):
        path = (self.web / rel).resolve()
        key = "web/" + rel
        if self.web not in path.parents or key not in self.checks:
            raise ValueError("Missing or invalid snapshot entry")
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != self.checks[key]:
            raise ValueError("Checksum failed for " + rel)
        return raw

    def table(self, name, default=None):
        rel = name + ".json"
        if default is not None and "web/" + rel not in self.checks:
            return default
        return json.loads(self.get(rel))

    def _assemble(self):
        art = self.table("art/manifest", {})
        files = art.get("files", {})

        def picture(ref):
            rel = "art/" + files.get(ref, "")
            return rel if rel in self.paths else ""

        for target in mechanics.TARGETS:
            key = {"DDT": "DdtCamo", "Glass": "GlassBloon"}.get(target, target)
            ref = art.get("bloons", {}).get(key, {}).get("icon")
            if target == "Camo":
                ref = art.get("properties", {}).get(target)
            self.icons[target] = picture(ref)

        images = {(r["tower"], r["code"]): r for r in self.table("sprites/manifest", [])}
        for r in self.table("builds"):
            name, code = r["Tower"], r["Build"]
            row = self.rows[name, code]
            builds = self.towers.setdefault(name, {"category": row["Category"], "builds": {}})["builds"]
            upgrade = r["upgrade"] or {}
            pic = "sprites/" + images.get((name, code), {}).get("portrait", "")
            builds[code] = {
                "name": upgrade.get("Name", name), "desc": upgrade.get("Description", ""),
                "cost": upgrade.get("Cost", r["BasePrice"]), "total": r["EstimatedTotal"],
                "range": r["Range"], "pic": pic if pic in self.paths else "",
                **summary(row),
            }
        # Recompute for compatible historical snapshots without modifying them.
        names = ("AttackStats", "CrosspathEffects", "CrosspathSuggestions")
        if all("web/" + n + ".json" in self.checks for n in names):
            analysis = {n: self.table(n) for n in names}
        else:
            analysis = crosspaths.analyze({
                "BuildReview": self.table("BuildReview"), "Mechanics": list(self.rows.values()),
                "WeaponLinks": self.table("WeaponLinks"), "DamagePaths": self.table("DamagePaths"),
            })
        for table, field in zip(names, ("Attacks", "Effects", "Choices")):
            for row in analysis[table]:
                entry = self.towers[row["Tower"]]["builds"][row["Build"]]
                entry[field.lower()] = row[field]
                if "Units" in row:
                    entry["units"] = row["Units"]
        for tower in self.towers.values():
            builds = tower["builds"]
            for code in ["0-0-0", *main_codes(), "paragon"]:
                if code in builds:
                    builds[code]["options"] = options(code, builds)
                    if code in main_codes():
                        builds[code]["signature"] = crosspaths.signature(builds, code)

        strategy.attach(self.towers)
        self.rounds = rounds.reference(self.table("Rounds", []), self.table("Bloons", []))

        for r in self.table("Heroes"):
            name, level = r["Hero"], str(r["Level"])
            hero = self.heroes.setdefault(name, {"levels": {}, "skins": {}})
            hero["levels"][level] = {
                "desc": r["Description"], "range": r["Range field"],
                "income": r.get("Base round income", 0),
                "cost": r["Base price"], **summary(self.rows[name, level]),
            }
        for name, hero in self.heroes.items():
            for skin, info in art.get("heroes", {}).get(name, {}).items():
                hero["skins"][skin] = {
                    "name": name if info["default"] else info["name"],
                    "stages": [{"level": s["first"], "pic": picture(s["portrait"])}
                               for s in info["stages"]],
                }

        self.intel = intelligence.assemble(self.towers, self.heroes, self.table("Knowledge", []))

        labels = defaultdict(set)
        for key, record in images.items():
            for kind in ("portrait", "icon"):
                if record.get(kind):
                    labels["sprites/" + record[kind]].add(" ".join((*key, record["name"])))
        for r in self.table("Knowledge"):
            labels[picture(art.get("knowledge", {}).get(r["ID"]))].add(r["Name"])
        for r in self.table("AbilityModels"):
            labels[picture(art.get("abilities", {}).get(str(r["ID"])))].add(r["Name"] or "")
        for path in sorted(self.paths):
            name = re.sub(r"-[a-f0-9]{12}$", "", Path(path).stem)
            self.gallery.append([path, path.split("/")[-2], " · ".join(sorted(labels[path])) or name])

    def data(self, notes):
        return {
            "status": self.status, "meta": self.meta, "towers": self.towers,
            "heroes": self.heroes, "icons": self.icons, "targets": list(mechanics.TARGETS),
            "codes": main_codes(), "notes": notes, "rounds": self.rounds, "intel": self.intel,
        }


def summary(row):
    return {
        "base": row["Base"], "support": row["Support"], "mk": row["KnowledgeChanges"],
        "capabilities": mechanics.capabilities(row),
        "targetConditions": {
            target: sorted({p["condition"] for p in mechanics.evaluate(row, target, triggered=True, explain=True)["paths"]
                            if p["result"] == "Pass" and p.get("condition")})
            for target, state in row.get("Triggered", {}).items() if state == "Pass"
        },
        "references": list({e["title"] + e["claim"]: e for p in row.get("Paths", [])
                            for e in p.get("references", [])}.values()),
        "reviewReferences": references.review_evidence(row["Owner"]),
        "triggered": row.get("Triggered", {}),
        "conditions": sorted({p["condition"] for p in row.get("Paths", []) if p.get("condition")}),
        "abilities": row["Abilities"], "notes": row["Notes"],
    }


def page(payload):
    # Embedded data must remain plain text even when a note contains HTML.
    data = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    return (STATIC / "index.html").read_text(encoding="utf8").replace(
        "/*ICON*/", base64.b64encode((STATIC / "fieldguide.ico").read_bytes()).decode("ascii")
    ).replace(
        "/*STYLE*/", (STATIC / "style.css").read_text(encoding="utf8")
    ).replace("/*SCRIPT*/", "\n".join((STATIC / file).read_text(encoding="utf8")
                                    for file in ("scenarios.js", "play.js", "purchase.js", "intelligence.js", "app.js", "planner.js"))).replace(
        "/*PAYLOAD*/", data
    ).encode("utf8")


def export(snapshot, output, notes=None):
    """Build one portable HTML file. Only include pictures used by the guide."""
    from PIL import Image

    snap = snapshot if isinstance(snapshot, Snapshot) else Snapshot(snapshot)
    if not snap.towers:
        raise ValueError(snap.status)
    output = Path(output).resolve()
    if snap.folder in output.parents or output.suffix.lower() != ".html":
        raise ValueError("Choose a new .html file outside the snapshot")
    if output.exists():
        raise FileExistsError(output)
    data = snap.data(notes or {})
    pics = set(snap.icons.values())
    for tower in snap.towers.values():
        pics.update(r["pic"] for r in tower["builds"].values())
    for hero in snap.heroes.values():
        for skin in hero["skins"].values():
            pics.update(s["pic"] for s in skin["stages"])
    data["images"] = {}
    for rel in sorted(pics - {""}):
        buf = io.BytesIO()
        with Image.open(io.BytesIO(snap.get(rel))) as image:
            image.thumbnail((240, 240), Image.Resampling.LANCZOS)
            image.save(buf, "WEBP", quality=88)
        data["images"][rel] = "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode()
    html = page(data)
    with output.open("xb") as out:
        try:
            out.write(html)
        except OSError:
            out.close()
            output.unlink(missing_ok=True)
            raise
    return output
