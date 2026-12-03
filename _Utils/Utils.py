import os
import sys
import time
import re
import json
from _Data.Data_Items import *
from _Data.Data_Config import (
    WAYPOINT_DETECT_RANGE, MAGE_MIN_SAFE_DIST, MAGE_MAX_CAST_DIST,
    ENABLE_HUNTING_RUNEBOOK_RECALL,
    PICKAXE_STOCK_TARGET, PEN_STOCK_TARGET, TONGS_STOCK_TARGET,
    SEWING_KIT_STOCK_TARGET, FLETCHING_TOOL_STOCK_TARGET, DRAW_KNIFE_STOCK_TARGET,
    bandageCooldownSec, bushidoSpellCooldownSec, lootDelaySec,
    petHealThresholdPct, petHealCooldownSec, petCureCooldownSec
)
from _Data.Data_Minable import rareMiningGemIDs

# Item ID for a Runebook (0x22C5) — used by FindAllRunebooksInBackpack() and the recall helpers.
runebookItemID = 0x22C5

# Forge item graphics (ML-era): base forge + colored-forge variants, for ground / FindTypeAll lookups.
forgeGraphicIDs = {
    0x0FB1,
    0x197A, 0x197E, 0x1982, 0x1986, 0x198A, 0x198E, 0x1992, 0x1996,
    0x199A, 0x199E, 0x19A2, 0x19A6, 0x19AA, 0x19AE, 0x19B2, 0x19B6
}

api = None
timers = {}
botActive = True
tempIgnore = {}  # Shared combat ignore list: {serial: expiry_timestamp}
lastTargetSerial = 0
lastTargetPos = None
_lootWaitPending = False
stuckPosCounter = 0
lastStepPos = (0, 0)
lastPathfindDest = (0, 0)
pfAvoidDest = None       # destination the client pathfinder couldn't route to
pfAvoidUntil = 0.0       # wall-clock time until we retry client pathfinding for that dest
PF_AVOID_RETRY_SEC = 5.0 # seconds of direct running before re-trying the client pathfinder
pfLastMovePos = None     # last position seen while using the client pathfinder (stall detect)
pfLastMoveTime = 0.0     # wall-clock time we last moved (stall detect)
PF_STALL_SEC = 4.0       # seconds of "pathfinding" with no movement before direct running
honoredTargets = {}
discordedTargets = {}  # Discordance/Peacemaking debuff tracker: {serial: expiry_timestamp}


# ============================================================================
# GLOBAL CONTEXT (To be populated by Automation.py at runtime)
# ============================================================================

# Helper functions moved from Automation.py
def CheckTimer(name):
        return time.time() > timers.get(name, 0)


def SetTimer(name, delay_sec):
        timers[name] = time.time() + delay_sec


def GetSkill(name):
        skill = api.GetSkill(name)
        return skill.Value if skill else 0.0


def GetBlacksmithSkill():
        return max(GetSkill('Blacksmithy'), GetSkill('Blacksmith'))


def GetTailoringSkill():
        return GetSkill('Tailoring')


def GetEvalIntelSkill():
        return max(GetSkill('Eval Intel'), GetSkill('Evaluating Intelligence'))


def GetPlayerFollowers():
        """Returns the player's current follower slot count safely."""
        for attr in ("Followers", "FollowerCount", "FollowersCurrent"):
            val = getattr(api.Player, attr, None)
            if val is not None:
                try:
                    return int(val)
                except Exception:
                    pass
        return 0


def SendGuildMessage(text):
        """Sends a message to the UO guild chat channel using the standard '\\ ' prefix."""
        clean_text = str(text).strip()
        if not clean_text:
            return
        if hasattr(API, "GuildMsg"):
            try:
                api.GuildMsg(clean_text)
                return
            except Exception:
                pass
        if hasattr(API, "Msg"):
            api.Msg(f"\\ {clean_text}")
        elif hasattr(API, "Say"):
            api.Say(f"\\ {clean_text}")


def GetPlayerStamina():
        """Returns (current_stam, max_stam) safely across TazUO ApiPlayer property names."""
        cur = getattr(api.Player, "Stamina", getattr(api.Player, "Stam", 100))
        mx = getattr(api.Player, "StaminaMax", getattr(api.Player, "MaxStamina", getattr(api.Player, "StamMax", cur)))
        return cur, mx


def FindObjectSafe(serial):
        """TazUO Legion replacement for FindObject: checks FindItem then FindMobile."""
        if hasattr(API, "FindItem"):
            item = api.FindItem(serial)
            if item:
                return item
        if hasattr(API, "FindMobile"):
            mob = api.FindMobile(serial)
            if mob:
                return mob
        return None


def GetBackpack():
        for candidate in (getattr(API, "Backpack", None), getattr(api.Player, "Backpack", None)):
            if candidate:
                serial = candidate.Serial if hasattr(candidate, "Serial") else candidate
                if serial and int(serial) > 0:
                    return int(serial)
        return None


def EnsureBackpackOpened():
        bp = GetBackpack()
        if bp:
            api.UseObject(bp)
            api.Pause(0.8)
        return bp


def GetAllContainerItems(container_serial):
        """Retrieves all items inside container_serial using UInt32-safe API calls."""
        if not container_serial:
            return []
        if hasattr(API, "ItemsInContainer"):
            items = api.ItemsInContainer(container_serial)
            if items:
                return list(items)
        if hasattr(API, "FindTypeAll"):
            for wildcard in (0, 0xFFFF):
                try:
                    items = api.FindTypeAll(wildcard, container_serial)
                    if items:
                        return list(items)
                except Exception:
                    pass
        return []


def RequestItemOPL(serial):
        """Requests Object Property List (tooltip properties) from TazUO/server for a specific item serial."""
        for req_fn in ("RequestItemProperties", "WaitForItemProperties", "UpdateItemProperties"):
            if hasattr(API, req_fn):
                try:
                    getattr(API, req_fn)(serial)
                except TypeError:
                    try:
                        getattr(API, req_fn)(serial, 1.0)
                    except Exception:
                        pass
                except Exception:
                    pass


def GetItemFullText(item, preserve_newlines=False):
        """Extracts Name + full Object Property List (Properties/NameAndProps/Tooltip) for an item."""
        if item is None:
            return ""
    
        serial = getattr(item, "Serial", 0)
        parts = []
    
        for attr in ("NameAndProps", "PropertyList", "Properties", "Tooltip", "Props", "Description", "Text", "Data", "Name"):
            val = getattr(item, attr, None)
            if callable(val):
                try:
                    val = val()
                except Exception:
                    val = None
            if val:
                if isinstance(val, (list, tuple)):
                    parts.extend(str(p) for p in val)
                else:
                    parts.append(str(val))
    
        for api_fn in ("ItemNameAndProps", "GetItemProperties", "GetPropertyList", "GetTooltip", "ItemProperties", "GetItemProps"):
            if hasattr(API, api_fn) and serial:
                try:
                    raw = getattr(API, api_fn)(serial)
                    if raw:
                        if isinstance(raw, (list, tuple)):
                            parts.extend(str(p) for p in raw)
                        else:
                            parts.append(str(raw))
                except Exception:
                    pass
    
        combined_preview = " ".join(parts).strip()
        if serial and (not combined_preview or combined_preview.lower() in ("runebook", "a bulk order deed", "bulk order deed")):
            RequestItemOPL(serial)
            api.Pause(0.35)
            refreshed = FindObjectSafe(serial) or item
            for attr in ("NameAndProps", "PropertyList", "Properties", "Tooltip", "Props", "Name"):
                val = getattr(refreshed, attr, None)
                if callable(val):
                    try:
                        val = val()
                    except Exception:
                        val = None
                if val:
                    if isinstance(val, (list, tuple)):
                        parts.extend(str(p) for p in val)
                    else:
                        parts.append(str(val))
            for api_fn in ("ItemNameAndProps", "GetItemProperties", "GetPropertyList", "GetTooltip"):
                if hasattr(API, api_fn):
                    try:
                        raw = getattr(API, api_fn)(serial)
                        if raw:
                            if isinstance(raw, (list, tuple)):
                                parts.extend(str(p) for p in raw)
                            else:
                                parts.append(str(raw))
                    except Exception:
                        pass
    
        sep = "\n" if preserve_newlines else " "
        combined = sep.join(parts)
        cleaned = re.sub(r'<[^>]+>', sep, combined)
        if preserve_newlines:
            lines = [re.sub(r'[ \t]+', ' ', ln).strip() for ln in cleaned.splitlines()]
            return "\n".join(ln for ln in lines if ln)
        cleaned = re.sub(r'\s+', ' ', cleaned).strip()
        return cleaned


def FindLayerItem(layer_name):
        if hasattr(API, "FindLayer"):
            return api.FindLayer(layer_name)
        if hasattr(API, "GetItemOnLayer"):
            return api.GetItemOnLayer(layer_name)
        if hasattr(api.Player, "FindLayer"):
            return api.Player.FindLayer(layer_name)
        return None


def GetItemHue(item):
        return int(getattr(item, "Hue", getattr(item, "Color", 0)) or 0)


def CountTypeInContainer(graphic, container_serial, color=-1):
        total = 0
        if hasattr(API, "FindTypeAll"):
            items = api.FindTypeAll(graphic, container_serial) or []
            for it in items:
                if color == -1 or GetItemHue(it) == color:
                    total += getattr(it, "Amount", 1) or 1
        else:
            item = api.FindType(graphic, container_serial)
            if item and (color == -1 or GetItemHue(item) == color):
                total = getattr(item, "Amount", 1) or 1
        return total


def GetTotalRareGemCountInBackpack(bp=None):
        if bp is None:
            bp = GetBackpack()
        total = 0
        for gemId in rareMiningGemIDs:
            total += CountTypeInContainer(gemId, bp)
        return total


def GetTotalGoldCountInBackpack(bp=None):
        if bp is None:
            bp = GetBackpack()
        return CountTypeInContainer(goldItemID, bp)


def IsOverweightThreshold(ratio=0.90):
        cur_weight = getattr(api.Player, "Weight", 0) or 0
        max_weight = getattr(api.Player, "WeightMax", getattr(api.Player, "MaxWeight", 400)) or 400
        return cur_weight >= (max_weight * ratio)


