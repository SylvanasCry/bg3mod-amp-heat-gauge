-- AMP Heat Gauge, server side.
--
-- AMP (22.80 and later) keeps two global heat counters for Void Capsules
-- (DB_AMP_CapOdds_Heat: SALVAGE and DUST) and a chance curve per item rarity / shard tier
-- (DB_AMP_CapOdds_Curve). AMP computes the chance at roll time:
--   dust    = curve at the current heat;
--   salvage = curve at the current heat scaled by a salvage "wave"
--             (DB_AMP_CapOdds_Wave: a multiplier that slides from Top to Bot, one step
--             per salvage), rounded and clamped to 1..95.
-- This script repeats that computation after every heat or wave change (hooks on
-- PROC_AMP_CapOdds_Bump, _Cool and _WaveStart, plus a slow poll as a fallback) and shows
-- the result on the indicator status the player picked with the Capsule Heat shout:
-- left half = salvaging an item of that rarity, right half = dusting its shard.
-- Green = the highest chance AMP allows (95% salvage, 100% dust), yellow = 50% and
-- above, red = below 50%.
--
-- The icon is changed on the status stats object and synced to the clients. The
-- portrait only redraws a status when that status changes, so the same status is
-- then re-applied to its holders: this redraws it in place (checked in game), while
-- removing it and applying a different one would move it to the end of the row.

local SPELL = "Shout_AMPHeatGauge"
-- Fallback only: the hooks below deliver changes immediately.
local POLL_MS = 15000

-- AMP clamps the salvage chance to 1..95; the dust chance is not clamped.
local SALVAGE_MIN, SALVAGE_MAX = 1, 95
local DUST_MAX = 100

-- Indicator status -> salvage rarity and the shard tier that rarity salvages into.
local TRACKED = {
    AMP_HEATGAUGE_UNCOMMON = { salvage = "Uncommon", dust = "SHARDS_20" },
    AMP_HEATGAUGE_RARE = { salvage = "Rare", dust = "SHARDS_6" },
    AMP_HEATGAUGE_VERYRARE = { salvage = "VeryRare", dust = "SHARDS_2" },
    AMP_HEATGAUGE_LEGENDARY = { salvage = "Legendary", dust = "SHARDS_1" },
}

local shown = {}
-- Each level load starts a new polling loop; older loops see a stale generation and stop.
local generation = 0

local function rows(db, ...)
    local ok, r = pcall(function(...) return db:Get(...) end, ...)
    return ok and r or {}
end

local function heat(kind)
    local r = rows(Osi.DB_AMP_CapOdds_Heat, kind, nil)
    return r[1] and r[1][2] or nil
end

-- Curve value at exactly this heat, as AMP looks it up.
local function curve(kind, key, h)
    local r = rows(Osi.DB_AMP_CapOdds_Curve, kind, key, h, nil)
    return r[1] and r[1][4] or nil
end

-- The salvage wave: top, bottom, length and current step; nil before AMP starts one.
local function wave()
    local r = rows(Osi.DB_AMP_CapOdds_Wave, "SALVAGE", nil, nil, nil, nil)
    if not r[1] then return nil end
    return { top = r[1][2], bot = r[1][3], len = r[1][4], step = r[1][5] }
end

-- Wave multiplier in percent, with AMP's integer arithmetic (PROC_AMP_VoidCapsule_SalvageRoll).
local function multiplier(w)
    return w.top - (w.top - w.bot) * w.step // (w.len - 1)
end

-- The chance AMP will use for the next salvage of this rarity.
local function salvageChance(rarity, h, w)
    local base = curve("SALVAGE", rarity, h)
    if not base or not w then return nil end
    local c = (base * multiplier(w) + 50) // 100
    return math.max(SALVAGE_MIN, math.min(SALVAGE_MAX, c))
end

-- The chance AMP will use for the next dust of a shard of this tier.
local function dustChance(tier, h)
    return curve("DUST", tier, h)
end

-- Debug log for in-game testing: SE console and Script Extender\AMPHeatGauge\debug.log.
-- Off by default; set to true and rebuild to trace every capsule roll and heat step.
local DEBUG = false
local LOG_FILE = "AMPHeatGauge/debug.log"
local MAX_LINES = 3000
local logLines, t0 = {}, Ext.Utils.MonotonicTime()

