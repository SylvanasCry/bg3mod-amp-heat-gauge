-- AMP Heat Gauge, server side.
--
-- AMP Plus keeps two global heat counters for Void Capsules (DB_AMP_Plus_CapOdds_Heat:
-- SALVAGE and DUST) and a chance curve per item rarity / shard tier
-- (DB_AMP_Plus_CapOdds_Curve). After every attempt, every cooling step and every level
-- load it calls PROC_AMP_Plus_CapOdds_Stamp(); this script hooks that procedure (and
-- polls slowly as a fallback, in case AMP renames it) and shows the result on the
-- indicator status the player picked with the Capsule Heat shout:
-- left half = salvaging an item of that rarity, right half = dusting its shard.
-- Green = 100%, yellow = 50-99%, red = below 50%.
--
-- The icon is changed on the status stats object and synced to the clients. The
-- portrait only redraws a status when that status changes, so the same status is
-- then re-applied to its holders: this redraws it in place (checked in game), while
-- removing it and applying a different one would move it to the end of the row.

local SPELL = "Shout_AMPHeatGauge"
-- Fallback only: the Stamp hook below delivers changes immediately.
local POLL_MS = 15000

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
    local r = rows(Osi.DB_AMP_Plus_CapOdds_Heat, kind, nil)
    return r[1] and r[1][2] or nil
end

-- Chance at the given heat; the curve stops at the heat cap, so look downward.
local function chance(kind, key, h)
    for x = h, 0, -1 do
        local r = rows(Osi.DB_AMP_Plus_CapOdds_Curve, kind, key, x, nil)
        if r[1] then return r[1][4] end
    end
    return nil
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
    return string.format("heat SALVAGE=%s DUST=%s", tostring(heat("SALVAGE")), tostring(heat("DUST")))
end

-- The chances AMP itself will use for the next roll (its active tables; may briefly hold two rows).
local function activeText()
    local function vals(db, key)
        local t = {}
        for _, r in pairs(rows(db, key, nil)) do t[#t + 1] = tostring(r[2]) end
        return #t > 0 and table.concat(t, "|") or "-"
    end
    return string.format("AMP active: salvage U/R/VR/L=%s/%s/%s/%s dust 20/6/2/1=%s/%s/%s/%s",
        vals(Osi.DB_AMP_VoidCapsule_SalvageChanceActive, "Uncommon"),
        vals(Osi.DB_AMP_VoidCapsule_SalvageChanceActive, "Rare"),
        vals(Osi.DB_AMP_VoidCapsule_SalvageChanceActive, "VeryRare"),
        vals(Osi.DB_AMP_VoidCapsule_SalvageChanceActive, "Legendary"),
        vals(Osi.DB_AMP_VoidCapsule_ShardCoinChanceByTier, "SHARDS_20"),
        vals(Osi.DB_AMP_VoidCapsule_ShardCoinChanceByTier, "SHARDS_6"),
        vals(Osi.DB_AMP_VoidCapsule_ShardCoinChanceByTier, "SHARDS_2"),
        vals(Osi.DB_AMP_VoidCapsule_ShardCoinChanceByTier, "SHARDS_1"))
end

local function color(c)
    if c >= 100 then return "G" end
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
    local hs, hd = heat("SALVAGE"), heat("DUST")
    for name, t in pairs(TRACKED) do
        local icon, params = "AMP_HeatGauge_Off", "0;0;0;0"
        if hs and hd then
            local cs, cd = chance("SALVAGE", t.salvage, hs), chance("DUST", t.dust, hd)
            if cs and cd then
                icon = "AMP_HeatGauge_" .. color(cs) .. color(cd)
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

-- AMP Plus restamps its chance tables right after any heat change (checked in game).
Ext.Osiris.RegisterListener("PROC_AMP_Plus_CapOdds_Stamp", 0, "after", function()
    dbg("Stamp: %s; %s", heatText(), activeText())
    safeUpdate()
end)

local function verdict(roll, chance)
    if type(roll) ~= "number" or type(chance) ~= "number" then return "?" end
    return roll < chance and "SUCCESS" or "FAIL"
end

-- Debug only: the heat steps and the actual capsule rolls with the chance AMP used.
-- "before" so the item still exists for its name; success when roll < chance.
Ext.Osiris.RegisterListener("PROC_AMP_Plus_CapOdds_Bump", 1, "after", function(kind)
    dbg("Bump %s -> %s", tostring(kind), heatText())
end)
Ext.Osiris.RegisterListener("PROC_AMP_Plus_CapOdds_Cool", 1, "after", function(kind)
    dbg("Cool %s -> %s", tostring(kind), heatText())
end)
Ext.Osiris.RegisterListener("PROC_AMP_VoidCapsule_SalvageApply", 6, "before",
    function(item, _, _, roll, chance, rarity)
        dbg("SALVAGE roll: %s [%s] roll=%s chance=%s -> %s; %s", itemName(item), tostring(rarity),
            tostring(roll), tostring(chance), verdict(roll, chance), heatText())
    end)
Ext.Osiris.RegisterListener("PROC_AMP_VoidCapsule_ShardApply", 5, "before",
    function(shard, _, _, roll, chance)
        local tpl = Osi.GetTemplate(shard)
        local reg = rows(Osi.DB_ToT_ShardReg, tpl, nil)
        dbg("DUST roll: %s [%s] roll=%s chance=%s -> %s; %s", itemName(shard), reg[1] and reg[1][2] or "?",
            tostring(roll), tostring(chance), verdict(roll, chance), heatText())
    end)

local function grant(char)
    if Osi.HasSpell(char, SPELL) == 0 then
        Osi.AddSpell(char, SPELL, 0, 1)
    end
end

Ext.Osiris.RegisterListener("LevelGameplayStarted", 2, "after", function(_, _)
    dbg("LevelGameplayStarted (generation %d); %s; %s", generation + 1, heatText(), activeText())
    for _, r in pairs(rows(Osi.DB_Players, nil)) do grant(r[1]) end
    -- Loading a save restores the stats from the files: push the current state again.
    pcall(update, true)
    -- Timers do not survive a load, so the polling loop is restarted every time.
    generation = generation + 1
    local gen = generation
    Ext.Timer.WaitFor(POLL_MS, function() poll(gen) end)
end)

Ext.Osiris.RegisterListener("CharacterJoinedParty", 1, "after", grant)
