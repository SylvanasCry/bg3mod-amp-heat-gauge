# AMP Heat Gauge

A portrait indicator for the Ancient Mega Pack Void Capsule heat. AMP keeps two global
heat counters (`DB_AMP_CapOdds_Heat`: SALVAGE and DUST). Each capsule attempt adds 1,
and the counter cools by 1 after a random 45–135 s. The chance drops along a curve per
item rarity and per shard tier (`DB_AMP_CapOdds_Curve`). The salvage chance is also
scaled by a salvage wave (`DB_AMP_CapOdds_Wave`): a multiplier that slides from a
random top (120–160%) to a random bottom (50–70%) over 3–7 salvages, one step per
salvage, and then starts again. AMP rounds the salvage chance and clamps it to 1–95%.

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

A half is green at the best chance there is, yellow at 50% or more and red below 50%.
Green means a guaranteed 100% only on the dust half. AMP clamps the salvage chance to
95%, so a green salvage half is 95% and can still fail; the in-game description says
so. The tooltip shows the exact chances of the next attempt and both heat values. The
icon is grey when the AMP heat data is not found.

## How it works

AMP computes the chance at roll time (`PROC_AMP_VoidCapsule_SalvageRoll` and
`PROC_AMP_VoidCapsule_ShardStart` in `AMP_VoidCapsule_Use.txt`).
`ScriptExtender/Lua/BootstrapServer.lua` repeats that computation from the same data
after every heat or wave change: it hooks `PROC_AMP_CapOdds_Bump` (every attempt, also
steps the wave), `PROC_AMP_CapOdds_Cool` (every cooling step) and
`PROC_AMP_CapOdds_WaveStart` (the first wave after a load). It also polls every 15 s,
in case AMP renames the procedures. It writes the icon name and `DescriptionParams`
into the indicator status stats and calls `Ext.Stats.Sync`.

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

Requires Pillow and numpy. Requires Script Extender in game, and Ancient Mega Pack
22.80 or later for the data and the coin icons on the shout options.

`VERSION` in `build.py` has three parts: major, feature, fix. The fourth Version64
field (build) is always 0. For a release, zip `build/AMPHeatGauge.pak` with
`nexus/info.json` into `nexus/AMPHeatGauge.zip`, and update the `Version` in
`info.json` to the new Version64.

## Release

Published on Nexus Mods on 2026-11-25:
<https://www.nexusmods.com/baldursgate3/mods/26943> (version 1.0.0; 1.0.1 on
2026-12-10).

Paramonov, the author of Ancient Mega Pack and AMP Plus, agreed to the release on
2026-11-24 in the AMP Discord. The mod.io reuse permissions of both mods allow derived
mods with credit. The heat data names (`DB_AMP_CapOdds_Heat`, `DB_AMP_CapOdds_Curve`,
`DB_AMP_CapOdds_Wave`, `PROC_AMP_CapOdds_Bump`, `_Cool`, `_WaveStart`) are AMP
internals with no stability promise.

Version 1.0.0 read the AMP Plus 1.14 data (`DB_AMP_Plus_CapOdds_*` and the
`PROC_AMP_Plus_CapOdds_Stamp` hook). AMP 22.80 and AMP Plus 1.16 moved the capsule
odds into AMP itself and removed Stamp, so 1.0.1 reads the new data and no longer
supports AMP Plus 1.14.

## Status

Version 1.0.0 was verified in game on 2026-11-20 with AMP Plus 1.14.3:

- the shout container, the coin icons on the options and the custom atlas icons work;
- icon and tooltip update on their own, also after an F8 reload;
- with the `PROC_AMP_Plus_CapOdds_Stamp` hook and the debug log, 4 salvages and 3 dusts
  of Uncommon were checked. Every AMP roll used exactly the chance the gauge showed
  before it. Each counter cooled exactly 90 s after the first attempt of its kind, and
  the icon followed within 0.1 s.

Version 1.0.1 was verified in game on 2026-12-10 with AMP 22.80.2.12 and AMP Plus
1.16.1.1, with the debug log:

- 27 capsule rolls (salvages and dusts of Uncommon, chances from 8% to 100%), most of
  them driven by `!grind test` from `bg3/tools/capsule_grind.lua`. Every AMP roll used
  exactly the chance the gauge showed before it;
- the salvage wave: a random step after a load, three new waves that each start at
  their top, the 95% clamp and the rounding;
- the hooks: `Bump` runs after the wave step, `Cool` on both counters, `WaveStart`
  after a load; F5 and F8 at a non-zero heat restore the same chances.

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
