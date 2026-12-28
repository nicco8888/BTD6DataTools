import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from btd6tools import desktop, installed


class InstalledTests(unittest.TestCase):
    def test_uses_local_user_data_and_initial_build(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"LOCALAPPDATA": tmp}), \
                patch.object(desktop, "main", return_value=0) as main:
            self.assertEqual(installed.main(), 0)
            root = Path(tmp) / "BTD6DataTools" / "Snapshots"
            self.assertTrue(root.is_dir())
            main.assert_called_once_with(root, initial_build=True)

    def test_startup_build_only_when_no_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            for existing in (None, object()):
                with self.subTest(existing=bool(existing)), \
                        patch.object(desktop, "server_for") as server_for, \
                        patch.object(desktop, "Path") as path, \
                        patch.object(desktop.webbrowser, "open"), \
                        patch.object(desktop.time, "monotonic", return_value=500):
                    server = server_for.return_value.__enter__.return_value
                    server.app.snap = existing
                    server.app.job = {"busy": False}
                    server.host = "127.0.0.1:12345"
                    server.prefix = "/test/"
                    server.last = 0
                    path.return_value.__truediv__.return_value.is_file.return_value = False
                    self.assertEqual(desktop.main(tmp, initial_build=True), 0)
                    if existing is None:
                        server.app.action.assert_called_once_with({"op": "build", "id": ""})
                    else:
                        server.app.action.assert_not_called()
