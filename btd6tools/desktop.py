"""Local desktop shell. One loopback session per launch, no external services."""

import json
import os
import secrets
import subprocess
import tempfile
import threading
import time
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import backend, guide, mechanics, sources


def default_root():
    from .cli import DEFAULT

    roots = [DEFAULT, Path("C:/workspace/BTD6-Snapshots")]
    return max(roots, key=lambda p: max((f.parent.name for f in p.glob("20*/manifest.json")), default=""))


def save(path, obj):
    fd, tmp = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf8") as out:
            json.dump(obj, out, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
    finally:
        Path(tmp).unlink(missing_ok=True)


class Workspace:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.lock = threading.Lock()
        self.job = {"busy": False, "message": ""}
        self.snap = None
        self.error = ""
        self.refresh()
        for folder in self.folders:
            try:
                self.snap = guide.Snapshot(folder)
                break
            except (KeyError, OSError, ValueError) as exc:
                self.error = str(exc)

    def refresh(self):
        self.folders = sorted((p.parent for p in self.root.glob("*/manifest.json")
                               if not p.parent.name.startswith(".") and
                               p.parent.resolve().parent == self.root), reverse=True)

    def get_folder(self, name):
        for folder in self.folders:
            if folder.name == name:
                return folder
        raise ValueError("Unknown snapshot")

    def notes(self):
        return guide.read(self.root / "crosspaths.json", {})

    def payload(self):
        snap = self.snap
        folders = []
        for p in self.folders:
            try:
                m = guide.read(p / "web/index.json")
                folders.append({"id": p.name, "created": m["created"], "status": m["status"],
                                "label": m.get("versionLabel"), "images": m["images"],
                                "build": (m.get("installation") or {}).get("steamBuild")})
            except (OSError, KeyError, ValueError, TypeError):
                continue
        data = snap.data(self.notes()) if snap else {"status": "Build a Steam snapshot to start."}
        try:
            preferences = guide.read(self.root / "guide-preferences.json", {})
        except (OSError, ValueError):
            preferences = {}
        return {**data, "preferences": preferences if isinstance(preferences, dict) else {},
                "root": str(self.root), "folders": folders, "error": self.error,
                "selected": snap.folder.name if snap else "", "gallery": snap.gallery if snap else []}

    def action(self, req):
        with self.lock:
            op = req["op"]
            snap = self.snap
            if op == "preferences":
                prefs = req.get("preferences")
                if not isinstance(prefs, dict) or len(json.dumps(prefs)) > 12000:
                    raise ValueError("Invalid guide preferences")
                # Separate from user notes/observations and immutable snapshots.
                save(self.root / "guide-preferences.json", prefs)
                return {}
            if self.job["busy"]:
                raise ValueError("Wait for the current operation to finish.")
            if op == "select":
                self.snap = guide.Snapshot(self.get_folder(req["id"]))
                self.error = ""
                return {}
            if req.get("id", "") != (snap.folder.name if snap else ""):
                raise ValueError("The active snapshot changed. Reload this window.")
            if op == "note":
                tower, code = req["tower"], req["code"]
                opts = snap.towers[tower]["builds"][code]["options"]
                if code not in guide.main_codes() or req["ideal"] not in ["", *opts]:
                    raise ValueError("Invalid crosspath")
                notes = self.notes()
                key = tower + "/" + code
                record = {k: req[k].strip()[:3000] for k in ("ideal", "why", "alternate")}
                if any(record.values()):
                    record["signature"] = snap.towers[tower]["builds"][code]["signature"]
                    notes[key] = record
                else:
                    notes.pop(key, None)
                save(self.root / "crosspaths.json", notes)
                return record
            if op in ("explain", "trial"):
                row = snap.rows[req["owner"], req["build"]]
                options = req["options"]
                result = mechanics.evaluate(row, req["target"], explain=True, **options)
                if op == "explain":
                    return result
                trial = {k: req[k] for k in ("owner", "build", "target", "options", "damage")}
                digest = snap.meta["modelSHA256"]
                path = self.root / ("observations-" + digest[:12] + ".json")
                doc = guide.read(path, {"modelSHA256": digest, "trials": []})
                if doc["modelSHA256"] != digest:
                    raise ValueError("Observation version mismatch")
                outcome = mechanics.compare_trials([row], [trial])[0]
                doc["trials"].append(trial)
                save(path, doc)
                return {"count": len(doc["trials"]), "status": outcome["status"]}
            if op == "audit":
                result = mechanics.audit(list(snap.rows.values()))
                digest = snap.meta["modelSHA256"]
                path = self.root / ("observations-" + digest[:12] + ".json")
                doc = guide.read(path, {"modelSHA256": digest, "trials": []})
                if doc["modelSHA256"] != digest:
                    raise ValueError("Observation version mismatch")
                outcomes = mechanics.compare_trials(list(snap.rows.values()), doc["trials"])
                result["trials"] = [{**trial, **outcome} for trial, outcome in zip(doc["trials"], outcomes)]
                return result
            if op not in {"build", "check", "update", "verify", "compare", "guide", "zip"}:
                raise ValueError("Unknown command")
            self.job = {"busy": True, "message": "Starting " + op + "…"}
            threading.Thread(target=self.run, args=(op, snap, req), daemon=False).start()
            return {"started": True}

    def run(self, op, snap, req):
        def progress(line):
            self.job = {"busy": True, "message": line}

        stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        output = self.root / ("BTD6-" + stamp)
        try:
            reload_page = False
            if op == "verify":
                progress("Checking all snapshot files…")
                result = backend.verify(snap.folder)
                message = "Verified all files in " + snap.folder.name
            elif op == "compare":
                progress("Verifying and comparing both snapshots…")
                result = backend.compare(self.get_folder(req["before"]), snap.folder)
                path = output.with_suffix(".diff.json")
                with path.open("x", encoding="utf8") as f:
                    json.dump(result, f, ensure_ascii=False, indent=2)
                message = "Saved comparison to " + str(path)
                result = {k: result[k] for k in ("summary", "skipped", "images")}
            elif op == "guide":
                progress("Preparing the offline guide…")
                result = {}
                message = "Saved " + str(guide.export(snap, output.with_suffix(".html"), self.notes()))
            elif op == "zip":
                progress("Verifying and packaging website data…")
                message = "Saved " + str(backend.export(snap.folder, output.with_suffix(".web.zip")))
                result = {}
            else:
                progress("Checking installed Steam files…")
                game = sources.discover()
                if op == "build":
                    folder, meta = backend.build(game, self.root, progress=progress)
                    result = {"snapshot": str(folder), "status": meta["status"]}
                else:
                    result = backend.check_updates(game, self.root, refresh=op == "update", progress=progress)
                message = result["status"].replace("-", " ").capitalize()
                if result.get("snapshot"):
                    self.refresh()
                    self.snap = guide.Snapshot(Path(result["snapshot"]))
                    reload_page = True
                    message = "Created " + result["snapshot"]
                    if "guide" in result:
                        message += " · Offline guide saved to " + result["guide"]
                    elif "guideError" in result:
                        message += " · Offline guide failed. " + result["guideError"]
            self.job = {"busy": False, "message": message, "result": result, "reload": reload_page}
        except Exception as exc:
            self.job = {"busy": False, "message": str(exc), "error": True}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def respond(self, data, kind="application/json", status=200):
        if not isinstance(data, bytes):
            data = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
                         "img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(data)

    def handle_request(self, post):
        server = self.server
        if self.headers.get("Host") != server.host or not self.path.startswith(server.prefix):
            return self.respond({}, status=404)
        server.last = time.monotonic()
        app = server.app
        route = self.path[len(server.prefix):]
        try:
            if post and route == "action":
                if self.headers.get("Origin") != "http://" + server.host or self.headers.get("X-BTD6") != "1":
                    return self.respond({}, status=403)
                length = int(self.headers.get("Content-Length", 0))
                if not 0 < length <= 65536:
                    return self.respond({}, status=400)
                return self.respond(app.action(json.loads(self.rfile.read(length))))
            if not post:
                if not route:
                    return self.respond(guide.page(app.payload()), "text/html; charset=utf-8")
                if route == "job":
                    return self.respond(app.job)
                snap = app.snap
                if snap and route.startswith("img/") and route[4:] in snap.paths:
                    return self.respond(snap.get(route[4:]), "image/webp")
            return self.respond({}, status=404)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as exc:
            self.respond({"error": str(exc)}, status=400)

    def do_GET(self):
        self.handle_request(False)

    def do_POST(self):
        self.handle_request(True)


def server_for(root):
    app = Workspace(root)
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.host = "127.0.0.1:" + str(server.server_port)
    server.prefix = "/" + secrets.token_urlsafe(24) + "/"
    server.app = app
    server.last = time.monotonic()
    server.timeout = 1
    return server


def main(root=None, *, initial_build=False):
    with server_for(root or default_root()) as server:
        if initial_build and server.app.snap is None:
            server.app.action({"op": "build", "id": ""})
        url = "http://" + server.host + server.prefix
        edge = Path(os.environ.get("ProgramFiles(x86)", "")) / "Microsoft/Edge/Application/msedge.exe"
        if edge.is_file():
            subprocess.Popen([str(edge), "--app=" + url])
        else:
            webbrowser.open(url)
        while server.app.job["busy"] or time.monotonic() - server.last < 300:
            server.handle_request()
    return 0