def UnloadGoldFromBackpack(bp=None, target_bag_serial=None, max_passes=4):
        """Moves all gold coins (0x0EED) in backpack into goldBagSerial (0x40DB91BB)."""
        if target_bag_serial is None:
                target_bag_serial = goldBagSerial
        if bp is None:
                bp = GetBackpack()
        if GetTotalGoldCountInBackpack(bp) == 0:
                return True

        target_bag = FindObjectSafe(target_bag_serial)
        if not target_bag:
                api.SysMsg(f"Gold Unload ERROR: Gold bag 0x{target_bag_serial:X} not found nearby!", 33)
                return False

        for attempt in range(max_passes):
                if api.StopRequested or not botActive or api.Player.IsDead:
                        return False

                if GetTotalGoldCountInBackpack(bp) == 0:
                        return True

                api.UseObject(target_bag.Serial)
                api.Pause(0.8)

                if hasattr(API, "FindTypeAll"):
                        gold_stacks = api.FindTypeAll(goldItemID, bp) or []
                else:
                        single = api.FindType(goldItemID, bp)
                        gold_stacks = [single] if single else []

                for g in gold_stacks:
                        if api.StopRequested or not botActive:
                                return False
                        api.MoveItem(g.Serial, target_bag.Serial, 0)
                        api.Pause(0.9)

                if GetTotalGoldCountInBackpack(bp) == 0:
                        api.SysMsg("Gold Unload: All gold unloaded into gold bag.", 65)
                        return True

                api.SysMsg(f"Gold Unload: Retrying leftover gold unload (attempt {attempt + 2}/{max_passes})...", 48)
                api.Pause(1.0)

        return GetTotalGoldCountInBackpack(bp) == 0
def UnloadGemsFromBackpack(bp, target_bag_serial, max_passes=3):
        """Moves all rare mining gems in backpack into crafting resources / reagent bag (CRAFTING_RESOURCES_BAG)."""
        if GetTotalRareGemCountInBackpack(bp) == 0:
            return True
    
        target_bag = FindObjectSafe(target_bag_serial)
        if not target_bag:
            return False
    
        for attempt in range(max_passes):
            if api.StopRequested or not botActive or api.Player.IsDead:
                return False
    
            if GetTotalRareGemCountInBackpack(bp) == 0:
                return True
    
            api.UseObject(target_bag.Serial)
            api.Pause(0.8)
    
            for gemId in rareMiningGemIDs:
                if hasattr(API, "FindTypeAll"):
                    gems = api.FindTypeAll(gemId, bp) or []
                else:
                    single = api.FindType(gemId, bp)
                    gems = [single] if single else []
    
                for gem in gems:
                    if api.StopRequested or not botActive:
                        return False
                    api.MoveItem(gem.Serial, target_bag.Serial, 0)
                    api.Pause(0.85)
    
            if GetTotalRareGemCountInBackpack(bp) == 0:
                return True
    
            api.SysMsg(f"Miner: Retrying leftover gem unload (attempt {attempt + 2}/{max_passes})...", 48)
            api.Pause(1.0)
    
        return GetTotalRareGemCountInBackpack(bp) == 0


def FindScissors(container):
        """Return the first scissors found in `container` (a backpack item or a bag serial),
        matching any known scissors graphic. Scissors ship under more than one ID, so search all."""
        if not container:
            return None
        for sid in scissorsItemIDs:
            found = API.FindType(sid, container)
            if found:
                return found
        return None

def CutHidesToLeather(max_cuts=60, store=True):
        """
        Cuts every uncut hide in the backpack into leather using scissors (reduces weight).
        Reuses the proven BOD cutting pattern (UseObject(scissors) -> WaitForTarget -> Target(hide)).

        store=True  : after cutting, deposit the resulting leather into CRAFTING_RESOURCES_BAG.
                      Use this at home, where the bag is reachable.
        store=False : just cut and leave the leather in the backpack. Use this in the field
                      right after a loot - the crafting bag is not reachable away from home.

        No-ops silently when there are no hides to cut. Returns the number of hides cut.
        """
        bp = GetBackpack()
        if not bp:
            return 0

        def _hide_units():
            return sum(CountTypeInContainer(hid, bp) for hid in hideItemIDs)

        total_start = _hide_units()
        if total_start == 0:
            return 0

        # Locate scissors (backpack first; else crafting bag only when at home). Bring to backpack.
        scissors = FindScissors(bp) or (FindScissors(CRAFTING_RESOURCES_BAG) if store else None)
        if not scissors:
            if store:
                api.SysMsg(f"Cut Leather: {total_start} hide(s) in backpack but no scissors found - cannot cut.", 33)
            return 0
        if getattr(scissors, "Container", None) != bp:
            API.MoveItem(scissors.Serial, bp, 1)
            API.Pause(0.75)

        cuts = 0
        for _ in range(max_cuts):
            if getattr(api, "StopRequested", False) or not botActive or getattr(getattr(api, "Player", None), "IsDead", False):
                break
            target_hide = None
            for hid in hideItemIDs:
                target_hide = API.FindType(hid, bp)
                if target_hide:
                    break
            if not target_hide:
                break
            API.CancelTarget()
            API.UseObject(scissors.Serial)
            if API.WaitForTarget(timeout=2.0):
                API.Target(target_hide.Serial)
                API.Pause(1.0)
                cuts += 1
            else:
                api.SysMsg("Cut Leather: Timed out waiting for cut target; stopping.", 33)
                break

        stored = 0
        if store and cuts:
            for lid in leatherItemIDs:
                moved = MoveAllTypeFromBackpackToContainer(lid, bp, CRAFTING_RESOURCES_BAG, "Leather")
                if isinstance(moved, int):
                    stored += moved

        if cuts:
            if store and stored:
                api.SysMsg(f"Cut Leather: cut {cuts} hide(s), stored {stored} leather in crafting bag.", 65)
            else:
                api.SysMsg(f"Cut Leather: cut {cuts} hide(s) into leather (weight reduced).", 48)
        return cuts

def MoveAllTypeFromBackpackToContainer(graphic, bp, dest_serial, label="item", keep_count=0):
        """Moves matching items in the backpack into dest_serial while retaining `keep_count` items in backpack."""
        if hasattr(API, "FindTypeAll"):
            items = api.FindTypeAll(graphic, bp) or []
        else:
            single = api.FindType(graphic, bp)
            items = [single] if single else []
    
        if len(items) <= keep_count:
            return True
    
        for it in items[keep_count:]:
            if api.StopRequested or not botActive:
                return False
            api.MoveItem(it.Serial, dest_serial, 0)
            api.Pause(0.75)
    
        remaining = CountTypeInContainer(graphic, bp)
        if remaining > keep_count:
            api.SysMsg(f"Tinker WARNING: {remaining - keep_count} extra {label}(s) remained in backpack (supply bag may be full or unreachable).", 33)
            return False
        return True


def OffloadLeatherToBag(bp=None):
        """Move all cut leather (graphic CUT_LEATHER_ID = 0x1081, any hue) out of the backpack into
        the dedicated LEATHER_BAG. Called at home when unloading loot. No-ops if there's nothing to move."""
        bp = bp or GetBackpack()
        if not bp:
            return
        if CountTypeInContainer(CUT_LEATHER_ID, bp) > 0:
            MoveAllTypeFromBackpackToContainer(CUT_LEATHER_ID, bp, LEATHER_BAG, "Cut Leather")


def EnsureToolRetainedInBackpack(graphic, bp, supply_bag_serial, label="tool"):
        """Ensures at least 1 of `graphic` stays in the Crafter's backpack, pulling from `supply_bag_serial` if missing."""
        if CountTypeInContainer(graphic, bp) >= 1:
            return True
    
        api.UseObject(supply_bag_serial)
        api.Pause(0.75)
        spare = api.FindType(graphic, supply_bag_serial)
        if spare:
            api.MoveItem(spare.Serial, bp, 1)
            api.Pause(0.75)
            if CountTypeInContainer(graphic, bp) >= 1:
                api.SysMsg(f"Crafter: Pulled 1 {label} into backpack for safekeeping.", 65)
                return True
        return False


def Distance(x1, y1, x2, y2):
        return max(abs(x1 - x2), abs(y1 - y2))


def SetWarModeSafe(enable):
        if getattr(api.Player, "WarMode", False) == enable:
            return
        if hasattr(API, "SetWarMode"):
            api.SetWarMode(enable)
        elif hasattr(API, "WarMode"):
            try:
                api.WarMode(enable)
            except TypeError:
                api.WarMode()


def EquipItemSafe(serial):
        """Equips an item by serial using TazUO Legion api.EquipItem."""
        if hasattr(API, "EquipItem"):
            api.EquipItem(serial)
            return True
        if hasattr(API, "UseObject"):
            api.UseObject(serial)
            return True
        return False


def UnEquipItemSafe(serial):
        """Unequips an item by serial into the player's backpack."""
        for fn_name in ("UnEquipItem", "UnequipItem", "UnEquip", "Unequip"):
            if hasattr(API, fn_name):
                getattr(API, fn_name)(serial)
                return True
        bp = GetBackpack()
        if bp:
            api.MoveItem(serial, bp, 1)
            return True
        return False
    


def IsKnight():
        has_melee_weapon_skill = any(
            GetSkill(skill) >= 40.0 for skill in ('Swordsmanship', 'Mace Fighting', 'Fencing')
        )
        knight_core_skills = (
            'Parrying',
            'Tactics',
            'Bushido',
            'Resisting Spells',
            'Chivalry',
        )
        return has_melee_weapon_skill and all(GetSkill(skill) >= 40.0 for skill in knight_core_skills)


def IsArcherTamer():
        return (
            GetSkill('Animal Taming') >= 105.0
            and GetSkill('Animal Lore') >= 105.0
            and GetSkill('Veterinary') >= 25.0
            and all(
                GetSkill(skill) >= 40.0
                for skill in ('Archery', 'Tactics', 'Chivalry', 'Resisting Spells')
            )
        )


