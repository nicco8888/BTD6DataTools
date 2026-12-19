# BTD6DataTools 0.1.0

A local Python 3.10+ command-line tool for turning an existing BTD6 gameplay archive into versioned SQLite snapshots and static website data. Run commands from the directory containing pyproject.toml. No AssetRipper session, database server or pip install is needed for ZIP inputs.

## Windows quick start

Extract the project to C:\Dev\BTD6DataTools. These PowerShell examples assume the two archived inputs are in Downloads. Adjust those paths as needed.

```powershell
cd C:\Dev\BTD6DataTools
py -m btd6tools build "$HOME\Downloads\BTD6Gameplay.zip" --art "$HOME\Downloads\CrosspathLab.zip"
py -m btd6tools list
```

Omit --art and its argument for a data-only run. Use --root with build or list to change the default C:\Documents\BTD6 Assets\Snapshots (~/BTD6DataTools-data on other platforms). Use --label "patch name" for your own tracking. Labels never select a decoder. Keep the input archives and snapshots outside Git. Each build uses fresh disk space.

The CLI prints a snapshot folder and, on a supported model, a sibling .web.zip. A successful build exits 0. A readable unknown model exits 2 with a partial snapshot, preserving raw input, English and any readable rounds. Website export is disabled for that snapshot. Other failures exit 1 or print an argument error. If the export alone fails, the verified snapshot remains available.

```powershell
$first = 'C:\path\to\first-snapshot'
$second = 'C:\path\to\second-snapshot'
py -m btd6tools verify "$first"
py -m btd6tools diff "$first" "$second" "$HOME\Downloads\changes.json"
py -m btd6tools export "$first" "$HOME\Downloads\fresh-export.zip"
```

Use actual snapshot directories. New export and diff targets must be unused. Verification checks files against local SHA-256 values for accidental changes. Diff compares keyed entities and reports skipped tables separately. It excludes images and detailed evidence tables. Keep editorial notes and Google Sheets separate.

## Optional Steam input

Experimental. Tested with synthetic Unity TextAssets. A real Windows Steam installation still needs testing. Use trusted inputs only.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install ".[unity]"
.\.venv\Scripts\python.exe -m btd6tools detect
.\.venv\Scripts\python.exe -m btd6tools build
```

Alternatively supply the game directory containing BloonsTD6_Data after build. The adapter reads the game_model, game_data and localization bundles, preferring Full when unique. It preserves copies and builds raw/gameplay.zip. Review raw/issues.json if present. Missing required inputs, ambiguous bundles or failed validation abort the build. This adapter covers gameplay only. Artwork currently comes from CrosspathLab.zip. It does not collect additional hero portraits or bloon sprites from Steam.

## Using a snapshot

- raw/gameplay.zip holds the input for future decoding.
- game.sqlite holds the complete decoded tables, including English. Nested values are JSON strings. Query with Python sqlite3 or a SQLite viewer.
- manifest.json holds checksums and build metadata. Treat the directory as read-only.
- web/index.json maps dataset names to relative filenames. The website ZIP contains only the contents of web. It does not deploy anything. Review data and rights to any bundled art before publishing.
- builds.json joins each Tower and Build to an optional single-upgrade record and candidateFilters. Keep Build as a string such as 2-0-5. Match artwork by tower and code in sprites/manifest.json. Resolve image paths relative to sprites/. A crosspath may lack a dedicated image.
- Rounds.json uses Set and one-based Round with Groups. Heroes, Bloons, Knowledge, Freeplay, and detailed evidence tables are separate JSON files. Inspect index.json for counts.

Example query

```sql
SELECT "Tower", "Build", "Range", "EstimatedTotal", "Camo", "Lead"
FROM BuildReview JOIN BuildScreens USING ("Tower", "Build")
WHERE "Tower" = 'Dart Monkey' ORDER BY "Build";
```

### Interpretation

The decoder supports only the supplied sim_model.bin fingerprint starting 8f84ef5e73. Model offsets, links, prices and masks are inferred. Open means a candidate damage path passed a mask check. Blocked means the reviewed paths were filtered. Review means insufficient evidence. None guarantee in-game behavior. Timing, activated effects, buffs and Monkey Knowledge can change outcomes. Keep these fields separate from approved website flags, viable alternatives and best-crosspath recommendations. The 1,742 records include variants. Counts are regression checks, not proof of all mechanics.

## Development

The included local Git repository has no remote. Use git status and git log to inspect it. The backend module exposes build, verify, compare and export for later GUI use. The CLI handles paths, messages and exit codes. sources.py handles input formats. profile.py isolates the binary layout. For a new model, add a separately tested decoder and matching validation counts before enabling export. Never replace the fingerprint alone.

```powershell
py -m unittest discover -s tests -v
$env:BTD6_GAMEPLAY = "$HOME\Downloads\BTD6Gameplay.zip"
$env:BTD6_ART = "$HOME\Downloads\CrosspathLab.zip"
py -m unittest discover -s tests -v
```

The first run skips private fixtures unless configured. The Unity test needs the optional dependency. Use the virtual environment's Python for that test. Tests write only to temporary directories.
