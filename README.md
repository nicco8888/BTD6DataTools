# BTD6DataTools 0.2.0

## Field Guide

**For Windows users:** download the recommended `BTD6-Field-Guide-v0.2.0-Windows-Setup.exe` from [GitHub Releases](https://github.com/nicco8888/BTD6DataTools/releases/latest). On 64-bit Windows 10/11, run the installer and open **BTD6 Field Guide** from Start. No administrator rights, separate Python installation, or pip downloads are needed. The first launch builds a snapshot from your own Steam installation (supported game model required). The installer is unsigned. Windows may identify it as an unknown publisher.

The installer stores the application in `%LOCALAPPDATA%\Programs\BTD6 Field Guide` and the snapshots, preferences, and notes in `%LOCALAPPDATA%\BTD6DataTools\Snapshots`. Uninstall from Windows Settings → Apps; data remains in the latter folder. Close existing guide sessions before installing an update. For source development, use the original commands below.

After setup, double-click FieldGuide.cmd to open the desktop app in Edge or your default browser. It runs on this PC only. Closing the window stops its heartbeat. The server exits after five idle minutes once background work finishes.

For a Windows launcher with the Field Guide icon, run `powershell -NoProfile -File .\CreateShortcut.ps1` from the project folder. Double-click the resulting **BTD6 Field Guide.lnk**. Add `-Desktop` to create the shortcut on your desktop instead. The shortcut is generated locally so its absolute paths match your checkout; the custom icon is also embedded in the browser and offline guide.

The launcher chooses the newest dated snapshot across C:\Documents\BTD6 Assets\Snapshots and C:\workspace\BTD6-Snapshots. Pin a folder with the command below to keep using the same notes when switching between collections.

```powershell
.\FieldGuide.cmd --root "C:\workspace\BTD6-Snapshots"
```

- **Towers** opens on Wizard Monkey. Select a main upgrade and a crosspath to see its extra cost, descriptions and ordinary damage changes. The Damage scenario selector above the tree switches both the upgrade icons and the damage panel between ordinary, Village, Knowledge and ability checks.
- **Game mode** in the persistent header changes purchase prices, totals, crosspath budgets and price-sensitive goals. Easy (85%), Medium (100%), Hard (108%), Impoppable (120%), CHIMPS (108%) and Half Cash (108%) are supported. Individual purchases are rounded to the nearest $5 before summation. Prices exclude Village discounts, free towers, Monkey Knowledge cost discounts, sacrifices and required Beast Handler merges. Half Cash changes income, not these purchase prices; no income simulation is included. CHIMPS disables Knowledge damage scenarios and advises against income-only purchases.
- **Edit** saves your preferred build, rationale and alternatives by main upgrade in crosspaths.json beside the snapshot folders. Clearing all fields removes the entry. The app does not synchronize with Google Sheets.
- **Heroes** follows level and skin changes. **Artwork** searches the full WebP collection, including 555 Super Monkey.
- **Review** shows uncertain ordinary checks. Select a result to inspect damage paths. Only record actual playtests. Observations are saved in a separate observations-<model prefix>.json file and checked against the full model hash. A conflict flags a prediction for review and leaves the model intact.
- **Snapshots** checks Steam inputs, builds or refreshes snapshots, verifies files, compares earlier snapshots to the active one and exports data. Old or unsupported schemas remain available for inspection through snapshot controls.

### Play-time tools

- **Compact** reduces the tree to a five-column layout, keeps the important build information visible, and folds detailed attacks and mechanics notes into expandable sections. Pin towers with the star button to keep them in Favorites. `Keys` lists shortcuts: `/` for search (Enter selects a match), `T`/`F`/`R` for tabs, `C` for compact, `P` for pin, arrows for tier/path or round selection, brackets for crosspaths, and `V` for damage scenario. Shortcuts are scoped to the guide window.
- **Finder** searches all ordinary legal builds, including tier-one crosspaths, with full purchase prices at the selected difficulty. Filter by budget, tower class, reviewed role, upgrade name and individual modeled damage properties under Ordinary, Radar or MIB. Conditional results are opt-in. A matched row opens the corresponding main upgrade and actual crosspath. Finder uses the exact portrait when available, otherwise the main upgrade portrait (or base tower portrait if necessary); hovering over the portrait identifies the fallback. Sort by cost, reviewed pick, or coverage. Role tags are derived from reviewed roles, not a general-purpose DPS ranking. Multiple properties are evaluated separately; use DDT for its combined check. Paragons, separate merge/sacrifice expenses and Village support purchase costs are outside the budget model.
- **Rounds** reads the checksum-verified `Rounds` and `Bloons` tables, displays direct spawn quantities and threat flags, group timing, and the next one, five or ten rounds. Select Standard, Alternate Bloons Rounds or another extracted set. Standard and ABR also show estimated full-pop cash, including the end-of-round bonus (Half Cash applies a 50% multiplier) and a comparison to the other set. The estimate counts a dollar per non-HP layer recursively using the extracted child tree, applies the round multiplier and assumes full collection. Late-game cash, rounding, special mechanics and extra tower income may differ. Custom sets do not report cash estimates; the guide does not simulate random freeplay. Find counters opens Finder with the round's direct damage requirements and a relevant role filter. Round timing and threats are manual reference data, not live game state.
- Desktop preferences are saved separately in `guide-preferences.json` beside the snapshot collection; portable HTML remembers settings in browser local storage when available. Neither mechanism modifies snapshots, game files, personal strategy notes, or test observations.

Round cash estimates were cross-checked against [BTD6 Open Data, R40](https://btd6data.com/tools/rounds/40), [R63](https://btd6data.com/tools/rounds/63), and the [Game Design Lab R121 reference](https://teemo.dev/game-design/bloons-td-6/wiki/rounds/round-121/). The current snapshot's raw group counts remain authoritative.

**Export offline guide** writes one HTML file with tower and hero views, reduced-size pictures and a copy of your notes. Open it directly in a browser. Export again to include later edits. The CLI only includes notes when supplied explicitly. Use a fresh filename outside the snapshot.

```powershell
.\.venv\Scripts\python.exe -m btd6tools guide "PATH_TO_SNAPSHOT" "guide.html" --notes "PATH_TO_CROSSPATHS_JSON"
```

### Reading crosspath effects

The visible damage legend distinguishes Pass, Blocked (red slash), Conditional (orange underline), and Review (gold underline). Conditional requires a particular already-active effect or interaction; click the property to see the modeled conditions. External buffs are evaluated through the Damage scenario selector. Original support deltas and the legacy Supported audit classification are preserved internally; the visible ordinary totals count those checks as Blocked. The planner may show a conditional option when there is no affordable ordinary pass, but it never treats that option as reliable coverage. The original three-state damage screening remains available for exact trial scenarios. The review queue separates genuinely unresolved checks from conditional checks with documented assumptions.

Corroborating sources appear in the property's evidence panel with the applicable source version and confidence. References are scoped to the verified model fingerprint and to the relevant weapon or behavior, and are independent of in-game observations. New game versions require decoder verification before these rules can apply.

Set **Priority** to general use or a specific damage check and enter an optional extra budget. Zero means no additional spending. For a target, the planner keeps the main build if it already passes, otherwise it selects the cheapest passing option within budget. A Review result cannot satisfy that check. The general heuristic ranks each path's strongest benefit, discounts expensive options and avoids losing existing passes. The second pick uses the other upgrade path when feasible. The expanded goal list shows all budgets. Saved preferences appear first.

Select Radar Scanner, MIB or an available Monkey Knowledge scenario in **Damage scenario** to recalculate coverage across the entire tree and damage panel. These scenarios model individual effects. Prices and firing rates stay at their base values. Ability and secondary effect views leave the planner on ordinary attacks. **Secondary effect active** assumes the stated hit or tick already occurs. It does not establish whether the target can start the effect. Desktop observations keep this condition separate.

Primary explosion estimates use the linked blast's own pierce and one detonation per shot. Sentry rates are per active unit. Timed bursts show shot spacing and are excluded from continuous volley estimates. Review and unknown projectile counts remain visible where the model cannot establish a result.

A red slash marks a blocked damage check. A gold underline in the tree means the check needs review. Choosing a crosspath changes the selected card's code and icons. The tree and damage panel both follow the selected scenario. An upgrade without matching scenario evidence is marked Not modeled (e.g. Paragons under a Village scenario, or a build without the selected ability). Selecting a tier that lacks a selected build-specific scenario returns to ordinary attacks; Village scenarios remain selected across towers and tier changes. Camo here measures possible damage to the layer, which can differ from detection.

Choose a main upgrade, then a build. The guide displays the added upgrades, extra price and measured differences from that main upgrade. The table separates weapon values, child projectile pierce, target bonuses and ability effects. For simple direct hits the guide estimates damage per second from damage divided by interval. When the emission count is known, it also shows a volley estimate and a full-pierce upper bound for that weapon. Spread, targeting, buffs, special triggers and downtime can change the actual result. A blank projectile count means the emitter was not decoded.

**Choose by goal** favors the largest measured gain and uses the lower cost to break ties. Pick a goal from the menu to jump to that crosspath. Crowd efficiency compares incremental full-pierce output per $1,000. Payback compares incremental purchase price with extra batch income under full collection. Farm values separate deposits, interest, capacity and fixed income. Village values use one eligible recipient. Jungle Drums converts the interval multiplier into a firing-rate change. No stacking, Monkey Knowledge or difficulty discounts are included in these estimates.

Named tips for positioning, crowd density and utility are editorial interpretations of localized upgrade effects. They carry limited confidence. The build picker does not declare a universal winner. Check which attack actually gained the benefit, particularly on summoned units and Beast Handler builds.

### Individual crosspath reviews

`btd6tools/strategy_data.txt` contains 405 individually authored entries spanning 27 towers and 15 main upgrades per tower. Each entry records a role, a preferred build (including the option to buy nothing or stop at tier 1), and a situational alternative with an independent rationale. The general-use planner honors these reviewed choices when affordable and preserving modeled existing coverage. If a named support buff makes a reviewed coverage crosspath redundant, the alternate attack upgrade may be preferred. Explicit property goals still find the cheapest modeled pass, independently of editorial preferences. Personal notes remain separate and take precedence in the displayed notes section.

The review baseline is the local Steam build 27219645. Each entry in `strategy_review.json` pins the extracted attack, coverage, pricing, upgrade names/descriptions, ability and effect evidence used for that decision. Changed evidence flags only affected recommendations in the desktop Review queue and causes the planner to use measured fallback suggestions. The signatures must be updated after reviewing the new evidence, never automatically during an export. The recommendations are strategic judgments, not independently observed game trials.

Community corroboration for special cases and pricing (consulted December 2026; local model governs version-specific stats):

- [BTD6 Tech Wiki, modes and difficulties](https://zlobinanton.ovh/btd6-tech-wiki/modes.html) documents mode price multipliers and restrictions; [StatsNite Wizard Monkey](https://statsnite.com/btd/tower/wizard-monkey) provides an independent check of rounded tower costs.
- [BTD6 Japanese mechanics wiki, Banana Farm](https://btd.hiho.jp/wiki/index.php?%E3%83%90%E3%83%8A%E3%83%8A%E8%BE%B2%E5%9C%92=) corroborates marketplace production/value alternatives and their differing Knowledge and Half Cash outcomes. The guide displays modeled base income before mode modifiers.
- [Beast Handler community mechanics discussion](https://www.reddit.com/r/btd6/comments/1vvax8e) corroborates separate beasts by path and matching-path merges. Merging expenses are not included in tower purchase totals.

New supported snapshots include AttackStats, CrosspathEffects, CrosspathSuggestions, BuildDetails, DamageBonuses and ProjectileStats in SQLite and as web JSON. Weapon and projectile IDs are matched within a build. Comparisons use unique reference paths across builds and flag ambiguous changes. Target modifiers belong to a particular projectile. Combined tags, multipliers and flat bonuses are displayed independently to avoid assuming a stacking order. Historical snapshots retain their old evidence. Use New build to decode more fields even if the Steam version has not changed.

Saving a note records a fingerprint of the tracked values for the main upgrade and all its choices. The Review tab flags changed values on subsequent snapshots. Save the note again after reviewing it to accept the new baseline. Older notes acquire a fingerprint the next time you save them.

## Windows source-code quick start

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

Use actual snapshot directories. New export and diff targets must be unused. Verification checks files against local SHA-256 values for accidental changes. Keep editorial notes and Google Sheets separate.

## Checking for game updates

After the initial Build.cmd run, double-click Update.cmd to check the installed Steam files and create a fresh snapshot only when needed. This is an on-demand check. It does not download Steam patches or run a background process.

Update.cmd defaults to the same collection as FieldGuide.cmd. A refresh that creates a supported snapshot also exports a timestamped HTML guide alongside the snapshot, including that collection's crosspaths.json notes. The output lists its path under "guide". Existing HTML files remain unchanged. If the HTML export fails, check "guideError" and retry from Snapshots using Export offline guide. An unsupported model preserves the archive and skips guide generation.

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py -m btd6tools updates
& $py -m btd6tools updates --refresh
& $py -m btd6tools updates --root 'C:\workspace\BTD6-Snapshots' --refresh
```

Without --refresh the command only inspects inputs and prints JSON. It verifies the most recent direct Steam snapshot under --root. Pass an explicit snapshot directory after updates to compare against a specific run. Use --source for a nonstandard Steam game folder. The update command never falls back to an old gameplay export.

The check reads the Steam build ID when available, fingerprints the three gameplay bundles, three artwork bundle groups and Addressables catalog, and checks the model inside the model bundle. It ignores timestamps and bundle filename changes when contents match. The optional Steam ID is reported separately from model support.

| Status | What --refresh does |
| --- | --- |
| initial | Creates the first direct snapshot in this root. |
| incomplete-baseline | Preserves the old snapshot and creates a baseline with artwork fingerprints. |
| unchanged | Writes nothing. Use build to force a new analysis after changing the tool itself. |
| changed | Creates a separate snapshot and a sibling .diff.json report, plus a .web.zip for a supported model. |

An unsupported model exits 2. A refresh preserves readable inputs and withholds the website ZIP. If inputs change during extraction, the build stops without publishing the inconsistent snapshot. Older snapshots cannot establish whether artwork inputs changed. Check the uncompared and missing lists in the report.

Diff compares keyed tables and reports skipped tables separately. The summary includes per-table counts and transitions in base mechanics predictions. The images section compares website WebP hashes and suppresses removal claims for incomplete or mismatched collections. The evidence section compares repeated weapon, damage, ability, support and freeplay records by content, excluding numeric object IDs and offsets. A new decoder or an analysis change can alter the report without a game patch. Check the input fingerprints before attributing differences to Steam.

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

## Checking damage and targeting

New supported builds include Mechanics.json and MechanicsChecks.json in the web package and matching SQLite tables. A gameplay-only build also works. Older snapshots remain readable with verify and diff. Rebuild from an older snapshot's raw/gameplay.zip to add the mechanics tables without reading Steam.

```powershell
$py = '.\.venv\Scripts\python.exe'
$snapshot = 'C:\path\to\snapshot'
& $py -m btd6tools audit $snapshot
& $py -m btd6tools check $snapshot 'Wizard Monkey' 1-2-0
& $py -m btd6tools check $snapshot 'Dart Monkey' 4-0-2 DDT
& $py -m btd6tools check $snapshot 'Bomb Shooter' 0-0-2 DDT --village radar
& $py -m btd6tools check $snapshot 'Super Monkey' 3-0-2 Purple --knowledge StrikeDownTheFalse
& $py -m btd6tools check $snapshot 'Quincy' 10 Lead --camo
```

Omit the target for a summary, available ability IDs and applicable Knowledge. Supply a target for path-level reasons. Choices are Red, Camo, Lead, Black, White, Zebra, Purple, Frozen, Glass and DDT. Camo and Frozen alone use an otherwise ordinary target. Combine --camo and --frozen with any target to test masks. This does not establish whether that status combination is attainable.

| Result | Meaning |
| --- | --- |
| Pass | An attack or an explicit layer destruction behavior clears the modeled checks. |
| Blocked | All recorded paths fail a requirement, or the selected build has a known non-damaging ordinary role. |
| Review | There is no usable path or a remaining path depends on unresolved filters or effects. |

Read Mechanics by Owner and Build. A hero's Build is its level as a string. Base covers non-ability paths. Each Paths entry retains the effect ID, target and collision screens, effective Camo rule, other filter IDs, raw mask and optional ability ID. Join to FilterEvidence by owner, build or level, scope and effect ID. The older candidateFilters in builds.json remain unchanged for comparison.

- DDT requires Camo access and compatibility with both Lead and Black on one path. Zebra requires Black and White compatibility on one path. A Spike Factory pile can make contact without granting the tower Camo vision. The Wizard's Wall of Fire note uses a targeting behavior present on Guided Magic crosspaths.
- Support shows changes under --village radar or --village mib assuming the tower receives the buff. The MIB scenario includes Radar and clears standard immunity bits. Glass, extra targeting restrictions, Paragon support and degree scaling are outside that assumption.
- KnowledgeChanges records differences under HardTacks, HotMagic and StrikeDownTheFalse. Repeat --knowledge to combine applicable modifiers. The model's tower class determines HotMagic eligibility. The scenarios assume the selected Knowledge is enabled.
- --ability ID isolates linked damage. Turbo Charge and Perma Charge reuse the ordinary attack while active. BionicAugmentation is modeled only during those activations. Other transformations, summoned units, buff stacking, timing, line of sight, attack uptime and special targeting restrictions can require playtesting. A pass does not guarantee a kill or any particular damage total.

### Interpreting conditional attacks

Paths expose trigger blocks, filter types, excluded tags, assumptions and unresolved reasons. A primary blast is recognized by its owner, attack, projectile and creation behavior. Unrecognized secondary effects remain under review. Examples of scoped assumptions include a clear shot for Sniper, a surfaced Sub firing within its own radius, a Mortar shell landing on target and Corrosive Glue sticking long enough to tick on a fresh target. The checks describe possible damage under those conditions. They do not model reliability, crowd density or firing schedules.

The audit groups remaining Review results by cause. Several reasons can apply to one target. An absent ordinary damage path can indicate support, economy, an ability-only effect or incomplete decoding.

The decoder distinguishes non-damaging ordinary roles on Farms, pre-Ballista Villages, non-damaging Glue builds and Benjamin from unknown paths. Trojan child suppression is separate. Psi's carrier mask and level gates apply to direct layer destruction. Sub attack checks include surfaced shots and, where available, submerged pulses as separate possibilities. A pass does not imply simultaneous use. Quincy checks include periodic exploding arrows. A red slash applies to the selected damage scenario only. Select an uncertain check in the desktop app for its path evidence and a suggested playtest.

### Recording independent observations

MechanicsChecks compares the decoded property masks, classes, targeting links and selected descriptions against expected values. It checks consistency within the installed data. Keep actual playtests outside the snapshot and version them using the full modelSHA256 printed by audit. The following is an illustrative input format.

```json
{
  "modelSHA256": "replace with the complete hash from audit",
  "trials": [
    {"owner": "Dart Monkey", "build": "4-0-2", "target": "DDT", "damage": true},
    {"owner": "Bomb Shooter", "build": "0-0-2", "target": "DDT", "options": {"village": "radar"}, "damage": false}
  ]
}
```

Use `py -m btd6tools audit "$snapshot" --observations trials.json`. Record whether the specified layer took damage, using an isolated tower and the named conditions. Options accept camo and frozen booleans, a knowledge array, a village setting and a numeric ability ID. The report identifies each trial by one-based position as Match, Conflict or Review. It leaves predictions, observations and editorial decisions separate.

## Development

The backend module exposes build, verify, compare and export to the CLI and desktop app. desktop.py handles local sessions and guide.py assembles both views using the shared UI files. sources.py handles input formats. profile.py isolates the binary layout. For a new model, add a separately tested decoder and matching validation counts before enabling export. Never replace the fingerprint alone.

```powershell
py -m unittest discover -s tests -v
$env:BTD6_GAMEPLAY = "$HOME\Downloads\BTD6Gameplay.zip"
$env:BTD6_ART = "$HOME\Downloads\CrosspathLab.zip"
py -m unittest discover -s tests -v
```

The first run skips private fixtures unless configured. The Unity test needs the optional dependency. Use the virtual environment's Python for that test. Tests write only to temporary directories.

To validate all artwork, set BTD6_SNAPSHOT to a complete direct Steam snapshot with its sibling .web.zip present and BTD6_GAMEPLAY to its raw/gameplay.zip. Run the suite again. The snapshot test opens every WebP and PNG, checks the manifests and original dimensions, and compares every ZIP entry to the web directory.

### Purchase planner and strategy reference

Open **Plan** (B) or **Plan purchase** on a tower. Select an owned build (or Not placed yet), target, actual available cash and the existing Village discount. Only legal forward purchases are offered. The remaining cost is the sum of individual upgrades at the selected difficulty. Discounts of 10/15/20/25% are estimated for placement and tier 1-3 purchases, rounded to the nearest $5; no discount is assumed for tiers 4-5. The planner does not account for Monkey Knowledge, free upgrades, selling, special discounts or merging/sacrifices. Mark next purchase records the purchase and subtracts its cost; it does not interact with the game.

Choose the current round and round set under Rounds. Plan projects purchases after each modeled round using estimated pop/end-of-round cash and optional extra net cash per round. Half Cash reduces round income; CHIMPS excludes extra income and Farms. Predictions stop at the first round with unknown income. Farm efficiency compares full purchase cost with modeled collected cash; banks show deposits separately, without assuming when interest or withdrawals occur. Incremental farm payback assumes full collection and no other changes. Preferences persist locally, separately from the snapshot.

Strategy and synergies includes 81 editorial path profiles, paired with the existing individual recommendations for 405 main upgrades. Placement, weaknesses, partners and progression are qualitative guidance, not a playtested ranking. Hero level and Knowledge descriptions are read from the current snapshot; Knowledge suggestions are tower-specific and may require particular upgrades. Native damage restrictions and named ability cooldown/coverage/uniquely matching attack changes use the existing model. Stale crosspath reviews are flagged, and strategy guidance can be revised in intelligence.txt independently of game files.