def IsDiscordMage():
        has_bard_debuff = (
            GetSkill('Discordance') >= 100.0
            or GetSkill('Peacemaking') >= 100.0
        )
        return (
            GetSkill('Magery') >= 80.0
            and GetEvalIntelSkill() >= 80.0
            and GetSkill('Spirit Speak') >= 80.0
            and GetSkill('Musicianship') >= 80.0
            and has_bard_debuff
        )


def IsMage():
        return (
            GetSkill('Magery') >= 80.0
            and GetEvalIntelSkill() >= 80.0
            and GetSkill('Necromancy') >= 80.0
            and GetSkill('Spirit Speak') >= 80.0
            and GetSkill('Meditation') >= 80.0
            and GetSkill('Resisting Spells') >= 80.0
        )


def HasWeaponSkillAbove30():
        for skill in ('Archery', 'Swordsmanship', 'Mace Fighting', 'Fencing'):
            if GetSkill(skill) >= 30.0:
                return True
        return False


def RunToTile(x, y, z=None, exact=False, use_walk=False):
        global stuckPosCounter, lastStepPos, lastPathfindDest, pfAvoidDest, pfAvoidUntil, pfLastMovePos, pfLastMoveTime
        currentPos = (api.Player.X, api.Player.Y)
    
        # Exact-arrival final approach: TazUO's client pathfinder stops a tile or two
        # SHORT of the destination and then reports itself idle, so re-issuing Pathfind
        # never gets us onto the exact tile. Within 2 tiles (same Z) we cancel the
        # client pathfinder and walk/run directionally onto the target instead.
        if exact and z is None:
            dx = x - api.Player.X
            dy = y - api.Player.Y
            if max(abs(dx), abs(dy)) <= 2:
                try:
                    if hasattr(API, "CancelPathfinding") and API.Pathfinding():
                        API.CancelPathfinding()
                except Exception:
                    pass
    
        # Prefer TazUO's built-in client pathfinder to eliminate step-by-step rubberbanding/lag
        if exact and z is not None:
            pass  # Z-known target: directional walking ignores Z, use Pathfind below
        elif exact and max(abs(x - api.Player.X), abs(y - api.Player.Y)) <= 2:
            pass  # handled by directional walking at the bottom of this function
        elif hasattr(API, "Pathfind"):
            is_pathfinding = getattr(API, "Pathfinding", None)
            already_active = is_pathfinding() if callable(is_pathfinding) else bool(is_pathfinding)

            dest = (x, y)
            if dest != lastPathfindDest:
                # New leg: restart the client-pathfinder stall timer for this destination.
                pfLastMovePos = None
                pfLastMoveTime = 0.0

            # Time-based stall detection for the client pathfinder (independent of the
            # tick counter used by the directional fallback below).
            if currentPos != pfLastMovePos:
                pfLastMovePos = currentPos
                pfLastMoveTime = time.time()
            elif pfLastMoveTime == 0.0:
                pfLastMoveTime = time.time()
            stalled = (time.time() - pfLastMoveTime) > PF_STALL_SEC

            avoiding = (pfAvoidDest == dest and time.time() < pfAvoidUntil)
            trust_client = False

            if not avoiding:
                # (Re)issue the client pathfinder when starting a fresh leg, when the
                # destination changed, or on a periodic refresh. Pathfind RETURNS whether
                # it found a route -- that return value is exactly what we used to ignore,
                # and ignoring it is what left the character frozen at unreachable tiles.
                if not already_active or lastPathfindDest != dest or CheckTimer('pathfindTimer'):
                    ok = False
                    try:
                        ok = bool(api.Pathfind(x, y, z) if z is not None else api.Pathfind(x, y))
                    except TypeError:
                        try:
                            ok = bool(api.Pathfind(x, y))
                        except Exception:
                            ok = False
                    except Exception:
                        ok = False
                    lastPathfindDest = dest
                    SetTimer('pathfindTimer', 0.85)
                    if not ok:
                        if z is None:
                            # No route to this destination (out of range / blocked): the
                            # client would just stand here holding us. Run directly toward
                            # the tile instead, and retry the pathfinder after a cooldown.
                            pfAvoidDest = dest
                            pfAvoidUntil = time.time() + PF_AVOID_RETRY_SEC
                            try:
                                _sm = getattr(API, "SysMsg", None) or getattr(api, "SysMsg", None)
                                if callable(_sm):
                                    _sm(f"Pathfinder: no route to ({x},{y}); running directly.", 33)
                            except Exception:
                                pass
                    else:
                        trust_client = True
                else:
                    trust_client = already_active

            # Stalled? Client claims to be pathfinding but we haven't moved in a while.
            if trust_client and stalled:
                trust_client = False
                if z is None:
                    pfAvoidDest = dest
                    pfAvoidUntil = time.time() + PF_AVOID_RETRY_SEC

            if trust_client:
                return  # client pathfinder is moving us; nothing more to do this tick

            # Not trusting the client (no route / in cooldown / stalled): stop it from
            # holding the character, then fall through to directional running below.
            try:
                if hasattr(API, "CancelPathfinding") and API.Pathfinding():
                    API.CancelPathfinding()
            except Exception:
                pass
    
        # Fallback directional run if Pathfind is unavailable
        if currentPos == lastStepPos:
            stuckPosCounter += 1
        else:
            stuckPosCounter = 0
        lastStepPos = currentPos
    
        dx = x - api.Player.X
        dy = y - api.Player.Y
    
        if dx > 0 and dy > 0: baseDir = "Southeast"
        elif dx > 0 and dy < 0: baseDir = "Northeast"
        elif dx < 0 and dy > 0: baseDir = "Southwest"
        elif dx < 0 and dy < 0: baseDir = "Northwest"
        elif dx > 0: baseDir = "East"
        elif dx < 0: baseDir = "West"
        elif dy > 0: baseDir = "South"
        else: baseDir = "North"
    
        # use_walk: walk (not run) for the whole approach. Only Felucca sets this --
        # running around town risks guard aggro; Trammel and the other facets are safe.
        if stuckPosCounter >= 2:
            altDirs = {
                "North": "Northeast", "South": "Southwest", "East": "Southeast", "West": "Northwest",
                "Northeast": "East", "Northwest": "North", "Southeast": "South", "Southwest": "West"
            }
            moveDir = altDirs.get(baseDir, baseDir)
            if use_walk:
                if hasattr(API, "Walk"):
                    api.Walk(moveDir)
            else:
                if hasattr(API, "Run"):
                    api.Run(moveDir)
                elif hasattr(API, "Walk"):
                    api.Walk(moveDir)
        else:
            if use_walk:
                if hasattr(API, "Walk"):
                    api.Walk(baseDir)
            else:
                if hasattr(API, "Run"):
                    api.Run(baseDir)
                elif hasattr(API, "Walk"):
                    api.Walk(baseDir)


def KiteFromEnemies(mobs, min_safe_dist=MAGE_MIN_SAFE_DIST, max_cast_dist=MAGE_MAX_CAST_DIST):
        """
        Kites away when any aggressive mob gets within <= min_safe_dist tiles.
        Picks an escape destination 5 tiles away that maximizes distance from all nearby enemies
        while keeping the primary target within casting range. Returns True if moving/retreating.
        """
        close_threats = [m for m in mobs if m.Distance <= min_safe_dist]
        if not close_threats:
            return False
    
        px, py = int(api.Player.X), int(api.Player.Y)
    
        # Calculate weighted repulsion vector away from all nearby threats
        repel_x = 0.0
        repel_y = 0.0
        for t in close_threats:
            dx = px - int(t.X)
            dy = py - int(t.Y)
            if dx == 0 and dy == 0:
                dx = 1
            weight = float((min_safe_dist + 2) - min(t.Distance, min_safe_dist))
            repel_x += dx * weight
            repel_y += dy * weight
    
        # Evaluate 8 candidate retreat directions (5 tiles out) and pick the safest tile
        directions = [
            (1, 0), (-1, 0), (0, 1), (0, -1),
            (1, 1), (1, -1), (-1, 1), (-1, -1)
        ]
        best_dest = None
        best_score = -999999.0
        step_out = 5
    
        for dir_x, dir_y in directions:
            cand_x = px + (dir_x * step_out)
            cand_y = py + (dir_y * step_out)
    
            # Minimum distance to any nearby threat from candidate tile
            min_threat_dist = min(Distance(cand_x, cand_y, int(t.X), int(t.Y)) for t in close_threats)
            # Alignment with repulsion vector
            align_score = (dir_x * repel_x) + (dir_y * repel_y)
            # Penalize if stuck in the exact same position
            stuck_penalty = -25.0 if stuckPosCounter >= 2 and (dir_x * repel_x > 0 and dir_y * repel_y > 0) else 0.0
    
            score = (min_threat_dist * 10.0) + align_score + stuck_penalty
            if score > best_score:
                best_score = score
                best_dest = (cand_x, cand_y)
    
        if best_dest:
            RunToTile(best_dest[0], best_dest[1])
            return True
    
        return False


def StepOneTileToward(target_x, target_y):
        """Takes a single directional step onto (target_x, target_y) when 1 tile away."""
        dx = target_x - api.Player.X
        dy = target_y - api.Player.Y
        if dx == 0 and dy == 0:
            return
    
        if dx > 0 and dy > 0: stepDir = "Southeast"
        elif dx > 0 and dy < 0: stepDir = "Northeast"
        elif dx < 0 and dy > 0: stepDir = "Southwest"
        elif dx < 0 and dy < 0: stepDir = "Northwest"
        elif dx > 0: stepDir = "East"
        elif dx < 0: stepDir = "West"
        elif dy > 0: stepDir = "South"
        else: stepDir = "North"
    
        if hasattr(API, "Walk"):
            api.Walk(stepDir)
        elif hasattr(API, "Run"):
            api.Run(stepDir)


