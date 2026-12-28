r"""Build a private-runtime Windows installer using the local project venv.

Run with .venv\Scripts\python.exe packaging\build_windows.py.
The build does not read or copy Steam game files or snapshot folders.
"""
import importlib.metadata
import platform
import shutil
import subprocess
import sys
import sysconfig
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
VERSION = "0.2.0"
SKIP = {"__pycache__", "pip", "ensurepip", "idlelib", "tkinter", "turtledemo",
        "test", "fmod_toolkit", "pyfmodex"}
PACKAGES = ("archspec", "astc_encoder_py", "attrs", "brotli", "etcpak", "fsspec",
            "lz4", "pillow", "texture2ddecoder", "tpk_ar", "UnityPy")


def ignored(_, names):
    return [name for name in names if name in SKIP or name.endswith((".pyc", ".pyo"))]


def copy_payload(payload):
    base = Path(sys.base_prefix)
    site = Path(sysconfig.get_path("purelib"))
    major_minor = f"{sys.version_info.major}{sys.version_info.minor}"
    for name in ("python.exe", "pythonw.exe", "python3.dll", f"python{major_minor}.dll",
                 "vcruntime140.dll", "vcruntime140_1.dll", "LICENSE.txt"):
        shutil.copy2(base / name, payload / name)
    shutil.copytree(base / "DLLs", payload / "DLLs", ignore=ignored)
    # Never include the developer's global site-packages.
    shutil.copytree(base / "Lib", payload / "Lib", ignore=lambda d, names:
                    ignored(d, names) + (["site-packages"] if "site-packages" in names else []))
    private = payload / "Lib" / "site-packages"
    private.mkdir()
    for package in PACKAGES:
        distribution = importlib.metadata.distribution(package)
        for file in distribution.files:
            source = Path(distribution.locate_file(file)).resolve()
            if not source.is_file() or site not in source.parents:
                continue
            rel = source.relative_to(site)
            if any(part in SKIP for part in rel.parts) or source.suffix in (".pyc", ".pyo"):
                continue
            dest = private / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, dest)

    # The guide only reads models and textures, not audio. Avoid distributing
    # the proprietary native FMOD library. UnityPy imports its optional audio
    # module eagerly; move that import into the unused audio-conversion branch.
    audio = private / "UnityPy" / "export" / "AudioClipConverter.py"
    text = audio.read_text(encoding="utf-8")
    if text.count("import fmod_toolkit") != 1 or text.count("    return fmod_toolkit.raw_to_wav(") != 1:
        raise RuntimeError("UnityPy audio adapter changed; re-review before packaging.")
    audio.write_text(text.replace("import fmod_toolkit\n", "").replace(
        "    return fmod_toolkit.raw_to_wav(", "    import fmod_toolkit\n    return fmod_toolkit.raw_to_wav("),
        encoding="utf-8")
    shutil.copytree(ROOT / "btd6tools", private / "btd6tools", ignore=ignored)
    # Explicit private sys.path: no machine Python, registry or user packages.
    (payload / f"python{major_minor}._pth").write_text("Lib\nDLLs\nLib/site-packages\n", encoding="ascii")
    shutil.copy2(ROOT / "README.md", payload / "README.md")
    (payload / "THIRD PARTY.txt").write_text(
        f"CPython {platform.python_version()}: LICENSE.txt\n"
        + "\n".join(f"{n} {importlib.metadata.version(n)}: see Lib/site-packages/*.dist-info"
                    for n in PACKAGES)
        + "\nUnityPy bundled copy: audio-only FMOD import deferred; FMOD is not included.\n",
        encoding="utf-8")


def build():
    if sys.platform != "win32" or platform.machine().upper() != "AMD64" or sys.prefix == sys.base_prefix:
        raise RuntimeError("Use the project venv on x64 Windows.")
    if importlib.metadata.version("UnityPy") != "1.25.4":
        raise RuntimeError("Expected UnityPy 1.25.4.")
    compiler = Path(r"C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe")
    DIST.mkdir(exist_ok=True)
    out = DIST / f"BTD6-Field-Guide-v{VERSION}-Windows-Setup.exe"
    with tempfile.TemporaryDirectory(prefix="fieldguide-build-", dir=DIST) as tmp:
        work = Path(tmp)
        payload = work / "payload"
        payload.mkdir()
        copy_payload(payload)
        flags = [str(compiler), "/nologo", "/target:winexe", "/platform:x64", "/optimize+",
                 "/reference:System.IO.Compression.dll", "/reference:System.IO.Compression.FileSystem.dll",
                 "/reference:Microsoft.CSharp.dll", "/reference:System.Windows.Forms.dll",
                 f"/win32icon:{ROOT / 'btd6tools/ui/fieldguide.ico'}",
                 f"/win32manifest:{ROOT / 'packaging/Setup.manifest'}"]
        source = str(ROOT / "packaging/Setup.cs")
        subprocess.run([*flags, "/define:UNINSTALLER", f"/out:{payload / 'Uninstall.exe'}", source], check=True)
        subprocess.run([str(payload / "python.exe"), "-I", "-B", "-c",
                        "import UnityPy, sqlite3; from PIL import features; "
                        "from btd6tools import guide; assert features.check('webp'); "
                        "assert b'Field Guide' in guide.page({}); print('Private runtime smoke test passed')"],
                       cwd=work, check=True)
        archive = work / "payload.zip"
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for file in sorted(payload.rglob("*")):
                if file.is_file():
                    z.write(file, file.relative_to(payload).as_posix())
        subprocess.run([*flags, f"/resource:{archive},payload.zip", f"/out:{out}", source], check=True)
    print(out)


if __name__ == "__main__":
    build()
