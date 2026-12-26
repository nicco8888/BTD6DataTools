"""CLI layer. Keep logic in backend.py for future GUI use."""

import argparse
import json
import os
import sys
from pathlib import Path

from . import backend, mechanics, sources

DEFAULT = (
    Path(r"C:\Documents\BTD6 Assets\Snapshots")
    if os.name == "nt"
    else Path.home() / "BTD6DataTools-data"
)


def main(argv=None):
    p = argparse.ArgumentParser(
        prog="btd6", description="Build and inspect local BTD6 snapshots."
    )
    cmds = p.add_subparsers(dest="cmd", required=True)
    b = cmds.add_parser("build", help="Import a gameplay ZIP or Steam game folder")
    b.add_argument("source", type=Path, nargs="?", help="Omit to search Steam")
    art = b.add_mutually_exclusive_group()
    art.add_argument(
        "--art", type=Path, help="SpriteDataStorage directory or legacy artwork ZIP"
    )
    art.add_argument("--no-art", action="store_true", help="Read gameplay only")
    b.add_argument("--label", help="Optional game version or personal label")
    for v in (b, cmds.add_parser("list", help="List saved snapshots")):
        v.add_argument("--root", type=Path, default=DEFAULT)
    cmds.add_parser("detect", help="Locate Steam installation")
    desktop = cmds.add_parser("desktop", help="Launch the local BTD6 Field Guide")
    desktop.add_argument("--root", type=Path, help="Folder containing snapshots")
    guide = cmds.add_parser("guide", help="Export a self-contained HTML guide")
    guide.add_argument("snapshot", type=Path)
    guide.add_argument("output", type=Path)
    guide.add_argument("--notes", type=Path, help="Include a local crosspaths.json file")
    update = cmds.add_parser("updates", help="Check Steam inputs against a previous snapshot")
    update.add_argument("snapshot", nargs="?", type=Path, help="Default: latest direct build under root")
    update.add_argument("--source", type=Path, help="Steam game folder")
    update.add_argument("--root", type=Path, help="Defaults to the desktop snapshot collection")
    update.add_argument("--refresh", action="store_true", help="Build only for a change or missing baseline")
    audit = cmds.add_parser("audit", help="Summarize mechanics and compare optional playtests")
    audit.add_argument("snapshot", type=Path)
    audit.add_argument("--observations", type=Path, help="Separate JSON file of in-game trials")
    check = cmds.add_parser("check", help="Screen one tower build or hero level against bloon properties")
    check.add_argument("snapshot", type=Path)
    check.add_argument("owner", help="Tower or hero name from the snapshot")
    check.add_argument("build", help="Build code, paragon or hero level")
    check.add_argument("target", nargs="?", choices=mechanics.TARGETS)
    check.add_argument("--camo", action="store_true")
    check.add_argument("--frozen", action="store_true")
    check.add_argument("--village", choices=["radar", "mib"])
    check.add_argument("--knowledge", action="append", choices=mechanics.KNOWLEDGE, default=[])
    check.add_argument("--ability", type=int, help="Isolate one ability by model ID")
    for op in ["verify", "export"]:
        cmd = cmds.add_parser(op)
        cmd.add_argument("snapshot", type=Path)
        if op == "export":
            cmd.add_argument("target", type=Path)
    d = cmds.add_parser("diff", help="Compare keyed tables and write a JSON report")
    d.add_argument("before", type=Path)
    d.add_argument("after", type=Path)
    d.add_argument("target", type=Path)
    args = p.parse_args(argv)
    try:
        if args.cmd == "detect":
            print(sources.discover())
        elif args.cmd == "desktop":
            from . import desktop

            return desktop.main(args.root)
        elif args.cmd == "guide":
            from . import guide

            notes = json.loads(args.notes.read_bytes()) if args.notes else {}
            print(guide.export(args.snapshot, args.output, notes))
        elif args.cmd == "updates":
            from .desktop import default_root

            report = backend.check_updates(
                args.source or sources.discover(), args.root or default_root(), args.snapshot,
                refresh=args.refresh, progress=lambda msg: print(msg, file=sys.stderr, flush=True),
            )
            print(json.dumps(report, indent=2))
            if not report["supported"]:
                return 2
            if report.get("guideError"):
                return 1
        elif args.cmd == "audit":
            print(json.dumps(backend.audit(args.snapshot, args.observations), indent=2))
        elif args.cmd == "check":
            result = backend.check(
                args.snapshot, args.owner, args.build, args.target, camo=args.camo,
                frozen=args.frozen, village=args.village, knowledge=args.knowledge,
                ability=args.ability,
            )
            print(json.dumps(result, indent=2))
        elif args.cmd == "build":
            source = args.source
            if source is None:
                try:
                    source = sources.discover()
                except ValueError:
                    source = DEFAULT.parent
                    if os.name != "nt" or not (source / "GameArchive").is_dir():
                        raise
                    print(
                        "Steam not found. Using a previous local extraction, which may be older."
                    )
            print("Reading", source, flush=True)
            path, meta = backend.build(
                source,
                args.root,
                args.art,
                args.label,
                auto_art=not args.no_art,
                progress=lambda line: print(line, flush=True),
            )
            print("Snapshot:", path)
            print("Records:", meta["counts"])
            if meta["mechanicsIssues"]:
                print("Mechanics checks need review. See web/MechanicsChecks.json")
            print("Artwork:", meta["images"])
            if meta["archivedImages"]:
                print(
                    f"  {meta['towerImages']} tower and {meta['extendedImages']} additional WebPs"
                )
                print("Original-resolution PNGs:", meta["archivedImages"], "in", path / "artwork")
            if meta["artReview"]:
                print("Artwork incomplete. See", path / "raw/art-review.json")
            if meta["readIssues"]:
                print("See raw/issues.json for Unity read issues.")
            if meta["status"] != "decoded":
                print(
                    "Unknown model. Raw files, English and readable rounds preserved. No binary stats or website ZIP.",
                    file=sys.stderr,
                )
                return 2
            print("Website data:", backend.export(path, path.with_suffix(".web.zip")))
        elif args.cmd == "verify":
            print("Verified", backend.verify(args.snapshot)["modelSHA256"])
        elif args.cmd == "export":
            print(backend.export(args.snapshot, args.target))
        elif args.cmd == "list":
            for path in sorted(args.root.glob("*/manifest.json")):
                if not path.parent.name.startswith("."):
                    m = json.loads(path.read_text(encoding="utf8"))["metadata"]
                    print(path.parent, m["status"], m["versionLabel"] or "-")
        elif args.cmd == "diff":
            if any(
                f.resolve() in args.target.resolve().parents
                for f in [args.before, args.after]
            ):
                raise ValueError("Write report outside snapshots")
            report = backend.compare(args.before, args.after)
            with args.target.open("x", encoding="utf8") as file:
                json.dump(report, file, indent=2, ensure_ascii=False)
            print(len(report["changes"]), "changes. Skipped:", report["skipped"])
        return 0
    except Exception as exc:  # noqa: BLE001 - report adapter errors at the CLI boundary
        print(f"Error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