def GetHomeBagWaypoint():
    """Resolve the home drop-off (bag) location from the '[...Bleu Castle]' rail.

    The old hardcoded home coordinate is gone. The single source of
    truth is now the [Tokuno - Bleu Castle] route in _Rail/ -- its FINAL waypoint
    is where you stand to unload. Returns (x, y, z) or None if not found."""
    base = os.path.dirname(os.path.abspath(__file__))          # .../_Utils
    rail_dir = os.path.join(os.path.dirname(base), "_Rail")     # .../_Rail
    if not os.path.isdir(rail_dir):
        return None
    for fname in sorted(os.listdir(rail_dir)):
        low = fname.lower()
        if not (low.startswith("rail_") and low.endswith(".txt")):
            continue
        try:
            with open(os.path.join(rail_dir, fname), "r", encoding="utf-8") as f:
                lines = f.readlines()
        except Exception:
            continue
        current_area = None
        blue_wps = []
        for raw in lines:
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("[") and line.endswith("]"):
                current_area = line[1:-1].strip()
                continue
            if current_area is None or "bleu castle" not in current_area.lower():
                continue
            up = line.upper()
            if up.startswith("BOX:") or up.startswith("AFTER:"):
                continue
            kw = line.split("#", 1)[0].strip().lower()
            if kw in ("home", "recall_home", "recall", "repeat", "loop", "unload", "deploy"):
                continue
            parts = [p2.strip() for p2 in line.split("#", 1)[0].replace(";", ",").split(",")]
            try:
                x, y = int(float(parts[0])), int(float(parts[1]))
                z = int(float(parts[2])) if len(parts) > 2 else 0
            except (ValueError, IndexError):
                continue
            blue_wps.append((x, y, z))
        if blue_wps:
            return blue_wps[-1]
    return None


def PathfindToHomeCoord(target_x=None, target_y=None, target_z=None, timeout_sec=25.0):
    """Pathfind onto the home drop-off (bag) location.

    By default the destination is resolved from the '[...Bleu Castle]' rail in
    _Rail/ (its final waypoint = where you unload). Pass explicit coords to override."""
    if target_x is None or target_y is None:
        wp = GetHomeBagWaypoint()
        if not wp:
            api.SysMsg("PathfindToHomeCoord: no '[...Bleu Castle]' rail found in _Rail/; cannot resolve home bag location.", 33)
            return False
        target_x, target_y, target_z = wp
    target_z = int(target_z or 0)
    global stuckPosCounter
    stuckPosCounter = 0
    api.SysMsg(f"Pathfinding to home drop-off ({target_x}, {target_y}, {target_z})...", 65)

    start_time = time.time()
    while not api.StopRequested and botActive and not api.Player.IsDead:
        if api.Player.X == target_x and api.Player.Y == target_y:
            api.SysMsg(f"Arrived at home drop-off ({api.Player.X}, {api.Player.Y}, {api.Player.Z}).", 65)
            return True
        if time.time() - start_time > timeout_sec:
            api.SysMsg(f"Timed out pathfinding to home drop-off ({target_x}, {target_y}, {target_z}).", 33)
            return False

        if Distance(api.Player.X, api.Player.Y, target_x, target_y) == 1:
            StepOneTileToward(target_x, target_y)
            api.Pause(0.35)
        else:
            RunToTile(target_x, target_y, target_z)
            api.Pause(0.2)

    return False


def WalkToMobile(mobile, max_dist=2, timeout_sec=8.0):
        """Moves within `max_dist` tiles of a mobile NPC."""
        if not mobile:
            return False
        start = time.time()
        while not api.StopRequested and botActive and not api.Player.IsDead:
            refreshed = FindObjectSafe(mobile.Serial) or mobile
            if getattr(refreshed, "Distance", 99) <= max_dist:
                return True
            if time.time() - start > timeout_sec:
                return False
            RunToTile(int(refreshed.X), int(refreshed.Y))
            api.Pause(0.3)
        return False


def IsBossPresent():
        mobs = api.GetAllMobiles() or []
        bossKeywords = ['champion', 'lord', 'dread', 'paragon', 'baracoon', 'rikktor', 'mephitis', 'neira', 'semidar', 'silkani']
        for m in mobs:
            if m.Serial == api.Player.Serial or m.Distance > 12: continue
            if any(keyword in (getattr(m, "Name", "") or "").lower() for keyword in bossKeywords): return True
        return False


def GetNormalizedNotoriety(mobile):
        """Normalizes TazUO api.Notoriety enum/int/string values (e.g. 'Notoriety.Murderer' -> 'murderer')."""
        raw = getattr(mobile, "Notoriety", None)
        if raw is None:
            return ""
        noto_enum = getattr(API, "Notoriety", None)
        if noto_enum is not None:
            if raw == getattr(noto_enum, "Innocent", -999): return "innocent"
            if raw == getattr(noto_enum, "Ally", -999): return "ally"
            if raw == getattr(noto_enum, "Attackable", -999) or raw == getattr(noto_enum, "Gray", -999): return "gray"
            if raw == getattr(noto_enum, "Criminal", -999): return "criminal"
            if raw == getattr(noto_enum, "Enemy", -999): return "enemy"
            if raw == getattr(noto_enum, "Murderer", -999): return "murderer"
            if raw == getattr(noto_enum, "Invulnerable", -999): return "invulnerable"
    
        s = str(raw).lower().strip()
        if "." in s:
            s = s.split(".")[-1].strip()
        return s


def GetAggressiveMobs():
        passiveAnimalBodyIDs = {
            0x00D9, 0x00C9, 0x00C8, 0x00E2, 0x00E4, 0x00CC, 0x00DC, 0x00D6, 0x00E1, 0x00D3,
            0x0006, 0x00D0, 0x00D1, 0x00D8, 0x00DF, 0x00EA, 0x00ED, 0x00CB, 0x00CD, 0x00CF,
            0x00D4, 0x00D7, 0x00DD, 0x00E7, 0x00E8, 0x00E9, 0x00EE, 0x0122, 0x0123, 0x0124
        }
        passiveAnimalNames = (
            'dog', 'cat', 'horse', 'pack horse', 'pack llama', 'llama', 'ostard', 'beetle',
            'bird', 'chicken', 'eagle', 'crane', 'turkey', 'penguin', 'parrot', 'crow', 'raven',
            'rabbit', 'jack rabbit', 'hind', 'great hart', 'deer', 'cow', 'bull', 'sheep',
            'goat', 'mountain goat', 'pig', 'boar', 'walrus', 'rat', 'sewer rat', 'mongbat',
            'gorilla', 'panther', 'cougar', 'black bear', 'brown bear', 'grizzly bear', 'timber wolf', 'grey wolf'
        )
        townNpcKeywords = (
            'healer', 'wandering healer', 'banker', 'minter', 'escort', 'town crier',
            'guard', 'provisioner', 'stablemaster', 'innkeeper', 'barkeep'
        )
        hostileNotorieties = ("4", "5", "6", "criminal", "enemy", "murderer", "red", "orange")
        grayNotorieties = ("3", "attackable", "gray", "grey")
        safeNotorieties = ("1", "2", "7", "innocent", "ally", "invulnerable", "blue", "green", "yellow")
    
        rawMobiles = api.GetAllMobiles() or []
        now = time.time()
        playerSerial = api.Player.Serial
        validMobiles = []
    
        for m in rawMobiles:
            if not m or m.Serial == playerSerial or m.Distance > 18 or m.IsDead:
                continue
            if m.Serial in tempIgnore and now < tempIgnore[m.Serial]:
                continue
    
            mobNameLower = (getattr(m, "Name", "") or "").lower().strip()
            mobTitleLower = (getattr(m, "Title", "") or "").lower().strip()
            fullIdentity = f"{mobNameLower} {mobTitleLower}".strip()
    
            if mobNameLower.startswith("tamed") or "a pet" in mobNameLower or "(tamed)" in mobNameLower:
                continue
    
            notorietyStr = GetNormalizedNotoriety(m)
    
            # Only ignore town NPCs if they are blue/green/yellow (never ignore hostile/gray monsters like "orcish mage")
            if notorietyStr in safeNotorieties and any(npc in fullIdentity for npc in townNpcKeywords):
                continue
    
            combatantSerial = getattr(m, "Combatant", 0) or getattr(m, "Target", 0) or 0
            isAttackingPlayer = (combatantSerial == playerSerial)
            isAggressiveState = isAttackingPlayer or bool(getattr(m, "InWarMode", False) or getattr(m, "WarMode", False))
    
            if isAttackingPlayer or notorietyStr in hostileNotorieties:
                validMobiles.append(m)
            elif notorietyStr in grayNotorieties:
                isPassiveAnimal = (
                    getattr(m, "Graphic", -1) in passiveAnimalBodyIDs or
                    mobNameLower in passiveAnimalNames or
                    any(mobNameLower == f"a {a}" or mobNameLower == f"an {a}" for a in passiveAnimalNames)
                )
                if isPassiveAnimal and not isAttackingPlayer:
                    continue
                if isAggressiveState or not isPassiveAnimal:
                    validMobiles.append(m)
    
        validMobiles.sort(key=lambda m: m.Distance)
        return validMobiles


def IsTargetFullHealth(target):
        if not target:
            return False
        hits = getattr(target, "Hits", None)
        hits_max = getattr(target, "HitsMax", None)
        if hits is not None and hits_max is not None and hits_max > 0:
            return hits >= hits_max
        return False


def TryHonorFullHealthTarget(target):
        """Honors the target via Legion api.Virtue('Honor') before attacking if the target is at full health."""
        if not target or getattr(target, "IsDead", False):
            return False
        if target.Distance > 12:
            return False
    
        now = time.time()
        if target.Serial in honoredTargets and now < honoredTargets[target.Serial]:
            return False
    
        if not IsTargetFullHealth(target):
            return False
    
        if not CheckTimer('honorVirtueTimer'):
            return False
    
        api.CancelTarget()
        api.Virtue("Honor")
    
        if api.WaitForTarget(timeout=1.5):
            api.Target(target.Serial)
            honoredTargets[target.Serial] = now + 60.0
            SetTimer('honorVirtueTimer', 5.0)
            api.Pause(0.2)
            return True
    
        # Prevent rapid re-attempts on targets that cannot be honored
        honoredTargets[target.Serial] = now + 15.0
        SetTimer('honorVirtueTimer', 2.0)
        return False


