"""CLI layer. Keep logic in backend.py for future GUI use."""

import argparse
import json
import os
import sys
from pathlib import Path

from . import backend, sources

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
