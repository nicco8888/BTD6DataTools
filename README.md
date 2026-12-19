# BTD6DataTools 0.2.0

## Windows quick start

Extract the project into a fresh folder and double-click Build.cmd. You need Python 3.10+ with the Windows py launcher. The first run uses pip and an internet connection to install UnityPy and Pillow in a local .venv. Subsequent runs reuse it. No AssetRipper session, input ZIPs or database server required. Wait for the final output paths before closing the window.

The launcher looks for a Steam installation first. If detection fails, it checks for your previous local GameArchive exports. You can also drag the game folder containing BloonsTD6_Data onto Build.cmd. To explicitly reuse the earlier uncompressed ArchiveBTD6 export and RawAssets PNG inventory, drag the BTD6 Assets folder onto it. This uses the most recently modified compatible Export-* folder, which may be from an older patch. No automatic switch to older data after a failed Steam import.

PowerShell alternatives from the extracted folder

```powershell
.\Build.cmd
.\Build.cmd "C:\Documents\BTD6 Assets"
.\Build.cmd --no-art
```

For manual use, install the dependencies with py -m pip install ".[unity]" or use .\.venv\Scripts\python.exe in place of py after running Build.cmd.

```powershell
py -m btd6tools detect
py -m btd6tools build
py -m btd6tools list
```

Use --art with a SpriteDataStorage directory containing inventory.csv to supply your own earlier artwork. Legacy ZIP input remains optional. Use py -m btd6tools build gameplay.zip --art art.zip for older exports.

Use --root with build or list to change the default C:\Documents\BTD6 Assets\Snapshots (~/BTD6DataTools-data on other platforms). Use --label "patch name" for your own tracking. Labels never select a decoder. Keep the input archives and snapshots outside Git. Each build uses fresh disk space.

The CLI prints a snapshot folder and, on a supported model, a sibling .web.zip. A successful build exits 0. A readable unknown model exits 2 with a partial snapshot, preserving raw input, English and any readable rounds. Website export is disabled for that snapshot. Other failures exit 1 or print an argument error. If the export alone fails, the verified snapshot remains available.

```powershell
$first = 'C:\path\to\first-snapshot'
$second = 'C:\path\to\second-snapshot'
py -m btd6tools verify "$first"
py -m btd6tools diff "$first" "$second" "$HOME\Downloads\changes.json"
py -m btd6tools export "$first" "$HOME\Downloads\fresh-export.zip"
```

Use actual snapshot directories. New export and diff targets must be unused. Verification checks files against local SHA-256 values for accidental changes. Diff compares keyed entities and reports skipped tables separately. It excludes images and detailed evidence tables. Keep editorial notes and Google Sheets separate.

## Inputs and artwork

Steam support is experimental. The adapter reads the game_model, game_data and localization bundles, preferring Full when unique. It preserves copies and builds raw/gameplay.zip internally. Review raw/issues.json if present. Ambiguous bundles or failed gameplay checks abort the build. Direct reading has been tested on synthetic Unity data and a Windows Steam installation.

For recognized game models the artwork reader tries sprite_atlases and asset_library bundles. It also checks asset_references for the special 555-SuperMonkey portrait. The full square texture retains the transparent padding used by the catalog sample. The cropped sprite may fail the color comparison.

The tower reader compares names and small color samples from the prior reviewed export. The tower catalog covers 447 portraits and 405 icons. Matches are approximate and need visual review. A missing tower portrait omits that row from the tower manifest. Check the image counts and raw/art-review.json for misses or errors. A gameplay-only website package is possible if art fails. Use --no-art for a faster run. No files in the game installation are changed.

### Bloons, heroes, abilities and Monkey Knowledge

Build directly from Steam with the default artwork settings to get both collections. Earlier PNG inventories and artwork ZIPs still supply tower art only. A complete Steam build takes several minutes and stores original-resolution PNGs alongside the web output. Only the contents of web/ go into the website ZIP.

The extended reader uses the verified model's hero and ability references, the game's skin and Knowledge data, and the Windows v2 Addressables catalog in StreamingAssets/aa/catalog.bin. It resolves a GUID to an exact asset path or a sprite to its named atlas. An unsupported catalog or an incomplete import is reported in raw/art-review.json. The gameplay decoder and the tower matcher remain independent of this step.

Read index.json in the website package. The files.art entry still points to sprites/manifest.json for towers. The new files.artwork entry points to art/manifest.json. Resolve each nonempty reference with the **files** dictionary inside that second manifest. Its paths are relative to art/. Check **missing** for unresolved references.

| Manifest field | Lookup |
| --- | --- |
| bloons | Use the ID from Bloons.json and read icon. Diamondback segments have a null icon and a fallback pointing to the parent boss ID of the same tier and difficulty. |
| damage, defeat | Use the original bloon icon reference. Damage maps stage numbers to sprite references. Defeat maps normal and elite boss portraits to their defeated versions. |
| properties | Look up Camo, Regrow, Fortified, Black, White, Lead or Purple. These are display icons, separate from inferred damage rules. |
| heroes | Use the Hero from Heroes.json, then the skin ID. The default skin ID equals the hero ID. Each stage has inclusive first and last levels. Store previews are separate. |
| abilities | Use the numeric ID from AbilityModels.json or AbilityLinks.json as a string. A null value means the game supplied no icon. For a skin, look up the reference in swaps and keep the original when absent. |
| buttons, spells, shop | Additional button graphics, Corvus spells and Geraldo shop items keyed by asset names. An alternate button does not establish a link to a particular ability model. |
| knowledge | Use the ID from Knowledge.json. |

For example, to get Cyber Quincy's level 7 portrait from a local snapshot, run this Python code with snapshot set to a pathlib.Path.

```python
import json

art = snapshot / "web/art"
doc = json.loads((art / "manifest.json").read_bytes())
skin = doc["heroes"]["Quincy"]["Cyber Quincy"]
stage = next(s for s in skin["stages"] if s["first"] <= 7 <= s["last"])
print(art / doc["files"][stage["portrait"]])
```

The snapshot's artwork/towers/manifest.json maps tower WebP paths to PNG records. In artwork/extended/manifest.json, addresses maps GUIDs to asset paths and objects maps paths, atlas references and mesh texture names to PNG records. Each record includes its bundle, Unity object ID as a string, type, name and dimensions. Model textures and damage masks wrap 3D geometry and stay in the local archive. They are unsuitable as standalone website portraits.

The image totals in index.json cover unique WebPs. towerImages and extendedImages give the breakdown. archivedImages counts local PNGs. Many gameplay rows intentionally share an image.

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

To validate all artwork, set BTD6_SNAPSHOT to a complete direct Steam snapshot with its sibling .web.zip present and BTD6_GAMEPLAY to its raw/gameplay.zip. Run the suite again. The snapshot test opens every WebP and PNG, checks the manifests and original dimensions, and compares every ZIP entry to the web directory.