def HandleHealing():
        if GetSkill('Healing') < 30.0:
            return False
    
        hits_max = getattr(api.Player, "HitsMax", 100)
        if api.Player.Hits < hits_max and CheckTimer('bandageTimer'):
            if hasattr(API, "BandageSelf"):
                api.BandageSelf()
                SetTimer('bandageTimer', bandageCooldownSec)
                return True
    
            bp = api.Backpack if getattr(API, "Backpack", None) else GetBackpack()
            bandage = api.FindType(bandageItemID, bp)
            if bandage:
                bandage_serial = bandage.Serial if hasattr(bandage, "Serial") else bandage
                api.CancelTarget()
                api.UseObject(bandage_serial)
                if api.WaitForTarget(timeout=1.5):
                    api.TargetSelf()
                    SetTimer('bandageTimer', bandageCooldownSec)
                    return True
        return False


def GetPetBodyguard():
    """
    Return the closest friendly 'Hiryu' bodyguard pet (ApiMobile), or None.
    Uses the friend filter so a wild Lesser Hiryu enemy is never mistaken for the tamed pet.
    """
    try:
        mobiles = API.GetAllMobiles(isFriend=True, distance=15) or []
    except Exception:
        return None
    candidates = [m for m in mobiles if "hiryu" in str(getattr(m, "Name", "")).lower()]
    if not candidates:
        return None
    return min(candidates, key=lambda m: getattr(m, "Distance", 99))

def HandlePetHealing():
    """
    Tends the Hiryu bodyguard pet (Knight / Miner / Lumberjack) with pure-Chivalry
    spells. These melee roles have no Magery, so there is no Greater Heal / Cure
    fallback:
      - If poisoned -> Cleanse by Fire (Chivalry).
      - If HP below petHealThresholdPct -> Close Wounds (Chivalry).
    Returns True if a spell was cast this tick (caller should let the cast finish).
    """
    pet = GetPetBodyguard()
    if not pet:
        return False

    hits_max = getattr(pet, "HitsMax", 0) or 0
    hits = getattr(pet, "Hits", 0) or 0
    mana = getattr(API.Player, "Mana", 0)
    chivalry = GetSkill('Chivalry')

    # 1. Poison is urgent: cleanse it first (Chivalry).
    if getattr(pet, "IsPoisoned", False) and CheckTimer('petCureTimer'):
        if chivalry >= 35.0 and mana >= 10:
            API.CancelTarget()
            API.CastSpell('Cleanse by Fire')
            if API.WaitForTarget(timeout=2.0):
                API.Target(pet.Serial)
            SetTimer('petCureTimer', petCureCooldownSec)
            return True

    # 2. Low HP: Close Wounds (Chivalry). No Magery fallback for these roles.
    if hits_max and hits < (hits_max * petHealThresholdPct) and CheckTimer('petHealTimer'):
        if chivalry >= 35.0 and mana >= 10:
            API.CancelTarget()
            API.CastSpell('Close Wounds')
            if API.WaitForTarget(timeout=2.0):
                API.Target(pet.Serial)
            SetTimer('petHealTimer', petHealCooldownSec)
            return True

    return False

def HandleSpellsAndAbilities(target):
        chivalrySkillValue = GetSkill('Chivalry')
        bushidoSkillObj = api.GetSkill('Bushido')
        bushidoSkill = bushidoSkillObj.Value if bushidoSkillObj else 0.0
        bushidoNeedsGain = (
            bushidoSkillObj is not None and
            str(getattr(bushidoSkillObj, "Lock", "up")).lower() in ("up", "0") and
            bushidoSkill < getattr(bushidoSkillObj, "Cap", 100.0)
        )
    
        if chivalrySkillValue >= 30.0:
            if 30.0 <= chivalrySkillValue <= 60.0:
                if CheckTimer('chivConsecrateTimer') and api.Player.Mana >= 15:
                    api.CastSpell('Consecrate Weapon')
                    SetTimer('chivConsecrateTimer', 9.0)
                    api.Pause(0.15)
            elif 60.0 < chivalrySkillValue < 75.0:
                if CheckTimer('chivEnemyOfOneTimer') and api.Player.Mana >= 20:
                    api.CastSpell('Enemy of One')
                    SetTimer('chivEnemyOfOneTimer', 120.0)
                    api.Pause(0.15)
    
        if bushidoSkill >= 30.0:
            if target.Distance <= 1:
                hits_max = getattr(api.Player, "HitsMax", 100)
                if api.Player.Hits < (hits_max * 0.70) and api.Player.Mana >= 10 and CheckTimer('bushidoSpellTimer'):
                    api.CastSpell('Confidence')
                    SetTimer('bushidoSpellTimer', bushidoSpellCooldownSec)
                    api.Pause(0.15)
                elif bushidoNeedsGain and bushidoSkill >= 85.0 and api.Player.Mana >= 10:
                    nearbyCount = sum(1 for m in GetAggressiveMobs() if m.Distance <= 2)
                    if nearbyCount >= 2 and CheckTimer('bushidoMSTimer'):
                        api.CastSpell('Momentum Strike')
                        SetTimer('bushidoMSTimer', 2.5)
                    elif CheckTimer('bushidoEvasionTimer'):
                        api.CastSpell('Evasion')
                        SetTimer('bushidoEvasionTimer', 21.0)
                        api.Pause(0.15)
                    elif CheckTimer('bushidoLSTimer'):
                        api.CastSpell('Lightning Strike')
                        SetTimer('bushidoLSTimer', 2.5)
                elif bushidoSkill >= 50.0 and api.Player.Mana >= 10 and CheckTimer('bushidoLSTimer'):
                    api.CastSpell('Lightning Strike')
                    SetTimer('bushidoLSTimer', 2.5)
                elif api.Player.Mana >= 5 and CheckTimer('bushidoSpellTimer'):
                    api.CastSpell('Counter Attack')
                    SetTimer('bushidoSpellTimer', bushidoSpellCooldownSec)
                    api.Pause(0.15)


def NoteTarget(serial, x, y):
    """Record the current combat target so IsWaitingForLoot can hold near its corpse after it dies.

    Combat roles call this each loop while engaging a target. When that target later dies,
    IsWaitingForLoot starts the lootWaitTimer and holds position for autoloot to finish.
    """
    global lastTargetSerial, lastTargetPos
    if serial:
        lastTargetSerial = serial
        lastTargetPos = (x, y)


def FieldCutHides(check_interval=3.0):
        """Continuously cut hides autoloooted into the backpack while in the field (all of them),
        reducing weight. The resulting leather stays in the pack and is offloaded to LEATHER_BAG
        only when the character arrives home. Throttled to at most once per check_interval seconds
        so it can be called from the main loop every tick. Called for every role."""
        if not CheckTimer('fieldCutCheck'):          # timer still counting -> skip this tick
            return
        SetTimer('fieldCutCheck', check_interval)

        bp = GetBackpack()
        if not bp:
            return

        h_by_id = {h: CountTypeInContainer(h, bp) for h in hideItemIDs}
        hides = sum(h_by_id.values())
        if hides > 0:
            scissors = FindScissors(bp)
            if not scissors:
                if CheckTimer('cutNoScissorsWarn'):  # expired -> time to warn again
                    SetTimer('cutNoScissorsWarn', 60.0)
                    api.SysMsg(f"Cut Leather: {hides} hide(s) in pack but NO scissors on you - keep a pair in your backpack to auto-cut in the field.", 33)
            else:
                CutHidesToLeather(max_cuts=200, store=False)   # cut every hide in the pack (leather offloaded at home)

def IsWaitingForLoot(mobs):
        """Detects if our previous target just died and holds near the corpse for autoloot."""
        global lastTargetSerial, lastTargetPos

        FieldCutHides()   # continuously cut autoloooted hides in the pack (throttled internally)
    
        if lastTargetSerial != 0:
            prevMob = FindObjectSafe(lastTargetSerial) or next((m for m in (api.GetAllMobiles() or []) if m.Serial == lastTargetSerial), None)
            if prevMob is None or getattr(prevMob, "IsDead", False):
                SetTimer('lootWaitTimer', lootDelaySec)
                lastTargetSerial = 0
            else:
                lastTargetPos = (prevMob.X, prevMob.Y)
    
        if not CheckTimer('lootWaitTimer'):
            adjacentAttacker = next((m for m in mobs if m.Distance <= 1), None)
            if not adjacentAttacker:
                if lastTargetPos and Distance(api.Player.X, api.Player.Y, lastTargetPos[0], lastTargetPos[1]) > 2:
                    RunToTile(lastTargetPos[0], lastTargetPos[1])
                return True



        return False


def TryBardDebuffTarget(target):
        """Applies Discordance or Peacemaking for Discord Mage before/during combat."""
        if not target or target.Distance > 10:
            return False
    
        now = time.time()
        if target.Serial in discordedTargets and now < discordedTargets[target.Serial]:
            return False
        if not CheckTimer('bardDebuffTimer'):
            return False
    
        disc_skill = GetSkill('Discordance')
        peace_skill = GetSkill('Peacemaking')
        if disc_skill < 50.0 and peace_skill < 50.0:
            return False
    
        bp = GetBackpack()
        instrument = None
        for inst_id in instruments:
            found = api.FindType(inst_id, bp)
            if found:
                instrument = found
                break
    
        if not instrument:
            return False
    
        skill_to_use = 'Discordance' if disc_skill >= peace_skill else 'Peacemaking'
        if hasattr(API, "UseSkill"):
            api.CancelTarget()
            api.UseSkill(skill_to_use)
            if api.WaitForTarget(timeout=1.5):
                if api.InJournal("What instrument shall you play"):
                    api.ClearJournal()
                    api.Target(instrument.Serial)
                    if api.WaitForTarget(timeout=1.5):
                        api.Target(target.Serial)
                else:
                    api.Target(target.Serial)
            discordedTargets[target.Serial] = now + 20.0
            SetTimer('bardDebuffTimer', 6.0)
            api.Pause(0.25)
            return True
        return False


def FindNearbyForge():
        """Finds the configured forgeSerial or locates the closest forge within 3 tiles using UInt32-safe calls."""
        if forgeSerial:
            forge = FindObjectSafe(forgeSerial)
            if forge:
                return forge
    
        if hasattr(API, "GetItemsOnGround"):
            try:
                for item in (api.GetItemsOnGround(3) or []):
                    if getattr(item, "Graphic", 0) in forgeGraphicIDs:
                        return item
            except Exception:
                pass
    
        if hasattr(API, "FindTypeAll"):
            for g in forgeGraphicIDs:
                for world_container in (0, 0xFFFFFFFF):
                    try:
                        for item in (api.FindTypeAll(g, world_container) or []):
                            if getattr(item, "Distance", 99) <= 3:
                                return item
                    except Exception:
                        pass
    
        return None


