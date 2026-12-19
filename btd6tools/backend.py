"""Filesystem service shared by the CLI and any future UI."""

import hashlib
import json
import shutil
import sqlite3
import tempfile
import zipfile
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from . import artwork, profile, sources, sprites


def dump(obj):
    return json.dumps(
        obj, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":")
    )


def write(path, obj):
    path.write_text(dump(obj) + "\n", encoding="utf8")


def prepare(raw, *, refs=None):
    model, loc, rounds = sources.read_gameplay(raw)
    fingerprint = hashlib.sha256(model).hexdigest()
    known = fingerprint == profile.MODEL_HASH
    tables = profile.decode(model, loc, artwork=refs) if known else {}
    if known:
        if (
            len(rounds.get("DefaultRoundSet", [])) != 140
            or len(rounds.get("AlternateRoundSet", [])) != 140
        ):
            raise ValueError("Missing standard or alternate rounds")
        if any(not r["Description"] for r in tables["Upgrades"]):
            raise ValueError("Missing English upgrade descriptions")
        for key, count in {
            "BuildReview": 1742,
            "BuildScreens": 1742,
            "Upgrades": 419,
            "Heroes": 360,
            "Knowledge": 145,
            "Bloons": 235,
        }.items():
            if len(tables[key]) != count:
                raise ValueError("Count mismatch for " + key)
    tables["Rounds"] = [
        {"Set": name, "Round": j, "Groups": g}
        for name, values in rounds.items()
        for j, g in enumerate(values, 1)
    ]
    tables["English"] = [{"ID": k, "Text": v} for k, v in loc.items()]
    return fingerprint, known, tables


# Friendly SQL tables use a synthetic key for repeated evidence and natural keys for entities.
KEYS = {
    "BuildReview": ["Tower", "Build"],
    "BuildScreens": ["Tower", "Build"],
    "Upgrades": ["Tower", "Build"],
    "Heroes": ["Hero", "Level"],
    "Bloons": ["ID"],
    "Knowledge": ["ID"],
    "English": ["ID"],
    "Rounds": ["Set", "Round"],
}


def ident(s):
    return '"' + s.replace('"', '""') + '"'


def sqlvalue(v):
    return dump(v) if isinstance(v, (list, dict)) else v


def save_db(path, tables, meta):
    with closing(sqlite3.connect(path)) as conn, conn:
        conn.execute("CREATE TABLE metadata(key TEXT PRIMARY KEY, value TEXT)")
        conn.executemany(
            "INSERT INTO metadata VALUES (?,?)", [(k, dump(v)) for k, v in meta.items()]
        )
        for name, rows in tables.items():
            if not rows:
                continue
            cols = list(rows[0])
            fields = []
            for k in cols:
                sample = next((r[k] for r in rows if r[k] not in ("", None)), None)
                typ = (
                    "INTEGER"
                    if isinstance(sample, int)
                    else "REAL"
                    if isinstance(sample, float)
                    else "TEXT"
                )
                fields.append(ident(k) + " " + typ)
            if name in KEYS:
                fields.append("PRIMARY KEY (" + ",".join(map(ident, KEYS[name])) + ")")
            conn.execute("CREATE TABLE " + ident(name) + " (" + ", ".join(fields) + ")")
            conn.executemany(
                "INSERT INTO "
                + ident(name)
                + " VALUES ("
                + ",".join("?" for _ in cols)
                + ")",
                ([sqlvalue(r[k]) for k in cols] for r in rows),
            )
        if conn.execute("PRAGMA integrity_check").fetchone() != ("ok",):
            raise ValueError("SQLite integrity check failed")


