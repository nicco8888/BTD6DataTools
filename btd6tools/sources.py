"""Adapters for the original gameplay ZIP and a Steam installation."""

import hashlib
import json
import os
import re
import shutil
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for part in iter(lambda: f.read(1024 * 1024), b""):
            h.update(part)
    return h.hexdigest()


def discover():
    """Search Steam libraries without starting the game."""
    roots = [
        Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Steam",
        Path.home() / ".steam/steam",
    ]
    if os.name == "nt":
        import winreg

        try:
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam"
            ) as key:
                roots.insert(0, Path(winreg.QueryValueEx(key, "SteamPath")[0]))
        except OSError:
            pass
    for root in roots.copy():
        vdf = root / "steamapps/libraryfolders.vdf"
        if vdf.is_file():
            roots.extend(
                Path(s.replace(chr(92) * 2, chr(92)))
                for s in re.findall(
                    r'"path"\s+"([^"]+)"', vdf.read_text(encoding="utf-8-sig")
                )
            )
    for root in dict.fromkeys(roots):
        for d in (root / "steamapps/common").glob("*"):
            if (d / "BloonsTD6_Data").is_dir():
                return d
    raise ValueError(
        "Steam installation not found. Pass the game folder or BTD6Gameplay.zip."
    )


def gameplay_bundle(data, prefix):
    paths = list(data.rglob(prefix + "_assets_all_*.bundle"))
    full = [p for p in paths if p.parent.name.lower() == "full"]
    candidates = full or paths
    if len(candidates) != 1:
        raise ValueError(
            f"Expected one {prefix} bundle. Found {len(candidates)}. Use the gameplay ZIP instead."
        )
    return candidates[0]


def from_unity(source, target):
    """Save the three gameplay bundles and export their model, English and JSON objects."""
    try:
        import UnityPy
    except ImportError as exc:
        raise ValueError(
            'For game folders install the optional dependency with py -m pip install ".[unity]"'
        ) from exc
    data = (
        source if source.name.lower().endswith("_data") else source / "BloonsTD6_Data"
    )
    if not data.is_dir():
        raise ValueError("Expected BloonsTD6_Data in game folder.")
    if data.resolve() in target.resolve().parents:
        raise ValueError("Keep output outside the game data directory.")
    archive = target / "gameplay.zip"
    failures = []
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
        for prefix in ["game_model", "game_data", "localization"]:
            original = gameplay_bundle(data, prefix)
            copy = target / original.name
            shutil.copyfile(original, copy)
            if digest(original) != digest(copy):
                raise ValueError("Bundle changed during copy.")
            # UnityPy can retain open handles and block snapshot renames on Windows.
            env = UnityPy.load(copy.read_bytes())
            for j, obj in enumerate(env.objects):
                if obj.type.name == "TextAsset":
                    item = obj.read()
                    name = item.m_Name.split(".")[0]
                    if name not in ("sim_model", "sim_guids", "English"):
                        continue
                    payload = item.m_Script
                    if isinstance(payload, str):
                        payload = payload.encode("utf8", "surrogateescape")
                    z.writestr(
                        f"TextAsset/{prefix}_{j}_{name}."
                        + ("txt" if name == "English" else "bin"),
                        payload,
                    )
                elif prefix == "game_data" and obj.type.name == "MonoBehaviour":
                    try:
                        payload = json.dumps(
                            obj.parse_as_dict(),
                            default=lambda x: (
                                {"bytes_hex": bytes(x).hex()}
                                if isinstance(x, (bytes, bytearray, memoryview))
                                else str(x)
                            ),
                        )
                    except Exception as exc:  # noqa: BLE001 - log individual Unity object failures
                        failures.append([obj.path_id, str(exc)[:250]])
                        continue
                    z.writestr(f"MonoBehaviour/{j}.json", payload)
            del env
    if failures:
        (target / "issues.json").write_text(json.dumps(failures))
    return archive