def EnsurePenStock():
        EnsureTinkeredItemStock(
            penItemID,
            penSupplyBagSerial,
            scribePenGumpButton,
            PEN_STOCK_TARGET,
            2,
            "Scribe's Pen"
        )


def EnsureTongsStock():
        EnsureTinkeredItemStock(
            tongsItemID,
            smithHammerBagSerial,
            tongsGumpButton,
            TONGS_STOCK_TARGET,
            1,
            "Tongs",
            retain_in_backpack=1,
            category_button=tongsCategoryButton
        )


def EnsureSewingKitStock():
        EnsureTinkeredItemStock(
            sewingKitItemID,
            sewingKitBagSerial,
            sewingKitGumpButton,
            SEWING_KIT_STOCK_TARGET,
            2,
            "Sewing Kit",
            retain_in_backpack=1
        )


def EnsureFletchingToolStock():
        EnsureTinkeredItemStock(
            fletchingToolItemID,
            fletchingToolBagSerial,
            fletchingToolGumpButton,
            FLETCHING_TOOL_STOCK_TARGET,
            3,
            "Fletcher's Tool"
        )


def EnsureDrawKnifeStock():
        EnsureTinkeredItemStock(
            drawKnifeItemID,
            carpentryToolBagSerial,
            drawKnifeGumpButton,
            DRAW_KNIFE_STOCK_TARGET,
            2,
            "Draw Knife"
        )
    


# ============================================================================
# SMELTING & ORE HANDLING
# ============================================================================

oreItemIDs = [0x19B7, 0x19B8, 0x19B9, 0x19BA]
ORE_INGOT_YIELD = {
    0x19B7: 0.5,   # Copper
    0x19BA: 0.5,   # Gold
    0x19B8: 0.5,   # Silver
    0x19B9: 2.0    # Iron
}


def FindSmeltableOreInContainer(container_serial):
    """Returns the first ore stack in container_serial with enough units to smelt (1 for 0x19B9, 2+ for others)."""
    for oreId in oreItemIDs:
        min_needed = 1 if oreId == 0x19B9 else 2
        if hasattr(API, "FindTypeAll"):
            ores = API.FindTypeAll(oreId, container_serial) or []
            for o in ores:
                if (getattr(o, "Amount", 1) or 1) >= min_needed:
                    return o
        else:
            ore = API.FindType(oreId, container_serial)
            if ore and (getattr(ore, "Amount", 1) or 1) >= min_needed:
                return ore
    return None


def CombineOreStacksInContainer(container_serial):
    """Combines separate ore stacks of identical (Graphic, Hue) inside container_serial so 1-unit piles merge."""
    for oreId in oreItemIDs:
        if hasattr(API, "FindTypeAll"):
            ores = API.FindTypeAll(oreId, container_serial) or []
        else:
            ores = []
        if len(ores) <= 1:
            continue

        by_hue = {}
        for o in ores:
            by_hue.setdefault(GetItemHue(o), []).append(o)

        for hue, group in by_hue.items():
            if len(group) <= 1:
                continue
            target_stack = group[0]
            for extra_stack in group[1:]:
                if API.StopRequested or not botActive:
                    return
                API.MoveItem(extra_stack.Serial, target_stack.Serial, 0)
                API.Pause(0.85)


def DepositIngotsIfNeeded(bp, force=False):
    """Deposits ingots from backpack into CRAFTING_RESOURCES_BAG if forced or backpack weight exceeds 75%."""
    if CountTypeInContainer(ingotItemID, bp) <= 0:
        return True
    curWeight = getattr(API.Player, "Weight", 0) or 0
    maxWeight = getattr(API.Player, "WeightMax", getattr(API.Player, "MaxWeight", 400)) or 400
    if not force and curWeight < (maxWeight * 0.75):
        return True
    API.UseObject(CRAFTING_RESOURCES_BAG)
    API.Pause(0.6)
    return MoveAllTypeFromBackpackToContainer(ingotItemID, bp, CRAFTING_RESOURCES_BAG, "Ingot")


def SplitOreChunkInsideBag(ore_stack, chunk_amount, container_serial):
    """
    Splits `chunk_amount` units off `ore_stack` and places the split stack back inside `container_serial`
    (without moving any ore into the player's backpack). Returns the newly separated ore item object.
    """
    graphic = getattr(ore_stack, "Graphic", 0x19B9)
    hue = GetItemHue(ore_stack)
    before_serials = set()
    if hasattr(API, "FindTypeAll"):
        for o in (API.FindTypeAll(graphic, container_serial) or []):
            before_serials.add(o.Serial)

    API.MoveItem(ore_stack.Serial, container_serial, chunk_amount)
    API.Pause(0.95)

    if hasattr(API, "FindTypeAll"):
        for o in (API.FindTypeAll(graphic, container_serial) or []):
            if o.Serial not in before_serials and GetItemHue(o) == hue:
                return o
        for o in (API.FindTypeAll(graphic, container_serial) or []):
            if GetItemHue(o) == hue and (getattr(o, "Amount", 0) or 0) == chunk_amount:
                return o
    return None