def publish_files(folder, tables, meta):
    # Derived views live under web. Personal strategy notes have a separate lifecycle.
    files = {}
    for k, rows in tables.items():
        if k == "English":
            continue
        name = k + ".json"
        write(folder / name, rows)
        files[k] = name
    if "BuildReview" in tables:

        def index(name):
            return {(r["Tower"], r["Build"]): r for r in tables[name]}

        screens = index("BuildScreens")
        upgrades = index("Upgrades")
        builds = []
        for r in tables["BuildReview"]:
            key = (r["Tower"], r["Build"])
            builds.append(
                {**r, "upgrade": upgrades.get(key), "candidateFilters": screens[key]}
            )
        write(folder / "builds.json", builds)
        files["builds"] = "builds.json"
    if (folder / "sprites/manifest.json").is_file():
        files["art"] = "sprites/manifest.json"
    if (folder / "art/manifest.json").is_file():
        files["artwork"] = "art/manifest.json"
    write(
        folder / "index.json",
        {
            **meta,
            "files": files,
            "notice": "Inferred model fields. Open is a compatible mask, not proof of targeting or damage. Review is unresolved.",
        },
    )


def verify(folder):
    folder = Path(folder)
    doc = json.loads((folder / "manifest.json").read_text(encoding="utf8"))
    actual = {
        p.relative_to(folder).as_posix()
        for p in folder.rglob("*")
        if p.is_file() and p != folder / "manifest.json"
    }
    if (
        set(doc["checksums"]) != actual
        or not {"game.sqlite", "web/index.json", "raw/gameplay.zip"} <= actual
    ):
        raise ValueError("Snapshot file list mismatch")
    for rel, h in doc["checksums"].items():
        p = folder / rel
        if folder.resolve() not in p.resolve().parents or sources.digest(p) != h:
            raise ValueError("Verification failed for " + rel)
    return doc["metadata"]


def build(
    source, root, art=None, label=None, *, auto_art=True, progress=lambda message: None
):
    """Create a new self-contained snapshot. Never update an existing directory."""
    source = Path(source).resolve()
    root = Path(root).resolve()
    if not source.exists():
        raise ValueError("Missing input: " + str(source))
    export_folder = None
    if source.is_dir() and (
        (source / "TextAsset").is_dir() or (source / "GameArchive").is_dir()
    ):
        export_folder = sources.find_export(source)
    input_dir = export_folder or source
    if input_dir.is_dir() and (input_dir == root or input_dir in root.parents):
        raise ValueError("Store snapshots outside the source tree")
    root.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix=".building-", dir=root))
    try:
        raw = work / "raw"
        raw.mkdir()
        archive = raw / "gameplay.zip"
        if export_folder:
            progress("Reading earlier extraction from " + str(export_folder))
            sources.from_export(export_folder, archive)
        elif source.is_dir():
            progress("Reading gameplay bundles...")
            sources.from_unity(source, raw)
        else:
            shutil.copyfile(source, archive)
            if sources.digest(source) != sources.digest(archive):
                raise ValueError("Input changed during copy")
        refs = {"abilities": {}, "heroes": {}}
        fingerprint, known, tables = prepare(archive, refs=refs)
        web = work / "web"
        web.mkdir()
        images = 0
        extra = archived = 0
        missing = []
        art_source = "none"
        if art and Path(art).is_file():
            art_source = "art archive"
            images, used = sources.artwork(Path(art), web / "sprites")
            expected = {(x["Tower"], x["Build"]) for x in tables.get("Upgrades", [])}
            expected.update(
                (x["Tower"], "0-0-0") for x in tables.get("BuildReview", [])
            )
            if not expected <= used:
                raise ValueError(
                    "Artwork missing for one or more tower or upgrade builds"
                )
        elif art or (source.is_dir() and auto_art and known):
            data = (
                source
                if source.name.lower().endswith("_data")
                else source / "BloonsTD6_Data"
            )
            if art:
                data = Path(art)
            elif export_folder:
                data = next(
                    (
                        p / "RawAssets/SpriteDataStorage"
                        for p in export_folder.parents
                        if (p / "RawAssets/SpriteDataStorage/inventory.csv").is_file()
                    ),
                    source / "RawAssets/SpriteDataStorage",
                )
            png = bool(art or export_folder)
            art_source = "PNG inventory" if png else "Unity"
            progress("Matching tower artwork from " + str(data) + " ...")
            try:
                images, missing = sprites.collect(
                    data, web / "sprites", png=png,
                    library=None if png else work / "artwork/towers",
                )
            except Exception as exc:
                if art:
                    raise
                shutil.rmtree(web / "sprites", ignore_errors=True)
                shutil.rmtree(work / "artwork/towers", ignore_errors=True)
                missing = ["Artwork import failed: " + str(exc)]
            if not png:
                progress("Resolving bloons, hero skins, abilities and Knowledge...")
                try:
                    extra, archived, issues = artwork.collect(
                        data, archive, tables, refs, web / "art",
                        work / "artwork/extended", progress,
                    )
                    missing.extend(issues)
                except Exception as exc:
                    shutil.rmtree(web / "art", ignore_errors=True)
                    shutil.rmtree(work / "artwork/extended", ignore_errors=True)
                    missing.append("Extended artwork import failed: " + str(exc))
            if missing:
                write(raw / "art-review.json", missing)
        now = datetime.now(timezone.utc)
        meta = {
            "schema": 1,
            "created": now.isoformat(),
            "versionLabel": label,
            "modelSHA256": fingerprint,
            "status": "decoded" if known else "partial-unknown-model",
            "images": images + extra,
            "towerImages": images,
            "extendedImages": extra,
            "archivedImages": archived + (images if art_source == "Unity" else 0),
            "artSource": art_source,
            "artReview": len(missing),
            "readIssues": len(json.loads((raw / "issues.json").read_text()))
            if (raw / "issues.json").exists()
            else 0,
            "counts": {k: len(v) for k, v in tables.items()},
        }
        save_db(work / "game.sqlite", tables, meta)
        publish_files(web, tables, meta)
        write(
            work / "manifest.json",
            {
                "metadata": meta,
                "checksums": {
                    p.relative_to(work).as_posix(): sources.digest(p)
                    for p in work.rglob("*")
                    if p.is_file()
                },
            },
        )
        verify(work)
        final = root / (now.strftime("%Y%m%dT%H%M%S%fZ-") + fingerprint[:10])
        work.rename(final)
        return final, meta
    except BaseException:
        shutil.rmtree(work, ignore_errors=True)
        raise