local function dbg(fmt, ...)
    if not DEBUG then return end
    local s = (Ext.Utils.MonotonicTime() - t0) / 1000
    local ok, msg = pcall(string.format, fmt, ...)
    local line = string.format("%8.1f ", s) .. (ok and msg or fmt)
    _P("[AMPHeatGauge] " .. line)
    logLines[#logLines + 1] = line
    if #logLines > MAX_LINES then table.remove(logLines, 1) end
    pcall(Ext.IO.SaveFile, LOG_FILE, table.concat(logLines, "\n") .. "\n")
end

local function itemName(guid)
    local ok, h = pcall(Osi.GetDisplayName, guid)
    local s = ok and h and Ext.Loca.GetTranslatedString(h)
    return (s and s ~= "") and s or tostring(guid)
end

local function heatText()
    local w = wave()
    local wt = w and string.format("wave top=%d bot=%d len=%d step=%d mult=%d", w.top, w.bot, w.len, w.step,
        multiplier(w)) or "no wave"
    return string.format("heat SALVAGE=%s DUST=%s; %s", tostring(heat("SALVAGE")), tostring(heat("DUST")), wt)
end

local function color(c, max)
    if c >= max then return "G" end
    if c >= 50 then return "Y" end
    return "R"
end

-- Re-applies the indicator to everyone who has it so the portrait picks up the new icon.
local function redraw(name, old, new)
    for _, r in pairs(rows(Osi.DB_Players, nil)) do
        if Osi.HasActiveStatus(r[1], name) == 1 then
            Osi.ApplyStatus(r[1], name, -1, 1)
            dbg("gauge %s on %s: %s -> %s", name, itemName(r[1]), tostring(old), new)
        end
    end
end

local function update(force)
    local hs, hd, w = heat("SALVAGE"), heat("DUST"), wave()
    for name, t in pairs(TRACKED) do
        local icon, params = "AMP_HeatGauge_Off", "0;0;0;0"
        if hs and hd then
            local cs, cd = salvageChance(t.salvage, hs, w), dustChance(t.dust, hd)
            if cs and cd then
                icon = "AMP_HeatGauge_" .. color(cs, SALVAGE_MAX) .. color(cd, DUST_MAX)
                params = string.format("%d;%d;%d;%d", cs, cd, hs, hd)
            end
        end
        local key = icon .. "|" .. params
        if force or shown[name] ~= key then
            local s = Ext.Stats.Get(name)
            if s then
                s.Icon = icon
                s.DescriptionParams = params
                Ext.Stats.Sync(name)
                local old = shown[name]
                shown[name] = key
                redraw(name, old, key)
            end
        end
    end
end

local function safeUpdate()
    local ok, err = pcall(update, false)
    if not ok then Ext.Utils.PrintError("[AMPHeatGauge] " .. tostring(err)) end
end

local function poll(gen)
    if gen ~= generation then return end
    safeUpdate()
    Ext.Timer.WaitFor(POLL_MS, function() poll(gen) end)
end

-- Every salvage or dust attempt bumps its heat (and steps the salvage wave),
-- every cooling step lowers it, and AMP starts the first wave after a load.
Ext.Osiris.RegisterListener("PROC_AMP_CapOdds_Bump", 1, "after", function(kind)
    dbg("Bump %s -> %s", tostring(kind), heatText())
    safeUpdate()
end)
Ext.Osiris.RegisterListener("PROC_AMP_CapOdds_Cool", 1, "after", function(kind)
    dbg("Cool %s -> %s", tostring(kind), heatText())
    safeUpdate()
end)
Ext.Osiris.RegisterListener("PROC_AMP_CapOdds_WaveStart", 1, "after", function(kind)
    dbg("WaveStart %s -> %s", tostring(kind), heatText())
    safeUpdate()
end)

local function verdict(roll, chance)
    if type(roll) ~= "number" or type(chance) ~= "number" then return "?" end
    return roll < chance and "SUCCESS" or "FAIL"
end

-- Debug only: the actual capsule rolls with the chance AMP used and the chance the gauge
-- computed for the same state. "before" so the item still exists for its name and the
-- heat and wave are not bumped yet; success when roll < chance.
Ext.Osiris.RegisterListener("PROC_AMP_VoidCapsule_SalvageApply", 6, "before",
    function(item, _, _, roll, chance, rarity)
        local gauge = salvageChance(rarity, heat("SALVAGE"), wave())
        dbg("SALVAGE roll: %s [%s] roll=%s chance=%s gauge=%s -> %s; %s", itemName(item), tostring(rarity),
            tostring(roll), tostring(chance), tostring(gauge), verdict(roll, chance), heatText())
    end)
Ext.Osiris.RegisterListener("PROC_AMP_VoidCapsule_ShardApply", 5, "before",
    function(shard, _, _, roll, chance)
        local reg = rows(Osi.DB_ToT_ShardReg, Osi.GetTemplate(shard), nil)
        local tier = reg[1] and reg[1][2] or "SHARDS_20"
        dbg("DUST roll: %s [%s] roll=%s chance=%s gauge=%s -> %s; %s", itemName(shard), tier,
            tostring(roll), tostring(chance), tostring(dustChance(tier, heat("DUST"))),
            verdict(roll, chance), heatText())
    end)

local function grant(char)
    if Osi.HasSpell(char, SPELL) == 0 then
        Osi.AddSpell(char, SPELL, 0, 1)
    end
end

Ext.Osiris.RegisterListener("LevelGameplayStarted", 2, "after", function(_, _)
    dbg("LevelGameplayStarted (generation %d); %s", generation + 1, heatText())
    for _, r in pairs(rows(Osi.DB_Players, nil)) do grant(r[1]) end
    -- Loading a save restores the stats from the files: push the current state again.
    pcall(update, true)
    -- Timers do not survive a load, so the polling loop is restarted every time.
    generation = generation + 1
    local gen = generation
    Ext.Timer.WaitFor(POLL_MS, function() poll(gen) end)
end)

Ext.Osiris.RegisterListener("CharacterJoinedParty", 1, "after", grant)