def SmeltOreFromOreBag():
    """
    Smelts ore directly inside oreBagSerial without moving ore into the backpack.
    If an ore pile is too large for the resulting ingots to fit safely in the
    Blacksmith's backpack, separates a large ingot-safe chunk inside oreBagSerial and smelts that chunk.
    """
    bp = GetBackpack()
    API.UseObject(oreBagSerial)
    API.Pause(0.8)

    CombineOreStacksInContainer(oreBagSerial)

    if not FindSmeltableOreInContainer(oreBagSerial):
        return

    forge = FindNearbyForge()
    if not forge:
        API.SysMsg("Blacksmith ERROR: No forge found within 3 tiles to smelt ore!", 33)
        return

    API.UseObject(CRAFTING_RESOURCES_BAG)
    API.Pause(0.8)
    API.SysMsg("Blacksmith: Smelting ore directly from ore bag...", 65)

    smelt_guard = 0
    while not API.StopRequested and botActive and not API.Player.IsDead and smelt_guard < 150:
        API.UseObject(oreBagSerial)
        API.Pause(0.5)

        oreStack = FindSmeltableOreInContainer(oreBagSerial)
        if not oreStack:
            break

        if not DepositIngotsIfNeeded(bp, force=False):
            break

        oreGraphic = getattr(oreStack, "Graphic", 0x19B9)
        minUnitsRequired = 1 if oreGraphic == 0x19B9 else 2
        stackAmount = getattr(oreStack, "Amount", 1) or 1
        ingotsPerUnit = ORE_INGOT_YIELD.get(oreGraphic, 2.0)
        ingotWeightPerOreUnit = ingotsPerUnit * 0.1

        curWeight = getattr(API.Player, "Weight", 0) or 0
        maxWeight = getattr(API.Player, "WeightMax", getattr(API.Player, "MaxWeight", 400)) or 400
        safeAvailableWeight = max(0.0, (maxWeight - 10) - curWeight)
        expectedIngotWeight = stackAmount * ingotWeightPerOreUnit

        targetOreToSmelt = oreStack

        if expectedIngotWeight > safeAvailableWeight:
            if not DepositIngotsIfNeeded(bp, force=True):
                break
            curWeight = getattr(API.Player, "Weight", 0) or 0
            safeAvailableWeight = max(0.0, (maxWeight - 10) - curWeight)

            if (stackAmount * ingotWeightPerOreUnit) > safeAvailableWeight:
                maxSafeUnits = int(safeAvailableWeight // ingotWeightPerOreUnit)
                if maxSafeUnits < minUnitsRequired:
                    API.SysMsg("Blacksmith WARNING: Backpack too full to hold resulting ingots safely!", 33)
                    break

                if stackAmount - maxSafeUnits == 1 and (maxSafeUnits - 1) >= minUnitsRequired:
                    maxSafeUnits -= 1

                splitChunk = SplitOreChunkInsideBag(oreStack, maxSafeUnits, oreBagSerial)
                if not splitChunk:
                    API.SysMsg("Blacksmith WARNING: Failed to split ore chunk inside ore bag.", 33)
                    break
                targetOreToSmelt = splitChunk

        smelt_guard += 1
        API.ClearJournal()
        API.CancelTarget()
        API.UseObject(targetOreToSmelt.Serial)
        if API.WaitForTarget(timeout=2.0):
            API.Target(forge.Serial)
        API.Pause(1.1)

        if API.InJournal("not enough of metal-bearing ore"):
            API.ClearJournal()
            CombineOreStacksInContainer(oreBagSerial)
            if not FindSmeltableOreInContainer(oreBagSerial):
                break

        DepositIngotsIfNeeded(bp, force=False)

    CombineOreStacksInContainer(oreBagSerial)
    DepositIngotsIfNeeded(bp, force=True)
    API.SysMsg("Blacksmith: Finished smelting ore batch.", 65)


# ============================================================================
# TINKERING & TOOL RESTOCKING
# ============================================================================


def FindPlainIngots(container_serial):
    """Finds a stack of Plain Iron Ingots (hue 0x0000) inside container_serial."""
    if hasattr(API, "FindTypeAll"):
        items = API.FindTypeAll(ingotItemID, container_serial) or []
        for it in items:
            if GetItemHue(it) == ingotColor:
                return it
    else:
        item = API.FindType(ingotItemID, container_serial)
        if item and GetItemHue(item) == ingotColor:
            return item
    return None


def PullPlainIngotsToBackpack(bp, amount=50):
    """Opens the Crafting Resources Bag, locates plain iron ingots, and moves a stack to backpack."""
    API.UseObject(CRAFTING_RESOURCES_BAG)
    API.Pause(0.8)
    sourceIngots = FindPlainIngots(CRAFTING_RESOURCES_BAG)
    if not sourceIngots:
        return False
    pull_amt = min(amount, getattr(sourceIngots, "Amount", amount) or amount)
    API.MoveItem(sourceIngots.Serial, bp, pull_amt)
    API.Pause(0.8)
    return True


def EnsureTinkerToolStock():
    """Ensures at least 10 Tinker Tools are in the tinker tool bag; crafts more if needed."""
    if GetSkill('Tinkering') < 30.0:
        return
    bp = GetBackpack()
    API.UseObject(tinkerToolBagSerial)
    API.Pause(0.8)

    currentToolCount = CountTypeInContainer(tinkerToolItemID, tinkerToolBagSerial)
    if currentToolCount >= 10:
        return

    API.SysMsg(f"Tinker: Auto-crafting Tinker Tools ({currentToolCount}/10)...", 65)

    fail_streak = 0
    max_fails = 3

    while not API.StopRequested and currentToolCount < 10 and botActive and not API.Player.IsDead:
        backpackTools = CountTypeInContainer(tinkerToolItemID, bp)
        if backpackTools < 1:
            if API.HasGump(tinkeringGumpID):
                API.CloseGump(tinkeringGumpID)
                API.Pause(0.3)

            spareTool = API.FindType(tinkerToolItemID, tinkerToolBagSerial)
            if spareTool:
                API.MoveItem(spareTool.Serial, bp, 1)
                API.Pause(0.8)
            else:
                API.SysMsg("Tinker ERROR: Out of Tinker Tools entirely!", 33)
                break

        backpackIngots = CountTypeInContainer(ingotItemID, bp, ingotColor)
        if backpackIngots < 4:
            if API.HasGump(tinkeringGumpID):
                API.CloseGump(tinkeringGumpID)
                API.Pause(0.3)
            if not PullPlainIngotsToBackpack(bp, 50):
                API.SysMsg("Tinker ERROR: Out of Plain Iron Ingots (0x0000) in Crafting Resources Bag!", 33)
                break

        if not API.HasGump(tinkeringGumpID):
            tinkerTool = API.FindType(tinkerToolItemID, bp)
            if tinkerTool:
                API.CancelTarget()
                API.UseObject(tinkerTool.Serial)
                API.WaitForGump(tinkeringGumpID, 3.0)

        # Track count before to detect failure
        countBefore = CountTypeInContainer(tinkerToolItemID, tinkerToolBagSerial) + backpackTools
        if API.HasGump(tinkeringGumpID):
            API.ReplyGump(tinkerToolGumpButton, tinkeringGumpID)
            API.Pause(2.2)

        if hasattr(API, "FindTypeAll"):
            tools = API.FindTypeAll(tinkerToolItemID, bp) or []
            for idx in range(1, len(tools)):
                API.MoveItem(tools[idx].Serial, tinkerToolBagSerial, 1)
                API.Pause(0.6)

        currentToolCount = CountTypeInContainer(tinkerToolItemID, tinkerToolBagSerial)
        totalNow = currentToolCount + CountTypeInContainer(tinkerToolItemID, bp)
        if totalNow <= countBefore:
            fail_streak += 1
            API.SysMsg(f"Tinker: Tool craft failed (attempt {fail_streak}/{max_fails})", 33)
            if fail_streak >= max_fails:
                API.SysMsg("Tinker ERROR: Tinker Tool crafting stuck — giving up this cycle.", 33)
                break
            API.Pause(1.0)
            PullPlainIngotsToBackpack(bp, 50)
        else:
            fail_streak = 0
        API.SysMsg(f"Tinker: Tool bag stock: {currentToolCount}/10", 65)

    if API.HasGump(tinkeringGumpID):
        API.CloseGump(tinkeringGumpID)


def EnsureTinkeredItemStock(item_id, target_bag_serial, gump_button, target_count, ingots_per_craft, label, retain_in_backpack=0, category_button=None):
    """
    Generic restocking: ensures `target_count` of `item_id` are in `target_bag_serial`.
    Crafts more using the Tinkering gump if stock is low.
    """
    if GetSkill('Tinkering') < 30.0:
        return

    bp = GetBackpack()
    API.UseObject(target_bag_serial)
    API.Pause(0.8)

    currentCount = CountTypeInContainer(item_id, target_bag_serial)
    if currentCount >= target_count:
        return

    API.SysMsg(f"Tinker: Auto-crafting {label} ({currentCount}/{target_count})...", 65)

    fail_streak = 0
    max_fails = 3

    while not API.StopRequested and currentCount < target_count and botActive and not API.Player.IsDead:
        # Ensure we have a tinker tool in backpack
        if CountTypeInContainer(tinkerToolItemID, bp) < 1:
            if API.HasGump(tinkeringGumpID):
                API.CloseGump(tinkeringGumpID)
                API.Pause(0.3)
            spareTool = API.FindType(tinkerToolItemID, tinkerToolBagSerial)
            if spareTool:
                API.MoveItem(spareTool.Serial, bp, 1)
                API.Pause(0.8)
            else:
                API.SysMsg(f"Tinker ERROR: Out of Tinker Tools for {label}!", 33)
                break

        # Ensure we have enough plain ingots
        needed = (target_count - currentCount) * ingots_per_craft + 1
        backpackIngots = CountTypeInContainer(ingotItemID, bp, ingotColor)
        if backpackIngots < needed:
            if API.HasGump(tinkeringGumpID):
                API.CloseGump(tinkeringGumpID)
                API.Pause(0.3)
            if not PullPlainIngotsToBackpack(bp, 50):
                API.SysMsg(f"Tinker ERROR: Out of Plain Iron Ingots for {label}!", 33)
                break

        # Open gump if not already open
        if not API.HasGump(tinkeringGumpID):
            tinkerTool = API.FindType(tinkerToolItemID, bp)
            if tinkerTool:
                API.CancelTarget()
                API.UseObject(tinkerTool.Serial)
                API.WaitForGump(tinkeringGumpID, 3.0)

        # Craft one item — track count before to detect failure
        countBefore = CountTypeInContainer(item_id, target_bag_serial) + CountTypeInContainer(item_id, bp)
        if API.HasGump(tinkeringGumpID):
            if category_button is not None:
                # Two-step: click category first, wait for sub-menu, then click item
                API.ReplyGump(category_button, tinkeringGumpID)
                while not API.HasGump(tinkeringGumpID):
                    API.Pause(0.1)
                API.Pause(3.0)
            API.ReplyGump(gump_button, tinkeringGumpID)
            API.Pause(2.2)

        # Move crafted items from backpack to target bag (keep retain_in_backpack in bp)
        if hasattr(API, "FindTypeAll"):
            items = API.FindTypeAll(item_id, bp) or []
            for idx in range(retain_in_backpack, len(items)):
                API.MoveItem(items[idx].Serial, target_bag_serial, 1)
                API.Pause(0.6)

        # Recount and detect failure
        currentCount = CountTypeInContainer(item_id, target_bag_serial)
        totalNow = currentCount + CountTypeInContainer(item_id, bp)
        if totalNow <= countBefore:
            fail_streak += 1
            API.SysMsg(f"Tinker: {label} craft failed (attempt {fail_streak}/{max_fails})", 33)
            if fail_streak >= max_fails:
                API.SysMsg(f"Tinker ERROR: {label} crafting stuck — giving up this cycle.", 33)
                break
            # Back off and try pulling more ingots before retrying
            API.Pause(1.0)
            PullPlainIngotsToBackpack(bp, 50)
        else:
            fail_streak = 0
        API.SysMsg(f"Tinker: {label} stock: {currentCount}/{target_count}", 65)

    if API.HasGump(tinkeringGumpID):
        API.CloseGump(tinkeringGumpID)


def EnsurePickaxeStock():
    """Ensures pickaxe supply bag is stocked."""
    EnsureTinkeredItemStock(
        pickaxeItemID,
        pickaxeSupplyBagSerial,
        pickaxeGumpButton,
        PICKAXE_STOCK_TARGET,
        4,
        "Pickaxe"
    )



def FindNearbyTrashBarrel():
        """Finds the configured trashBarrelSerial or auto-detects a nearby Trash Barrel (0x0E77) within 3 tiles."""
        if trashBarrelSerial:
            barrel = FindObjectSafe(trashBarrelSerial)
            if barrel:
                return barrel
    
        if hasattr(API, "GetItemsOnGround"):
            try:
                for item in (api.GetItemsOnGround(3) or []):
                    if getattr(item, "Graphic", 0) == trashBarrelGraphicID:
                        return item
            except Exception:
                pass
    
        if hasattr(API, "FindTypeAll"):
            for world_container in (0, 0xFFFFFFFF):
                try:
                    for item in (api.FindTypeAll(trashBarrelGraphicID, world_container) or []):
                        if getattr(item, "Distance", 99) <= 3:
                            return item
                except Exception:
                    pass
    
        return None


def DisposeNonExceptionalItem(item, profession):
        """Trashes a non-exceptional crafted item in the Trash Barrel (or dropChestSerial fallback)."""
        if not item:
            return
        CloseCraftingGump()
    
        # For cloth Tailor items, cutting with scissors recycles cloth immediately
        bp = GetBackpack()
        scissors = FindScissors(bp)
        if profession == "tailor" and scissors:
            api.CancelTarget()
            api.UseObject(scissors.Serial)
            if api.WaitForTarget(timeout=1.5):
                api.Target(item.Serial)
                api.Pause(0.65)
                if not FindObjectSafe(item.Serial):
                    return
    
        barrel = FindNearbyTrashBarrel()
        dest_serial = barrel.Serial if barrel else dropChestSerial
        if dest_serial:
            api.MoveItem(item.Serial, dest_serial, 0)
            api.Pause(0.75)


def FindAllRunebooksInBackpack():
        """Finds all runebooks (0x22C5) in the backpack (and 1 level of sub-bags)."""
        bp = GetBackpack()
        all_items = GetAllContainerItems(bp)
        found_books = []
    
        for it in all_items:
            g = getattr(it, "Graphic", getattr(it, "ItemID", 0))
            if g == runebookItemID:
                found_books.append(it)
            elif g in (0x0E75, 0x0E76, 0x0E79, 0x09B0):  # Backpack, Bag, Pouch
                sub_items = GetAllContainerItems(it.Serial)
                for sub in sub_items:
                    if getattr(sub, "Graphic", getattr(sub, "ItemID", 0)) == runebookItemID:
                        found_books.append(sub)
    
        return found_books


def GetRunebookByName(namePrefix):
        for book in FindAllRunebooksInBackpack():
            if namePrefix.lower() in GetItemFullText(book).lower():
                return book
        return None


def GetHomeRunebook():
        """Finds the HOME runebook.

        The home book is named 'Bleu' and its first rune is 'Castle' (home).
        The old book was named 'Bleu Bases'; that name has been phased out, so we
        now match on 'bleu'. We prefer an exact base-name match on 'bleu' so a
        stray 'Bleu Bases' / other 'Bleu ...' book can't be picked by accident,
        then fall back to a plain substring match.
        """
        books = FindAllRunebooksInBackpack()
        # Pass 1: exact base-name match on 'bleu' (most precise).
        for book in books:
            full_text = GetItemFullText(book)
            if not full_text:
                continue
            name_line = full_text.replace("\r", " ").split("\n")[0].strip().lower()
            if name_line == "bleu":
                return book
        # Pass 2: substring match on 'bleu' (catches 'Bleu Bases', 'Bleu Castle', etc.).
        for book in books:
            if "bleu" in GetItemFullText(book).lower():
                return book
        return None


def GetHuntingRunebooks(debug=False):
        """Finds all runebooks named 'Hunting ...' in the backpack (inactive until ENABLE_HUNTING_RUNEBOOK_RECALL = True)."""
        raw_books = FindAllRunebooksInBackpack()
        books = []
    
        for book in raw_books:
            full_text = GetItemFullText(book)
            match = re.search(r'hunting\s*([a-z0-9_-]*)', full_text, re.IGNORECASE)
            if match:
                tag = match.group(1).strip()
                sort_key = int(tag) if tag.isdigit() else tag.lower()
                books.append((sort_key, full_text, book))
    
        books.sort(key=lambda x: str(x[0]))
        return [b[2] for b in books]


def RecallHomeUsingBook():
        """Recalls home using the 'Bleu' runebook (first rune = 'Castle' = home).
        Magery Recall preferred, Chivalry Sacred Journey fallback."""
        homeBook = GetHomeRunebook()
        if not homeBook:
            EnsureBackpackOpened()
            homeBook = GetHomeRunebook()
    
        if not homeBook:
            api.SysMsg('ERROR: Home runebook ("Bleu") not found in backpack!', 33)
            return False
    
        useMagery = (GetSkill('Magery') >= 40.0)
        requiredMana = 11 if useMagery else 15
        if api.Player.Mana < requiredMana:
            api.SysMsg(f"Waiting for Mana ({api.Player.Mana}/{requiredMana}) to Recall home...", 48)
            while not api.StopRequested and api.Player.Mana < requiredMana and botActive and not api.Player.IsDead:
                if len(GetAggressiveMobs()) > 0:
                    # In the modular layout, `characterRole` and the combat handlers live on the
                    # role instance (bound in Automation.main), not in Utils' globals. Resolve them
                    # defensively so an unbound name degrades to "just wait for mana" instead of
                    # raising NameError while we stand at home full of gold.
                    _role = globals().get("characterRole", "")
                    if _role == "Miner":
                        _handler = globals().get("HandleMinerDefense")
                    elif _role in ("Discord Mage", "Mage"):
                        _handler = globals().get("HandleMageCombat")
                    else:
                        _handler = globals().get("HandleWeaponCombat")
                    if callable(_handler):
                        _handler()
                api.Pause(0.5)
    
        api.CancelTarget()
        api.UseObject(homeBook.Serial)
        if api.WaitForGump(0x554B87F3, 5.0):
            api.ReplyGump(5 if useMagery else 7, 0x554B87F3)
        api.Pause(4.0)
        return True



def RecallToSpot(instance, globalIndex, requiredMana=11):
        """Recalls to a mining rune in a 'Mining xx' runebook."""
        instance.saved_mining_spot = None
        
        miningBooks = instance.GetMiningRunebooks(debug=False)
        if not miningBooks:
                EnsureBackpackOpened()
                miningBooks = instance.GetMiningRunebooks(debug=True)
        
        if not miningBooks:
                api.SysMsg('Miner ERROR: No "Mining xx" runebooks found in backpack!', 33)
                api.Pause(3.0)
                return
        
        bookIndex = (globalIndex - 1) // 16
        runeIndexInBook = ((globalIndex - 1) % 16) + 1
        if bookIndex >= len(miningBooks):
                bookIndex = 0
        
        targetBook = miningBooks[bookIndex]
        bookText = GetItemFullText(targetBook)
        bookMatch = re.search(r'(mining\s*\d+)', bookText, re.IGNORECASE)
        bookName = bookMatch.group(1) if bookMatch else f"Book #{bookIndex + 1}"
        instance.current_mining_spot_label = f"{bookName} - Rune #{runeIndexInBook} (Spot #{globalIndex})"
        
        if api.Player.Mana < requiredMana:
                api.SysMsg(f"Miner: Low Mana ({api.Player.Mana}/{requiredMana})! Waiting...", 48)
                while not api.StopRequested and api.Player.Mana < requiredMana and botActive and not api.Player.IsDead:
                        if len(GetAggressiveMobs()) > 0:
                                instance.HandleMinerDefense()
                                return
                        api.Pause(1.0)
        
        useMagery = (GetSkill('Magery') >= 40.0)
        buttonID = (5 + ((runeIndexInBook - 1) * 6)) if useMagery else (7 + ((runeIndexInBook - 1) * 6))
        
        api.CancelTarget()
        api.UseObject(targetBook.Serial)
        if api.WaitForGump(0x554B87F3, 5.0):
                api.ReplyGump(buttonID, 0x554B87F3)
        api.Pause(4.0)
        instance.saved_mining_spot = (int(api.Player.X), int(api.Player.Y))
        instance.ResetMiningTileCaches()

def RecallToHuntingSpot(instance, globalIndex, requiredMana=11):
        """Recalls to a rune in 'Hunting ...' runebooks when ENABLE_HUNTING_RUNEBOOK_RECALL is enabled."""
        if not ENABLE_HUNTING_RUNEBOOK_RECALL:
                return False
        
        huntingBooks = GetHuntingRunebooks(debug=False)
        if not huntingBooks:
                EnsureBackpackOpened()
                huntingBooks = GetHuntingRunebooks(debug=True)
        
        if not huntingBooks:
                api.SysMsg('Combat: No "Hunting ..." runebooks found in backpack.', 48)
                return False
        
        bookIndex = (globalIndex - 1) // 16
        runeIndexInBook = ((globalIndex - 1) % 16) + 1
        if bookIndex >= len(huntingBooks):
                bookIndex = 0
        
        targetBook = huntingBooks[bookIndex]
        bookText = GetItemFullText(targetBook)
        bookMatch = re.search(r'(hunting\s*[a-z0-9_-]*)', bookText, re.IGNORECASE)
        bookName = bookMatch.group(1).strip() if bookMatch else f"Hunting Book #{bookIndex + 1}"
        if hasattr(instance, 'current_hunting_spot_label'):
                instance.current_hunting_spot_label = f"{bookName} - Rune #{runeIndexInBook} (Spot #{globalIndex})"
        
        useMagery = (GetSkill('Magery') >= 40.0)
        minMana = requiredMana if useMagery else 15
        if api.Player.Mana < minMana:
                api.SysMsg(f"Combat: Low Mana ({api.Player.Mana}/{minMana})! Waiting to recall...", 48)
                while not api.StopRequested and api.Player.Mana < minMana and botActive and not api.Player.IsDead:
                        api.Pause(1.0)
        
        buttonID = (5 + ((runeIndexInBook - 1) * 6)) if useMagery else (7 + ((runeIndexInBook - 1) * 6))
        api.CancelTarget()
        api.UseObject(targetBook.Serial)
        if api.WaitForGump(0x554B87F3, 5.0):
                api.ReplyGump(buttonID, 0x554B87F3)
        api.Pause(4.0)
        return True

def HandleCombatOverweightRecall(instance):
        """When a combat character reaches >= 90% max weight, recalls home and unloads gold into goldBagSerial."""
        if not IsOverweightThreshold(0.90):
                return False
        
        bp = GetBackpack()
        cur_w = getattr(api.Player, "Weight", 0) or 0
        max_w = getattr(api.Player, "WeightMax", getattr(api.Player, "MaxWeight", 400)) or 400
        role_name = getattr(instance, 'name', "Character")
        api.SysMsg(f"Combat ({role_name}): Reached 90% max weight ({cur_w}/{max_w})! Recalling home to unload gold...", 48)
        
        SetWarModeSafe(False)
        if hasattr(instance, 'activeWaypoints'): instance.activeWaypoints = []
        if hasattr(instance, 'activeAreaName'): instance.activeAreaName = ""
        if hasattr(instance, 'currentWaypointIndex'): instance.currentWaypointIndex = -1
        if hasattr(instance, 'wasInCombat'): instance.wasInCombat = False
        
        if RecallHomeUsingBook():
                PathfindToHomeCoord(timeout_sec=25.0)
                UnloadGoldFromBackpack(bp, goldBagSerial, max_passes=4)
                CutHidesToLeather(max_cuts=200, store=False)   # cut every remaining hide at home (leaves leather in pack)
                OffloadLeatherToBag(bp)                        # move all cut leather (0x1081) into the dedicated Leather Bag
        
                if ENABLE_HUNTING_RUNEBOOK_RECALL:
                        huntingBooks = GetHuntingRunebooks()
                        if huntingBooks:
                                maxRunes = len(huntingBooks) * 16
                                if hasattr(instance, 'current_hunting_rune_index'):
                                        instance.current_hunting_rune_index = (instance.current_hunting_rune_index % maxRunes) + 1
                                        if hasattr(instance, 'current_hunting_spot_label'):
                                                api.SysMsg(f"Combat: Recalling to {instance.current_hunting_spot_label}...", 65)
                                        RecallToHuntingSpot(instance, instance.current_hunting_rune_index, requiredMana=20)
                                        if hasattr(instance, 'combatWaitingAtHome'):
                                                instance.combatWaitingAtHome = False
                                return True
        
                if hasattr(instance, 'combatWaitingAtHome'):
                        instance.combatWaitingAtHome = True
                api.SysMsg("Combat: Gold unloaded at home. Standing by (Hunting runebook recall not yet enabled).", 65)
        return True