def export(folder, target):
    folder = Path(folder).resolve()
    target = Path(target).resolve()
    meta = verify(folder)
    if meta["status"] != "decoded":
        raise ValueError("Website package withheld for unknown model")
    if folder in target.parents:
        raise ValueError("Write the package outside the snapshot")
    with target.open("xb") as f:
        try:
            with zipfile.ZipFile(f, "w", zipfile.ZIP_DEFLATED) as z:
                web = folder / "web"
                for p in sorted(web.rglob("*")):
                    if p.is_file():
                        z.write(p, p.relative_to(web).as_posix())
        except BaseException:
            f.close()
            target.unlink(missing_ok=True)
            raise
    return target


def compare(before, after):
    """Use semantically stable keys. Never turn an unsupported model into mass deletions."""
    result = {"changes": [], "skipped": []}
    for side, folder in [("before", before), ("after", after)]:
        result[side] = verify(folder)
    for name, keys in KEYS.items():
        if not all(result[k]["counts"].get(name) for k in ["before", "after"]):
            result["skipped"].append(name)
            continue

        def records(folder, keys=keys, name=name):
            with closing(
                sqlite3.connect(
                    (Path(folder) / "game.sqlite").resolve().as_uri() + "?mode=ro",
                    uri=True,
                )
            ) as db:
                db.row_factory = sqlite3.Row
                return {
                    tuple(r[k] for k in keys): dict(r)
                    for r in db.execute("SELECT * FROM " + ident(name))
                }

        a = records(before)
        b = records(after)
        for key in sorted(a.keys() | b.keys()):
            if a.get(key) == b.get(key):
                continue
            change = {"table": name, "key": list(key)}
            if key not in a:
                change.update(added=b[key])
            elif key not in b:
                change.update(removed=a[key])
            else:
                change.update(
                    fields={
                        k: [v, b[key].get(k)]
                        for k, v in a[key].items()
                        if v != b[key].get(k)
                    }
                )
            result["changes"].append(change)
    return result
