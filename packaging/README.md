# Windows installer

Build from the root of the project on x64 Windows with the project dependencies installed in `.venv` (CPython 3.13.7 on the initial release build). Run:

```powershell
.\.venv\Scripts\python.exe packaging\build_windows.py
```

The script uses the Windows .NET Framework C# compiler and copies only the Python runtime, standard library, explicitly selected dependency distributions and the guide package. It preserves dependency license notices, includes the Field Guide icon, and omits the optional FMOD audio library (not used by the guide). It does not fetch dependencies, use any installed game files as inputs, or bundle snapshots. The initial installer was built with UnityPy 1.25.4 and Pillow 13.0.0.

The result is `dist/BTD6-Field-Guide-v0.2.0-Windows-Setup.exe`. The setup is per-user, with a Start menu shortcut and Windows Apps uninstall entry. It is unsigned. The private runtime is configured with an explicit local module search path and `-I -B`; it does not use system-wide Python or user packages.

To test extraction without changing the computer's installed apps, run the executable with `--extract` followed by a path to a new, non-existing directory. Use that directory's `python.exe -I -B -m unittest discover -s <absolute path to tests>` to run the suite. The installer GUI, an update over an existing installation, and normal Windows Settings uninstall should also be tested on a clean Windows VM before wider distribution. No Steam files should ever be changed.