def read_gameplay(archive):
    with zipfile.ZipFile(archive) as z:
        if len(z.namelist()) != len(set(z.namelist())):
            raise ValueError("Duplicate archive members.")
        if sum(i.file_size for i in z.infolist()) > 2**31:
            raise ValueError("Gameplay ZIP too large.")

        def one(s):
            hits = [p for p in z.namelist() if p.endswith(s)]
            if len(hits) != 1:
                raise ValueError(f"Expected one {s} file, got {len(hits)}.")
            return z.read(hits[0])

        model = one("sim_model.bin")
        if not model:
            raise ValueError("Empty model")
        root = ET.fromstring(one("English.txt").decode("utf-8-sig"))
        loc = {
            e.attrib["id"]: "".join(e.itertext())
            for e in root.iter("T")
            if "id" in e.attrib
        }
        if not loc:
            raise ValueError("No English localization records.")
        rounds = {}
        for member in sorted(z.namelist()):
            if "MonoBehaviour/" not in member or not member.endswith(".json"):
                continue
            obj = json.loads(z.read(member))
            if not isinstance(obj, dict):
                continue
            rows = obj.get("rounds")
            if (
                not isinstance(rows, list)
                or not rows
                or not isinstance(rows[0], dict)
                or "bloonGroups" not in rows[0]
            ):
                continue
            name = obj["m_Name"]
            if name in rounds:
                raise ValueError("Duplicate round set: " + name)
            rounds[name] = [
                [
                    {k: g[k] for k in ("bloon", "count", "start", "duration")}
                    for g in r["bloonGroups"]
                ]
                for r in rows
            ]
    return model, loc, rounds


def artwork(archive, target):
    """Only copy validated, manifest-listed website images. No arbitrary ZIP extraction."""
    with zipfile.ZipFile(archive) as z:
        if len(z.namelist()) != len(set(z.namelist())):
            raise ValueError("Duplicate art members")
        if sum(x.file_size for x in z.infolist()) > 512 * 1024**2:
            raise ValueError("Artwork ZIP too large")
        rows = json.loads(z.read("manifest.json"))
        used = set()
        files = set()
        for r in rows:
            key = (r["tower"], r["code"])
            if key in used or not r["portrait"]:
                raise ValueError("Invalid or duplicate artwork row")
            used.add(key)
            for k in ("portrait", "icon"):
                name = r.get(k)
                if not name:
                    continue
                if not re.fullmatch(
                    r"[a-z0-9-]+/(icons|portraits|special)/[a-z0-9-]+\.webp", name
                ):
                    raise ValueError("Unsafe image path")
                payload = z.read(name)
                if payload[:4] != b"RIFF" or payload[8:12] != b"WEBP":
                    raise ValueError("Bad WebP signature")
                p = target / name
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(payload)
                files.add(name)
        if not files:
            raise ValueError("No art files")
        (target / "manifest.json").write_text(
            json.dumps(rows, ensure_ascii=False), encoding="utf8"
        )
    return len(files), used


def find_export(root):
    """Identify previous ArchiveBTD6 runs by their exported object files."""
    if (root / "TextAsset").is_dir():
        return root
    for folder in sorted(
        (root / "GameArchive").glob("*/Export-*"),
        key=lambda x: x.stat().st_mtime,
        reverse=True,
    ):
        if (
            (folder / "TextAsset/00003_0000002_sim_model.bin").is_file()
            and (folder / "TextAsset/00004_0000332_English.txt").is_file()
            and (folder / "MonoBehaviour").is_dir()
        ):
            return folder
    raise ValueError("No compatible Export-* folder found in " + str(root))


def from_export(folder, dest):
    """The original numbered export groups Full and Half in different source IDs."""
    text = folder / "TextAsset"
    paths = [text / "00003_0000002_sim_model.bin", text / "00004_0000332_English.txt"]
    paths.extend(text.glob("00003_*_sim_guids.bin"))
    paths.extend(sorted((folder / "MonoBehaviour").glob("00002_*.json")))
    with zipfile.ZipFile(dest, "x", zipfile.ZIP_DEFLATED) as z:
        for p in paths:
            if folder.resolve() not in p.resolve().parents:
                raise ValueError("Unexpected archive path")
            z.write(p, p.relative_to(folder).as_posix())
