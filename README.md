# AMP Heat Gauge

A portrait indicator for the AMP Plus Void Capsule heat. AMP Plus keeps two global
heat counters (`DB_AMP_Plus_CapOdds_Heat`: SALVAGE and DUST). Each capsule attempt
adds 1, and the counter cools by 1 every 15 turns (90 s out of combat). The chance
drops along a curve per item rarity and per shard tier (`DB_AMP_Plus_CapOdds_Curve`).

The mod shows that state on the character's portrait. Nothing about the mechanics changes.

## Use

Every party member gets a free shout container, **Capsule Heat**:

| Option | Tracks | Shard tier → coin |
| --- | --- | --- |
| Track Uncommon | Uncommon item salvage | SHARDS_20 → Fey Coin |
| Track Rare | Rare item salvage | SHARDS_6 → Shadowfell Coin |
| Track Very Rare | Very Rare item salvage | SHARDS_2 → Astral Coin |
| Track Legendary | Legendary item salvage | SHARDS_1 → Celestial Coin |
| Hide Heat Gauge | removes the indicator | |

The chosen indicator is a permanent status split in two halves:

- **left half:** the chance to salvage an item of that rarity;
- **right half:** the chance to dust its shard into a coin.

The halves are green at 100%, yellow at 50–99% and red below 50%. The tooltip shows
the exact chances and both heat values. The icon is grey when AMP Plus heat data
is not found.

## How it works

`ScriptExtender/Lua/BootstrapServer.lua` hooks `PROC_AMP_Plus_CapOdds_Stamp`, which AMP
Plus calls after every attempt, every cooling step and every level load (the hook was
checked in game). It also polls every 15 s, in case AMP renames the procedure. It writes the
icon name and `DescriptionParams` into the indicator status stats and calls
`Ext.Stats.Sync`.

The portrait does not notice a stats change on a permanent status: it redraws a
status only when the status itself changes. So after each change the script
re-applies the same status to its holders. That redraws icon and tooltip in place,
while removing it and applying a different status would move it to the end of the
row (both checked in game, 2026-11-19/20).

Timers do not survive a save load. The polling loop is restarted on every
`LevelGameplayStarted`, and a generation counter stops any older loop.

## Layout

| Path | Role |
| --- | --- |
| `src/` | Static sources: stats, SE config and Lua. |
| `art/make_icons.py` | Icon renderer (PingDot-style disc, `soft_seam` divider); `preview` draws the variant sheet. |
| `art/highlight_screenshots.py` | Dims everything outside the regions of interest on raw 2560x1600 game screenshots. |
| `screenshots/` | In-game screenshots (English UI): the shout, picking a rarity, a cold and a heated gauge. |
| `build.py` | Draws the icons and writes the atlas (DXT5 with mips), UV list, TextureBank entry, tooltip/controller icons, GUI metadata, loca (English, Russian, Ukrainian) and meta.lsx, then packs. |
| `build/` | Output: `src/`, `AMPHeatGauge.pak`, `atlas_preview.png`. |
| `nexus/` | Nexus release: `info.json` for BG3 Mod Manager, the BBCode description and the summary. `AMPHeatGauge.zip` (pak + `info.json`) is rebuilt for each release and not committed. |

## Build

```
<venv>/python -I build.py <abs out dir> <abs Divine.exe>
```

Requires Pillow and numpy. Requires Script Extender in game, and AMP Plus for the
data and the coin icons on the shout options.

`VERSION` in `build.py` has three parts: major, feature, fix. The fourth Version64
field (build) is always 0. For a release, zip `build/AMPHeatGauge.pak` with
`nexus/info.json` into `nexus/AMPHeatGauge.zip`, and update the `Version` in
`info.json` to the new Version64.

## Release

Published on Nexus Mods on 2026-11-25:
<https://www.nexusmods.com/baldursgate3/mods/26943> (version 1.0.0).

Paramonov, the author of Ancient Mega Pack and AMP Plus, agreed to the release on
2026-11-24 in the AMP Discord. The mod.io reuse permissions of both mods allow derived
mods with credit. The heat data names (`DB_AMP_Plus_CapOdds_Heat`,
`DB_AMP_Plus_CapOdds_Curve`, `PROC_AMP_Plus_CapOdds_Stamp`) are AMP Plus internals
with no stability promise. The mod was tested with AMP Plus 1.14.3.

## Status

Verified in game on 2026-11-20:

- the shout container, the coin icons on the options and the custom atlas icons work;
- icon and tooltip update on their own, also after an F8 reload;
- with the `PROC_AMP_Plus_CapOdds_Stamp` hook and the debug log, 4 salvages and 3 dusts
  of Uncommon were checked. Every AMP roll used exactly the chance the gauge showed
  before it. Each counter cooled exactly 90 s after the first attempt of its kind, and
  the icon followed within 0.1 s.

The debug log is kept but off (`DEBUG = false` in `BootstrapServer.lua`). Set it to
`true` and rebuild to trace every capsule roll, heat step and icon change in the SE
console and in `Script Extender\AMPHeatGauge\debug.log`.

## Permissions

The source is public so that anyone can see what the mod does. It has no open-source
license: all rights are reserved by the author, Sylvanas Cry.

- You may install and use the mod, and read and study the code.
- Please do not re-upload the mod or a modified copy to Nexus Mods, mod.io or anywhere
  else. Ask first by opening an issue in this repository.
- Official releases come only from this repository and the author's own mod pages.

Ancient Mega Pack and AMP Plus are made by Paramonov. This mod contains no AMP files.
