import os
import sys
import time
import re
import json
from datetime import datetime, timezone
from _Data.Data_Items import *
from _Data.Data_Config import (
    WAYPOINT_DETECT_RANGE, MAGE_MIN_SAFE_DIST, MAGE_MAX_CAST_DIST,
    ENABLE_HUNTING_RUNEBOOK_RECALL, HUNTING_MARKED_RUNES_PER_BOOK,
    PICKAXE_STOCK_TARGET, PEN_STOCK_TARGET, TONGS_STOCK_TARGET, SKILLET_STOCK_TARGET,
    SEWING_KIT_STOCK_TARGET, FLETCHING_TOOL_STOCK_TARGET, DRAW_KNIFE_STOCK_TARGET,
    bandageCooldownSec, bushidoSpellCooldownSec, lootDelaySec,
    petHealThresholdPct, petHealCooldownSec, petCureCooldownSec, petFeedIntervalSec
)
from _Data.Data_Minable import rareMiningGemIDs
from _Data.Data_Mobiles import ANIMAL_BODY_IDS, ANIMAL_NAME_KEYWORDS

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
PF_REISSUE_SPACING_SEC = 1.0  # min seconds between client Pathfind commands (anti-spam gate)
honoredTargets = {}
fameCache = {}          # serial -> (fame, expiry) for GetMobileFame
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


def IsSkillUp(name):
        # True when the skill is one of the character's three "up" skills.
        # TazUO exposes each skill's sheet state via Skill.Lock
        # (0 = Up, 1 = Down, 2 = Locked), kept in sync by the server's
        # skill-list packet, so this reflects what the player set manually.
        try:
            skill = api.GetSkill(name)
            if not skill:
                return False
            lock = skill.Lock
            try:
                lock = int(lock)
            except Exception:
                lock = {'up': 0, 'down': 1, 'locked': 2}.get(str(lock).lower())
            return lock == 0
        except Exception:
            return False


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


_announced_reward_tokens = set()   # Reward token serials already announced to the guild this session


def CheckRewardToken():
        """Every 10 minutes, scan the backpack for reward tokens (REWARD_TOKEN_ID).
        Each token found is announced in the guild channel exactly once (per serial),
        so a sitting-in-bag token never spams the channel."""
        if not CheckTimer("reward_check"):
                return
        SetTimer("reward_check", 600)   # 10 minutes
        bp = GetBackpack()
        if not bp:
                return
        try:
                items = api.FindTypeAll(REWARD_TOKEN_ID, bp) or []
        except Exception:
                return
        for it in items:
                serial = int(getattr(it, "Serial", 0) or 0)
                if not serial or serial in _announced_reward_tokens:
                        continue
                _announced_reward_tokens.add(serial)
                SendGuildMessage("Reward token available")
                try:
                        api.SysMsg(f"Reward token [0x{serial:X}] found - announced to guild.", 117)
                except Exception:
                        pass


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
        """Moves all gold coins (0x0EED) in backpack into GoldBag (0x40DB91BB)."""
        if target_bag_serial is None:
                target_bag_serial = GoldBag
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

                api.Pause(1.0)  # clear the action-wait window after recall/pathfind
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
def UnloadAutoLoot(bp=None):
        """Unload Deichtine's AutoLoot.json 'Default' list at home (see Data_Items bags).
        Graphic-matched items move by graphic; the Wildcard entry matches OPL text
        against the same regex as AutoLoot.json (request OPL first, then parse)."""
        if bp is None:
            bp = GetBackpack()
        if not bp:
            return
        by_graphic = [(12592, EarsBag), (12591, EarsBag), (9908, CraftingResourcesBag),
                      (2545, FridgeBag), (5356, TreasureMapBag),
                      (7163, FridgeBag), (3903, FridgeBag),
                      (3885, CraftingResourcesBag), (3873, CraftingResourcesBag),
                      (3865, CraftingResourcesBag), (3862, CraftingResourcesBag),
                      (3861, CraftingResourcesBag), (3856, CraftingResourcesBag),
                      (3877, CraftingResourcesBag), (3878, CraftingResourcesBag),
                      (3859, CraftingResourcesBag)]
        for graphic, bag_serial in by_graphic:
            if not FindObjectSafe(bag_serial):
                continue
            if hasattr(API, "FindTypeAll"):
                stacks = api.FindTypeAll(graphic, bp) or []
            else:
                single = api.FindType(graphic, bp)
                stacks = [single] if single else []
            for it in stacks:
                api.MoveItem(it.Serial, bag_serial, 0)
                api.Pause(0.4)
        # Wildcard: good gear by OPL regex (from AutoLoot.json).
        wildcard_re = (r"(Lower Reagent Cost (1[6-9]|[2-9]\d|\d{3,})%|"
                       r"Lower Mana Cost ([7-9]|[1-9]\d|\d{3,})%|"
                       r"Spell Damage Increase (1[0-9]|[2-9]\d|\d{3,})%|"
                       r"Hit Mana Leech ([4-9]\d|\d{3,})%|"
                       r"\b(Reptile|Dragon|Demon|Undead|Fey|Arachnid) Slayer\b|"
                       r"(Strength|Dexterity|Intelligence) Bonus ([7-9]|[1-9]\d\+)|"
                       r"Faster Casting [1-9]\d%|Faster Cast Recovery ([3-9]|[1-9]\d\+)|"
                       r"Stamina Increase ([7-9]|[1-9]\d\+)|Mana Increase ([7-9]|[1-9]\d\+)|"
                       r"\bArtifact\b)")
        if FindObjectSafe(GoodGearBag):
            for it in GetAllContainerItems(bp):
                RequestItemOPL(it.Serial)
                api.Pause(0.35)
                if re.search(wildcard_re, GetItemFullText(FindObjectSafe(it.Serial) or it)):
                    api.MoveItem(it.Serial, GoodGearBag, 0)
                    api.Pause(0.4)


def UnloadGemsFromBackpack(bp, target_bag_serial, max_passes=3):
        """Moves all rare mining gems in backpack into crafting resources / reagent bag (CraftingResourcesBag)."""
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

        store=True  : after cutting, deposit the resulting leather into CraftingResourcesBag.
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
        scissors = FindScissors(bp) or (FindScissors(CraftingResourcesBag) if store else None)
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
                moved = MoveAllTypeFromBackpackToContainer(lid, bp, CraftingResourcesBag, "Leather")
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
        the dedicated CraftingResourcesBag. Called at home when unloading loot. No-ops if there's nothing to move."""
        bp = bp or GetBackpack()
        if not bp:
            return
        if CountTypeInContainer(CUT_LEATHER_ID, bp) > 0:
            MoveAllTypeFromBackpackToContainer(CUT_LEATHER_ID, bp, CraftingResourcesBag, "Cut Leather")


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


def _pf_msg(text, hue=48):
        """Best-effort in-game SysMsg for pathfind diagnostics (reissue/fail tracking)."""
        try:
            _fn = getattr(api, "SysMsg", None)
            if not callable(_fn):
                try:
                    _fn = getattr(API, "SysMsg", None)
                except Exception:
                    _fn = None
            if callable(_fn):
                _fn(text, hue)
        except Exception:
            pass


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
            _pf_wait = False

            if not avoiding:
                # (Re)issue the client pathfinder when the client is idle or the
                # destination changed -- but never more often than PF_REISSUE_SPACING_SEC.
                # The old code re-issued every tick with no spacing, which spammed the
                # pathfinder and kept resetting stall/arrival logic. Pathfind RETURNS
                # whether it found a route; that value decides whether we trust it.
                if (not already_active or lastPathfindDest != dest) and CheckTimer('pathfindTimer'):
                    # DIAGNOSTIC: classify WHY we are (re)issuing the pathfinder so the
                    # reissue cadence behind the walk-back-and-forth is visible in-game.
                    if lastPathfindDest != dest:
                        _pf_why = "NEW-DEST"
                    elif not already_active:
                        _pf_why = "retry-idle"
                    else:
                        _pf_why = "PERIODIC-RE-ISSUE"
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
                    SetTimer('pathfindTimer', PF_REISSUE_SPACING_SEC)
                    _pf_msg(f"[PF] issue ->({x},{y}) [{_pf_why}] -> {'OK' if ok else 'NO-ROUTE'}", 48 if ok else 33)
                    if not ok:
                        if z is None:
                            # No route to this destination (out of range / blocked): the
                            # client would just stand here holding us. Run directly toward
                            # the tile instead, and retry the pathfinder after a cooldown.
                            pfAvoidDest = dest
                            pfAvoidUntil = time.time() + PF_AVOID_RETRY_SEC
                            _pf_msg(f"[PF] FAIL ->({x},{y}): NO ROUTE; running DIRECTIONALLY toward it, retry path in {PF_AVOID_RETRY_SEC:.0f}s", 33)
                    else:
                        trust_client = True
                else:
                    trust_client = already_active
                    if not already_active:
                        # Pathfinder dropped + re-issue throttled: hold position and wait
                        # for the next re-issue instead of sprinting into the blocker.
                        _pf_wait = True

            # Stalled? Client claims to be pathfinding but we haven't moved in a while.
            if trust_client and stalled:
                trust_client = False
                if z is None:
                    pfAvoidDest = dest
                    pfAvoidUntil = time.time() + PF_AVOID_RETRY_SEC
                    _pf_msg(f"[PF] STALL ->({x},{y}): no movement for {PF_STALL_SEC:.0f}s; abandoning client path, running DIRECTIONALLY", 33)

            if trust_client:
                return  # client pathfinder is moving us; nothing more to do this tick

            if _pf_wait:
                return  # dropped + throttled: hold position, let the next re-issue retry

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


def KiteFromEnemies(mobs, min_safe_dist=MAGE_MIN_SAFE_DIST, max_cast_dist=MAGE_MAX_CAST_DIST, step_out=5):
        """
        Kites away when any aggressive mob gets within <= min_safe_dist tiles.
        Picks an escape destination step_out tiles away that maximizes distance from all nearby enemies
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
    
        # Evaluate 8 candidate retreat directions (step_out tiles out) and pick the safest tile
        directions = [
            (1, 0), (-1, 0), (0, 1), (0, -1),
            (1, 1), (1, -1), (-1, 1), (-1, -1)
        ]
        best_dest = None
        best_score = -999999.0
    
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
    base = os.path.dirname(os.path.abspath(__file__))          # .../_Functions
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


def AtHomeUnloadSpot():
    """True only when standing EXACTLY on the home unload tile (X, Y and Z all match).

    The spot is the final waypoint of the '[Tokuno - Bleu Castle]' rail
    (currently 894,1093,26 = Bleu Castle's upper level). Unloading must be
    skipped unless this returns True -- even one tile away puts the bags out of range."""
    wp = GetHomeBagWaypoint()
    if not wp:
        return False
    x, y, z = wp
    if api.Player.X != x or api.Player.Y != y:
        return False
    # Z is enforced only when the rail waypoint specifies one (z=0 means "omitted").
    return (api.Player.Z == z) if z else True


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
        # Z is enforced only when the destination waypoint specifies one (z=0 = "omitted").
        z_ok = (target_z == 0) or (api.Player.Z == target_z)
        if api.Player.X == target_x and api.Player.Y == target_y and z_ok:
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


def IsAllyMobile(mobile):
        """True when `mobile` has ally notoriety (guildmate / friend / green).
        Dynamic ally detection - the same test Training.py's Veterinary stage
        uses - so roles never need hardcoded serials or guild-name lists.
        NOTE: reads each mobile's Notoriety property directly; the client's
        isFriend list filter is NOT used (observed empty for Ally pets)."""
        if not mobile:
            return False
        try:
            return GetNormalizedNotoriety(mobile) in ("ally", "2", "green")
        except Exception:
            return False


def IsPetMobile(mobile):
        """True when `mobile` looks like a pet / animal: UO pet naming convention
        ('tamed' / 'a pet' / '(tamed)') OR an animal graphic OR an animal name
        keyword (rename-proof data from Training.py's Animal Lore / Veterinary
        stages). Humanoid player characters never match, so ally CHARACTERS are
        excluded from pet scans by the same test."""
        if not mobile:
            return False
        name = str(getattr(mobile, "Name", "") or "").strip().lower()
        if name and ("tamed" in name or "a pet" in name):
            return True
        if getattr(mobile, "Graphic", None) in ANIMAL_BODY_IDS:
            return True
        return bool(name) and any(k in name for k in ANIMAL_NAME_KEYWORDS)


# ------------------------------------------------------------------ #
#  Protected targets -- never attack these, even if they swing at you.
#  Layers (all cheap, checked on every target scan):
#    * _Data/friends.json serials (SyncFriendsFile at start-up; the file is
#      the single source of truth, written in TazUO's own friends.json
#      format so it can be dropped straight into a client profile folder)
#    * guild characters + ALL their pets via Data_Config.GUILD_CHARACTER_NAMES
#      (optional backup layer, e.g. for separate installs without a shared file)
#    * your own pet (remembered at start-up by RememberPet)
#  Static fallback: Data_Config.NEVER_TARGET_SERIALS for edge cases.
# ------------------------------------------------------------------ #

_guild_names = None

def GetGuildCharacterNames():
        """Bot account character names from config, lowercased. Loaded once per run."""
        global _guild_names
        if _guild_names is None:
            try:
                from _Data.Data_Config import GUILD_CHARACTER_NAMES
                _guild_names = {str(n).lower().strip() for n in (GUILD_CHARACTER_NAMES or []) if str(n).strip()}
            except Exception:
                _guild_names = set()
        return _guild_names

# ------------------------------------------------------------------ #
#  Friends file -- _Data/friends.json is the single source of truth for
#  every serial that must be treated as friendly. It is written in exactly
#  TazUO's friends.json format (the per-character client file at
#  Data/Profiles/<account>/<server>/<character>/friends.json), so you can
#  copy it straight over a client's friends.json to light up the in-game
#  list -- no friend API needed. On start-up:
#    1. this character + its pet are registered if not already present,
#    2. the file is rewritten only when something was added, so manual
#       edits and the DateAdded stamps of existing entries survive.
# ------------------------------------------------------------------ #
_friends_file_entries = {}   # {serial: {"Name": str, "DateAdded": str}}

def GetFriendsFilePath():
    base = os.path.dirname(os.path.abspath(__file__))          # .../_Functions
    return os.path.join(os.path.dirname(base), "_Data", "friends.json")

def _GetLegacyFriendsTxtPath():
    base = os.path.dirname(os.path.abspath(__file__))          # .../_Functions
    return os.path.join(os.path.dirname(base), "_Data", "friends.txt")

def _NowUtcStamp():
    """UTC timestamp in TazUO's friends.json format (7 fraction digits + Z)."""
    dt = datetime.now(timezone.utc)
    return dt.strftime("%Y-%m-%dT%H:%M:%S.") + f"{dt.microsecond:06d}0" + "Z"

def _ParseFriendsJson(path):
    """{serial: {"Name", "DateAdded"}} from a TazUO-format friends.json.
    Missing or corrupt file -> {} (never crash start-up on a bad file)."""
    if not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return {}
    entries = {}
    for item in (data.get("Friends") or []):
        if not isinstance(item, dict):
            continue
        try:
            serial = int(item.get("Serial"))
        except (TypeError, ValueError):
            continue
        if not serial:
            continue
        entries[serial] = {
            "Name": str(item.get("Name") or ""),
            "DateAdded": str(item.get("DateAdded") or _NowUtcStamp()),
        }
    return entries

def _ParseLegacyFriendsTxt(path):
    """One-time migration helper for the old '0xSERIAL  # Name' text format."""
    entries = {}
    if not os.path.exists(path):
        return entries
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            serial_part, _, comment = line.partition("#")
            try:
                serial = int(serial_part.strip(), 0)
            except ValueError:
                continue
            name = re.sub(r"\s*\((char|pet)\)\s*$", "", comment.strip())
            entries[serial] = {"Name": name, "DateAdded": _NowUtcStamp()}
    return entries

def _WriteFriendsJson(path, entries):
    """Write in exactly TazUO's friends.json layout so the file can be copied
    straight into a client profile folder."""
    payload = {
        "Friends": [
            {
                "Serial": serial,
                "Name": info.get("Name", ""),
                "DateAdded": info.get("DateAdded") or _NowUtcStamp(),
            }
            for serial, info in sorted(entries.items())
        ]
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
        f.write("\n")

def SyncFriendsFile():
    """Register this char + pet in _Data/friends.json (TazUO's friends.json
    format). The file is the single source of truth; copy it over each
    client's friends.json to update the in-game lists."""
    global _friends_file_entries
    path = GetFriendsFilePath()
    entries = _ParseFriendsJson(path)
    changed = False
    migrated_from_txt = False

    if not entries and os.path.exists(_GetLegacyFriendsTxtPath()):
        # First run after switching formats: carry over the old text file.
        legacy = _ParseLegacyFriendsTxt(_GetLegacyFriendsTxtPath())
        if legacy:
            entries = legacy
            changed = True
            migrated_from_txt = True
            API.SysMsg(f"Friends file: migrated {len(legacy)} entries from friends.txt", 33)

    playerSerial = int(API.Player.Serial)
    if playerSerial not in entries:
        playerName = getattr(API.Player, "Name", "Unknown")
        entries[playerSerial] = {"Name": str(playerName), "DateAdded": _NowUtcStamp()}
        changed = True
        API.SysMsg(f"Friends file: registered {playerName} [0x{playerSerial:08X}]", 33)

    pet_serial = globals().get("_PET_SERIAL")
    if pet_serial and int(pet_serial) not in entries:
        pet_name = globals().get("_PET_NAME", "pet")
        entries[int(pet_serial)] = {"Name": str(pet_name), "DateAdded": _NowUtcStamp()}
        changed = True
        API.SysMsg(f"Friends file: registered {pet_name} [0x{int(pet_serial):08X}]", 33)

    if changed:
        try:
            _WriteFriendsJson(path, entries)
            if migrated_from_txt:
                # Keep the old text file out of the way so friends.json is
                # unambiguously the one to copy into the client.
                os.replace(_GetLegacyFriendsTxtPath(), _GetLegacyFriendsTxtPath() + ".bak")
        except Exception as e:
            API.SysMsg(f"Friends file: could not write {path}: {e}", 29)

    _friends_file_entries = entries

def IsProtectedTarget(mobile_or_serial):
        """True if this mobile must NEVER be attacked: in _Data/friends.json,
        a guild character, one of their pets ('<CharName> <Type>' naming),
        your own pet, or on the static serial blocklist.
        Accepts an ApiMobile or a raw serial (name layers need the mobile)."""
        name = ""
        serial = getattr(mobile_or_serial, "Serial", mobile_or_serial)
        if hasattr(mobile_or_serial, "Name"):
            name = str(getattr(mobile_or_serial, "Name", "") or "").lower().strip()
        try:
                serial = int(serial)
        except (TypeError, ValueError):
                return False
        if not serial:
                return False
        for guildName in GetGuildCharacterNames():
            if name == guildName or name.startswith(guildName + " "):
                    return True  # guild character itself, or one of its pets
        if serial in _friends_file_entries:
                return True  # registered in _Data/friends.json
        pet_serial = globals().get("_PET_SERIAL")
        if pet_serial and serial == int(pet_serial):
                return True
        try:
                from _Data.Data_Config import NEVER_TARGET_SERIALS
                if serial in {int(x) for x in (NEVER_TARGET_SERIALS or [])}:
                        return True
        except Exception:
                pass
        return False

def GetProtectedAggressors():
    """Protected mobiles (guild chars, their pets, friends, own pet) that are
    currently swinging at the player, within 18 tiles. Empty list = all clear.
    Used for the emergency recall break after a manual misclick on a friendly."""
    try:
        raw = api.GetAllMobiles(distance=18) or []
    except Exception:
        return []
    playerSerial = getattr(api.Player, "Serial", 0)
    out = []
    for m in raw:
        if not m or m.Serial == playerSerial or getattr(m, "IsDead", False):
            continue
        if not IsProtectedTarget(m):
            continue
        if (getattr(m, "Combatant", 0) or getattr(m, "Target", 0) or 0) == playerSerial:
            out.append(m)
    return out

# Attack target search radius (tiles). Narrowed from 18 to 10 so the
# characters don't lock onto / pathfind toward mobs behind walls in tight
# dungeons ("no route" stalls). Still generous for spell range (10) + melee.
ATTACK_SCAN_RANGE = 10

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
            if not m or m.Serial == playerSerial or m.Distance > ATTACK_SCAN_RANGE or m.IsDead:
                continue
            if IsProtectedTarget(m):
                continue  # guild char/pet / own pet / friend: never a target, even mid-fight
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


def GetMobileFame(target):
        """Fame of a mobile, parsed from its OPL text ('Fame: 12,345').
        Requests the OPL first, waits, re-fetches, then parses. Returns None
        when the OPL has no fame line. Cached 60s per serial."""
        if target is None:
            return None
        serial = getattr(target, "Serial", 0)
        if not serial:
            return None
        now = time.time()
        cached = fameCache.get(serial)
        if cached and now < cached[1]:
            return cached[0]
        try:
            api.RequestOPLData([serial])
        except Exception:
            pass
        api.Pause(0.35)
        mob = FindObjectSafe(serial) or target
        text = ""
        try:
            text = mob.NameAndProps(wait=True, timeout=1.0) or ""
        except Exception:
            text = GetItemFullText(mob)
        m = re.search(r"Fame:\s*([\d,]+)", text or "")
        fame = int(m.group(1).replace(",", "")) if m else None
        fameCache[serial] = (fame, now + 60.0)
        return fame


def TryHonorFullHealthTarget(target):
        """Honors the target via Legion api.Virtue('Honor') before attacking if the target is at full health.
        Never honors monsters below 10,000 fame (fame from OPL; unknown fame still honors)."""
        if not target or getattr(target, "IsDead", False):
            return False
        if target.Distance > 12:
            return False
    
        now = time.time()
        if target.Serial in honoredTargets and now < honoredTargets[target.Serial]:
            return False
    
        if not IsTargetFullHealth(target):
            return False

        fame = GetMobileFame(target)
        if fame is not None and fame < 10000:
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
            api.SysMsg(f"Honoring {getattr(target, 'Name', 'monster')} ({fame})", 66)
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


# ---------------------------------------------------------------------------
# Pet identity cache - scanned ONCE at script start-up (see RememberPet).
# All per-tick consumers (feeding, healing) read this instead of re-scanning
# the mobile list. The pet serial is stable for the whole game session; a live
# object (for HP etc.) is fetched on demand with API.FindMobile(serial).
# ---------------------------------------------------------------------------
_PET_SERIAL = None
_PET_NAME = ""
_PET_LAST_POS = None    # (x, y, z) last position the client had the pet in sight
_PET_LAST_SEEN = 0.0    # time.time() of that sighting


def RememberPet(scan_distance=50):
    """
    One-time pet scan, called ONCE at script start-up. Remembers the tamed
    pet's name and serial so per-tick code never scans the mobile list for it
    again. Pets are named '<CharName> <Type>' (e.g. 'Defoe Hiryu'); UO's
    default 'Tamed ...' naming is kept as a fallback. We deliberately do NOT
    rely on the client's isFriend filter - it was observed to return an EMPTY
    list for an Ally-notoriety pet. No-op (and feeding stays disabled) when
    the character has fewer than 4 pet slots.
    Returns the remembered serial, or None.
    """
    global _PET_SERIAL, _PET_NAME, _PET_LAST_POS, _PET_LAST_SEEN
    try:
        if int(API.Player.FollowersMax) < 4:
            api.SysMsg("Pet Feed: disabled (pet slots < 4).", 117)
            return None
    except Exception:
        pass
    player = getattr(API, "Player", None)
    pname = str(getattr(player, "Name", "")).strip().lower() if player else ""
    pserial = getattr(player, "Serial", None)
    try:
        mobiles = API.GetAllMobiles(distance=scan_distance) or []
    except Exception as e:
        api.SysMsg(f"Pet remember: scan failed: {e}", 33)
        return None

    def _is_pet(m):
        n = str(getattr(m, "Name", "")).strip().lower()
        if not n:
            return False
        if "tamed" in n or "a pet" in n:          # default UO naming (fallback)
            return True
        if pname:
            if n == pname:                        # renamed to EXACTLY the char name -
                return True                       # Training.py's taming stage does this
            if n.startswith(pname + " "):         # '<CharName> <Type>' convention
                return True
        return False

    candidates = [m for m in mobiles if _is_pet(m) and getattr(m, "Serial", None) != pserial]
    if not candidates:
        _PET_SERIAL, _PET_NAME = None, ""
        _PET_LAST_POS, _PET_LAST_SEEN = None, 0.0
        # Diagnostic: show what the scan DID see, so a missed pet (odd name,
        # out of range, client list not filled yet) can be told apart from a
        # naming-convention mismatch.
        try:
            names = [str(getattr(m, "Name", "")).strip() for m in mobiles
                     if getattr(m, "Serial", None) != pserial]
            sample = ", ".join(n for n in names[:8] if n) or "(none)"
            api.SysMsg(f"Pet not found at startup ({len(mobiles)} mobiles in range; names: {sample}). "
                       f"Will keep re-scanning for 10 min.", 33)
        except Exception:
            api.SysMsg("Pet not found at startup - will keep re-scanning for 10 min.", 33)
        return None
    best = min(candidates, key=lambda m: getattr(m, "Distance", 99))
    _PET_SERIAL = getattr(best, "Serial", None)
    _PET_NAME = str(getattr(best, "Name", "")).strip()
    try:
        _PET_LAST_POS = (int(best.X), int(best.Y), getattr(best, "Z", None))
        _PET_LAST_SEEN = time.time()
    except Exception:
        _PET_LAST_POS, _PET_LAST_SEEN = None, 0.0
    api.SysMsg(f"Pet remembered: {_PET_NAME} [0x{_PET_SERIAL:08X}] - feeding armed.", 117)
    return _PET_SERIAL


# Lazy retry for a missed start-up scan: if RememberPet found nothing (pet out
# of view, client mobile list still filling, odd naming), re-scan every 60s for
# the first 10 minutes of the run. After that we stay silent - the pet may show
# up later, but a 24/7 bot shouldn't keep scanning forever for a pet that may
# simply not exist this session.
_PET_REMEMBER_RETRY_SEC = 60.0
_PET_REMEMBER_GIVEUP_SEC = 600.0
_petRememberFirstCall = 0.0


def EnsurePetRemembered():
    """
    Throttled retry around RememberPet, called every tick from the orchestrator
    (next to EnsurePetGuarding). No-op once a pet is remembered; silent when the
    character has fewer than 4 pet slots (feeding disabled by design).
    """
    global _petRememberFirstCall
    if _PET_SERIAL:
        return
    now = time.time()
    if _petRememberFirstCall == 0.0:
        _petRememberFirstCall = now   # start-up RememberPet() just ran; give it a beat
        return
    if now - _petRememberFirstCall > _PET_REMEMBER_GIVEUP_SEC:
        return
    if not CheckTimer('petRememberRetry'):
        return
    try:
        if int(API.Player.FollowersMax) < 4:
            return                      # feeding disabled by design - stay silent
    except Exception:
        pass
    SetTimer('petRememberRetry', _PET_REMEMBER_RETRY_SEC)
    api.SysMsg("Pet Feed: no pet remembered yet - re-scanning for one...", 117)
    RememberPet(scan_distance=50)


def GetCachedPet():
    """
    Live mobile object for the pet remembered at start-up, fetched by serial
    (API.FindMobile) - no mobile list scan. None if no pet was remembered or
    the client currently has no sight of it. While the pet IS in sight its
    position is recorded (see GetPetLastKnown) so roles can still pathfind
    toward it after it slips out of the client's sight (stuck in another room).
    """
    if not _PET_SERIAL:
        return None
    try:
        pet = API.FindMobile(_PET_SERIAL)
    except Exception:
        return None
    if pet is not None:
        global _PET_LAST_POS, _PET_LAST_SEEN
        try:
            _PET_LAST_POS = (int(pet.X), int(pet.Y), getattr(pet, "Z", None))
            _PET_LAST_SEEN = time.time()
        except Exception:
            pass
    return pet


def GetPetLastKnown(max_age_sec=300.0):
    """
    Last known pet position as (x, y, z, age_sec), or None when the pet was
    never seen or the sighting is older than max_age_sec. Used to pathfind
    toward a pet the client currently has NO sight of (FindMobile -> None),
    e.g. one stuck in another room while we rail-walk past it.
    """
    if not _PET_LAST_POS:
        return None
    age = time.time() - _PET_LAST_SEEN
    if age > max_age_sec:
        return None
    return (_PET_LAST_POS[0], _PET_LAST_POS[1], _PET_LAST_POS[2], age)


def GetPetBodyguard():
    """
    Return the Hiryu bodyguard pet remembered at start-up (live ApiMobile), or
    None. Identity comes from the RememberPet cache; only a cheap by-serial
    lookup happens per tick - no GetAllMobiles scan.
    """
    if not _PET_SERIAL:
        return None
    if "hiryu" not in _PET_NAME.lower():
        return None
    return GetCachedPet()

# One-shot guard-command state machine (see EnsurePetGuarding):
#   idle      -> nothing sent yet (or waiting for the pet to come into sight)
#   pending   -> "All guard" whispered, waiting for the journal confirmation
#   confirmed -> '<pet> is now guarding you.' seen; never command again
_GUARD_STATE = "idle"
_GUARD_SENT_AT = 0.0
_GUARD_RETRY_SEC = 10.0   # how long to wait for the confirmation before retrying
_GUARD_CONFIRM_TEXT = "$is now guarding you"  # regex (InJournal $ prefix); matches '<PetName> is now guarding you.'

def EnsurePetGuarding():
    """
    Whisper "All guard" ONCE at start-up so the remembered pet protects its
    owner, then verify success via the journal message "<PetName> is now
    guarding you." (API.InJournal). If that message has not appeared within
    _GUARD_RETRY_SEC seconds the command is considered failed and is whispered
    again; once confirmed, this function stays silent forever - it never
    re-issues the command periodically.

    No-op when no pet was remembered at start-up (RememberPet), while the
    player is dead, or while the pet is out of sight / down (retries resume
    when the pet is visible and alive again). Called every tick from the
    Automation main loop; the state machine makes every tick after the first
    confirmation a cheap no-op.
    """
    global _GUARD_STATE, _GUARD_SENT_AT
    if _GUARD_STATE == "confirmed" or not _PET_SERIAL:
        return
    try:
        if getattr(API.Player, "IsDead", False):
            return
        pet = GetCachedPet()
        if pet is None:
            return  # client has no sight of the pet right now; retry next tick
        try:
            if int(getattr(pet, "Hits", 1)) <= 0:
                return  # pet is down - HandlePetHealing's domain; command later
        except Exception:
            pass

        if _GUARD_STATE == "idle":
            # First command of the run: whisper it once.
            API.WhisperMsg("All guard")
            _GUARD_STATE = "pending"
            _GUARD_SENT_AT = time.time()
            api.SysMsg("Pet Guard: whispered 'All guard' - waiting for confirmation.", 117)
            return

        # pending: look for the confirmation in the journal (consumes the match).
        if API.InJournal(_GUARD_CONFIRM_TEXT, clearMatches=True):
            _GUARD_STATE = "confirmed"
            api.SysMsg("Pet Guard: confirmed - pet is now guarding you.", 117)
            return
        if time.time() - _GUARD_SENT_AT >= _GUARD_RETRY_SEC:
            # No confirmation arrived -> the command failed; whisper it again.
            API.WhisperMsg("All guard")
            _GUARD_SENT_AT = time.time()
            api.SysMsg("Pet Guard: no confirmation received - retrying 'All guard'.", 33)
    except Exception:
        pass

def get_pet_food_ids(role_name):
    """
    Ordered list of food graphics to try for a given role's pet (first hit in the Fridge wins).
    Cooked Cut of Ribs (0x09F2) takes priority over raw meat: cook the ribs, offload the
    result to the Fridge, and the pet eats the good stuff first. Raw ribs are the fallback,
    apples the last resort for roles that accept them.
    Knight / Miner / Lumberjack (Lesser Hiryu) and Wraith Tamer (Greater Dragon) eat meat.
    Archer Tamer (Cu Sidhe or Greater Dragon) takes one of both -> cooked ribs, raw meat, apple.
    """
    name = str(role_name or "").lower()
    if "archer" in name:
        return [COOKED_RIBS_ID, MEAT_ID, APPLE_ID]
    return [COOKED_RIBS_ID, MEAT_ID]

def OffloadFoodToFridge(bp=None):
    """Move ALL meat (0x09F1) and apples (0x09D0) from the backpack into FridgeBag.
    Home-only: called when a character unloads at home, mirroring OffloadLeatherToBag."""
    if bp is None:
        bp = GetBackpack()
    if not bp or not FridgeBag:
        return False
    before = sum(CountTypeInContainer(gid, bp) for gid in (MEAT_ID, APPLE_ID))
    if before <= 0:
        return False
    for gid in (MEAT_ID, APPLE_ID):
        MoveAllTypeFromBackpackToContainer(gid, bp, FridgeBag, "food")
    api.SysMsg(f"Offloaded {before} meat/apple(s) -> Fridge", 117)
    return True

def FeedPetIfNeeded(role, probe_interval=20.0, at_home=False):
    """
    Every petFeedIntervalSec (2h), if this role's character is at home (fridge in range) and a
    tamed pet is present, take ONE piece of food from the Fridge and feed the pet. Throttled so it
    can be called from the orchestrator every tick for any role (no-op when not due / not home /
    no pet). Food type per role: see get_pet_food_ids.

    at_home=True: call this right after unloading at home (RailWalker / Miner / Lumberjack /
    combat-overweight unload paths). Those sequences run SYNCHRONOUSLY inside main_loop, so the
    orchestrator's per-tick check only runs again after the character has recalled away - the
    fridge is reachable in that unload window and nowhere else. Skips the roaming probe throttle;
    the 2h timer still gates it.
    """
    # Only bother with pet feeding on characters that actually keep a full team:
    # fewer than 4 pet slots -> no check, no feed, ever. (RememberPet already
    # logged this at start-up; stay silent here.)
    try:
        if int(API.Player.FollowersMax) < 4:
            return False
    except Exception:
        pass

    if not CheckTimer('petFeedTimer'):      # 2h feed cooldown still counting -> skip
        return False
    if not at_home:
        if not CheckTimer('petFeedProbe'):  # probe at most once per probe_interval while roaming
            return False
        SetTimer('petFeedProbe', probe_interval)

    role_name = getattr(role, "name", "") or ""
    food_ids = get_pet_food_ids(role_name)
    if not food_ids:
        return False

    # NOTE: we deliberately do NOT gate on FindObjectSafe(FridgeBag). That uses api.FindItem,
    # which often can't resolve a secured house container like the Fridge - even though moving
    # items to it by serial works (OffloadFoodToFridge relies on exactly that). The real "am I
    # home / can I reach the fridge" test is whether we can READ food out of it below via
    # FindTypeAll(gid, FridgeBag): not home or empty -> nothing found -> throttled retry.

    if not _PET_SERIAL:
        return False            # no pet was remembered at start-up -> nothing to feed, no scan
    pet_serial = _PET_SERIAL

    bp = GetBackpack()
    food_serial = None
    food_label = None
    for gid in food_ids:
        items = [it for it in (api.FindTypeAll(gid, FridgeBag) or []) if (getattr(it, "Amount", 1) or 1) > 0]
        if items:
            food_serial = items[0].Serial
            food_label = "cooked ribs" if gid == COOKED_RIBS_ID else ("meat" if gid == MEAT_ID else "apple")
            break
    if food_serial is None:
        # Fridge has none of this pet's food - retry sooner, don't burn the 2h timer.
        SetTimer('petFeedTimer', 120.0)
        if CheckTimer('petFeedNoFoodWarn'):
            SetTimer('petFeedNoFoodWarn', 600.0)
            api.SysMsg(f"Pet Feed: fridge has no meat/apple for {role_name}; will retry.", 33)
        return False

    # Pull ONE piece out of the fridge into the backpack, then feed by DRAG-AND-DROP.
    # MoveItem's return value isn't reliable here (declared -> None), so verify by re-reading
    # the pack below instead of trusting a return code. Give the client a beat to register
    # the freshly-moved item before we try to use it.
    api.MoveItem(food_serial, bp, 1)
    api.Pause(1.3)

    # Feeding in this client is a plain MoveItem onto the pet's mobile serial (recorded as
    # API.MoveItem(item, pet_serial, 1, 65535, 65535)) - NOT pick-up + drop-on-ground.
    # We re-read the pack each attempt because grabbing 1 from a stack splits it, so the
    # fridge-side serial is stale once the piece is in the backpack.
    def _pack_food_count():
        total = 0
        for gid in food_ids:
            for it in (api.FindTypeAll(gid, bp) or []):
                total += getattr(it, "Amount", 1) or 1
        return total

    used = False
    saw_food = False
    for _attempt in range(3):
        before = _pack_food_count()
        if before <= 0:
            break                                   # nothing left in the pack
        saw_food = True
        item = None
        for gid in food_ids:
            pk = [it for it in (api.FindTypeAll(gid, bp) or []) if (getattr(it, "Amount", 1) or 1) > 0]
            if pk:
                item = pk[0]
                break
        api.MoveItem(item.Serial, pet_serial, 1, 65535, 65535)   # drag the piece onto the pet
        api.Pause(1.5)
        if _pack_food_count() < before:             # one less in the pack -> pet got it
            used = True
            break

    if not used and not saw_food:
        # Item moved but not re-found in the pack yet - don't burn the 2h timer.
        SetTimer('petFeedTimer', 120.0)
        api.SysMsg(f"Pet Feed: moved {role_name}'s food to pack but couldn't re-find it; will retry.", 33)
        return False

    if used:
        SetTimer('petFeedTimer', petFeedIntervalSec)   # start the next 2h cycle now
        api.SysMsg(f"Pet Feed: fed {role_name}'s pet ({food_label}). Next feed in ~{int(petFeedIntervalSec // 60)} min.", 117)
    else:
        SetTimer('petFeedTimer', 120.0)                # feed attempt failed; retry soon
        api.SysMsg(f"Pet Feed: could not deliver food to {role_name}'s pet; will retry.", 33)
    return used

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
        reducing weight. The resulting leather stays in the pack and is offloaded to CraftingResourcesBag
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
        """Applies Discordance for Discord Tamer before/during combat."""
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
            PenSupplyBag,
            scribePenGumpButton,
            PEN_STOCK_TARGET,
            2,
            "Scribe's Pen"
        )


def EnsureTongsStock():
        EnsureTinkeredItemStock(
            tongsItemID,
            SmithHammerBag,
            tongsGumpButton,
            TONGS_STOCK_TARGET,
            1,
            "Tongs",
            retain_in_backpack=1,
            category_button=tongsCategoryButton
        )


def EnsureSkilletStock():
        """Keeps skillets stocked in the dedicated skillet bag (they wear out with
        cooking use). Same Tools-category sub-menu path as Tongs (button 128, page 2).
        1 skillet is retained in the backpack so the hearth cook gump can see it."""
        EnsureTinkeredItemStock(
            SKILLET_ID,
            SkilletBag,
            skilletGumpButton,
            SKILLET_STOCK_TARGET,
            1,
            "Skillet",
            retain_in_backpack=1,
            category_button=tongsCategoryButton
        )


def EnsureSewingKitStock():
        EnsureTinkeredItemStock(
            sewingKitItemID,
            SewingKitBag,
            sewingKitGumpButton,
            SEWING_KIT_STOCK_TARGET,
            2,
            "Sewing Kit",
            retain_in_backpack=1
        )


def EnsureFletchingToolStock():
        EnsureTinkeredItemStock(
            fletchingToolItemID,
            FletchingToolBag,
            fletchingToolGumpButton,
            FLETCHING_TOOL_STOCK_TARGET,
            3,
            "Fletcher's Tool"
        )


def EnsureDrawKnifeStock():
        EnsureTinkeredItemStock(
            drawKnifeItemID,
            CarpentryToolBag,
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
    """Deposits ingots from backpack into CraftingResourcesBag if forced or backpack weight exceeds 75%."""
    if CountTypeInContainer(ingotItemID, bp) <= 0:
        return True
    curWeight = getattr(API.Player, "Weight", 0) or 0
    maxWeight = getattr(API.Player, "WeightMax", getattr(API.Player, "MaxWeight", 400)) or 400
    if not force and curWeight < (maxWeight * 0.75):
        return True
    API.UseObject(CraftingResourcesBag)
    API.Pause(0.6)
    return MoveAllTypeFromBackpackToContainer(ingotItemID, bp, CraftingResourcesBag, "Ingot")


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
    Smelts ore directly inside OreBag without moving ore into the backpack.
    If an ore pile is too large for the resulting ingots to fit safely in the
    Blacksmith's backpack, separates a large ingot-safe chunk inside OreBag and smelts that chunk.
    """
    bp = GetBackpack()
    API.UseObject(OreBag)
    API.Pause(0.8)

    CombineOreStacksInContainer(OreBag)

    if not FindSmeltableOreInContainer(OreBag):
        return

    forge = FindNearbyForge()
    if not forge:
        API.SysMsg("Blacksmith ERROR: No forge found within 3 tiles to smelt ore!", 33)
        return

    API.UseObject(CraftingResourcesBag)
    API.Pause(0.8)
    API.SysMsg("Blacksmith: Smelting ore directly from ore bag...", 65)

    smelt_guard = 0
    while not API.StopRequested and botActive and not API.Player.IsDead and smelt_guard < 150:
        API.UseObject(OreBag)
        API.Pause(0.5)

        oreStack = FindSmeltableOreInContainer(OreBag)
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

                splitChunk = SplitOreChunkInsideBag(oreStack, maxSafeUnits, OreBag)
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
            CombineOreStacksInContainer(OreBag)
            if not FindSmeltableOreInContainer(OreBag):
                break

        DepositIngotsIfNeeded(bp, force=False)

    CombineOreStacksInContainer(OreBag)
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
    API.UseObject(CraftingResourcesBag)
    API.Pause(0.8)
    sourceIngots = FindPlainIngots(CraftingResourcesBag)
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
    API.UseObject(TinkerToolBag)
    API.Pause(0.8)

    currentToolCount = CountTypeInContainer(tinkerToolItemID, TinkerToolBag)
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

            spareTool = API.FindType(tinkerToolItemID, TinkerToolBag)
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
        countBefore = CountTypeInContainer(tinkerToolItemID, TinkerToolBag) + backpackTools
        if API.HasGump(tinkeringGumpID):
            API.ReplyGump(tinkerToolGumpButton, tinkeringGumpID)
            API.Pause(2.2)

        if hasattr(API, "FindTypeAll"):
            tools = API.FindTypeAll(tinkerToolItemID, bp) or []
            for idx in range(1, len(tools)):
                API.MoveItem(tools[idx].Serial, TinkerToolBag, 1)
                API.Pause(0.6)

        currentToolCount = CountTypeInContainer(tinkerToolItemID, TinkerToolBag)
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
            spareTool = API.FindType(tinkerToolItemID, TinkerToolBag)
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
        PickaxeSupplyBag,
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


def RecallHomeUsingBook(max_attempts=5):
        """Recalls home using the 'Bleu' runebook (first rune = 'Castle' = home).
        Magery Recall preferred, Chivalry Sacred Journey fallback.

        Verifies the teleport actually happened (position jump, or we're already
        standing on the home unload tile) and retries while the client is in its
        action-wait window ("You must wait to perform another action."). Returns
        True ONLY on a confirmed teleport, so callers can retry instead of
        marching home on foot after a failed recall."""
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
                    # role instance (bound in Automation.main), not in Functions' globals. Resolve them
                    # defensively so an unbound name degrades to "just wait for mana" instead of
                    # raising NameError while we stand at home full of gold.
                    _role = globals().get("characterRole", "")
                    if _role == "Miner":
                        _handler = globals().get("HandleMinerDefense")
                    elif _role in ("Discord Tamer", "Mage"):
                        _handler = globals().get("HandleMageCombat")
                    else:
                        _handler = globals().get("HandleWeaponCombat")
                    if callable(_handler):
                        _handler()
                api.Pause(0.5)
    
        buttonID = 5 if useMagery else 7
        for attempt in range(1, max_attempts + 1):
            if api.StopRequested or not botActive or api.Player.IsDead:
                return False

            # Make sure we have mana for THIS attempt (a failed cast may have drained it)
            if api.Player.Mana < requiredMana:
                mana_deadline = time.time() + 6.0
                while (api.Player.Mana < requiredMana and time.time() < mana_deadline
                       and not api.StopRequested and botActive and not api.Player.IsDead):
                    api.Pause(0.5)

            start_x, start_y, start_z = int(api.Player.X), int(api.Player.Y), int(api.Player.Z)
            api.CancelTarget()
            api.UseObject(homeBook.Serial)
            if api.WaitForGump(0x554B87F3, 3.0):
                api.ReplyGump(buttonID, 0x554B87F3)

            # Confirm the teleport actually happened before reporting success:
            # position must jump (or we're already standing on the unload tile).
            deadline = time.time() + 4.0
            while time.time() < deadline and not api.StopRequested and botActive and not api.Player.IsDead:
                api.Pause(0.25)
                if (abs(int(api.Player.X) - start_x) > 2
                        or abs(int(api.Player.Y) - start_y) > 2
                        or int(api.Player.Z) != start_z
                        or AtHomeUnloadSpot()):
                    return True   # teleport confirmed
            api.SysMsg(f"Recall home: attempt {attempt}/{max_attempts} did not teleport - retrying...", 33)
            api.Pause(2.0)        # let the "must wait to perform another action" window clear

        api.SysMsg("ERROR: Recall home failed after all attempts - caller will retry.", 33)
        return False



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

_marked_rune_cache = {}   # book serial -> set of marked rune slot numbers (1-16)


def GetMarkedRuneSlots(book, debug_name=""):
        """Opens the book's gump once and returns which rune slots (1-16) are marked,
        i.e. whose row shows a name. Result is cached per book serial for the script
        run -- mark new runes, then reload the script to pick them up."""
        key = book.Serial
        if key in _marked_rune_cache:
                return _marked_rune_cache[key]

        slots = set()
        try:
                api.CancelTarget()
                api.UseObject(book.Serial)
                if api.WaitForGump(0x554B87F3, 5.0):
                        text = (api.GetGumpContents(0x554B87F3) or "").replace("\r", "\n")
                        # A marked rune's row shows its name after 'Rune N:'; unmarked rows don't.
                        for m in re.finditer(r'[Rr]une\s*(\d{1,2})\s*:?\s*([^\n]*)', text):
                                num = int(m.group(1))
                                rest = m.group(2).strip()
                                # 'rest' must be a name, not just the next 'Rune N:' label
                                if 1 <= num <= 16 and rest and not re.match(r'[Rr]une\s*\d', rest):
                                        slots.add(num)
        except Exception as e:
                api.SysMsg(f"Rune scan failed for {debug_name or 'book'}: {e}", 48)
        finally:
                try:
                        api.CloseGump(0x554B87F3)
                except Exception:
                        pass
                api.Pause(1.0)

        _marked_rune_cache[key] = slots
        if slots:
                api.SysMsg(f"Rune scan: {debug_name or 'book'} has {len(slots)} marked rune(s): {sorted(slots)}.", 65)
        else:
                api.SysMsg(f"Rune scan: no marked runes read from {debug_name or 'book'}; assuming all HUNTING_MARKED_RUNES_PER_BOOK runes are marked (fallback).", 48)
        return slots


def GetHuntingSpotList(books):
        """Rotation list of global spot indices for the given 'Hunting ...' books.
        Rotates over exactly the runes the gump scan found marked (all 1-16 in the
        current setup); unmarked runes are never used."""
        spots = []
        for b, book in enumerate(books):
                bookText = GetItemFullText(book)
                m2 = re.search(r'(hunting\s*[a-z0-9_-]*)', bookText, re.IGNORECASE)
                name = m2.group(1).strip() if m2 else f"Hunting Book #{b + 1}"
                slots = GetMarkedRuneSlots(book, name)
                if not slots:
                        # scan found nothing -> assume the configured number of runes are marked (1..N)
                        n_cfg = max(1, int(HUNTING_MARKED_RUNES_PER_BOOK))
                        slots = set(range(1, min(n_cfg, 16) + 1))
                for num in sorted(slots):
                        spots.append(b * 16 + num)
        return spots


def HuntingSpotForUse(n, books):
        """Global spot index for the n-th (0-based) deploy into 'Hunting ...' books.

        Dynamically scans each book's gump and rotates over exactly the marked
        runes (all 1-16 in the current setup); unmarked runes are never used."""
        spots = GetHuntingSpotList(books)
        if not spots:
                api.SysMsg("Rune scan: no usable marked runes found. Mark a spot in your hunting book.", 48)
                return 1
        return spots[int(n) % len(spots)]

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

def HandleCombatOverweightRecall(instance, force=False):
        """When a combat character reaches >= 90% max weight, recalls home and unloads gold into GoldBag.
        force=True bypasses the weight check (emergency pet-frenzy break)."""
        if not force and not IsOverweightThreshold(0.90):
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
                # We're home: any memorized fight/loot positions from the hunting
                # area are stale now - forget them. Roles that track death spots
                # expose ForgetCorpseMemory() (Mage is the only one today). This
                # also stops the dead-mob watch from re-queueing vanished mobs'
                # old positions as unreachable corpses once we're far away.
                forget = getattr(instance, "ForgetCorpseMemory", None)
                if callable(forget):
                        forget()
                PathfindToHomeCoord(timeout_sec=25.0)
                if not AtHomeUnloadSpot():
                        api.SysMsg("Combat: NOT on the exact home unload spot - nothing unloaded; standing by at home.", 33)
                        if hasattr(instance, 'combatWaitingAtHome'):
                                instance.combatWaitingAtHome = True
                        return True
                UnloadGoldFromBackpack(bp, GoldBag, max_passes=4)
                CutHidesToLeather(max_cuts=200, store=False)   # cut every remaining hide at home (leaves leather in pack)
                OffloadLeatherToBag(bp)                        # move all cut leather (0x1081) into the dedicated Leather Bag
                OffloadFoodToFridge(bp)                         # meat & apples -> Fridge (home only)
                FeedPetIfNeeded(instance, at_home=True)         # feed the pet NOW - fridge is only reachable in this window
        
                if ENABLE_HUNTING_RUNEBOOK_RECALL:
                        huntingBooks = GetHuntingRunebooks()
                        if huntingBooks:
                                # use-count based rotation; HuntingSpotForUse scans the books for
                                # marked runes (all 1-16) and never uses unmarked ones
                                spot = HuntingSpotForUse(getattr(instance, 'current_hunting_rune_index', 0), huntingBooks)
                                instance.current_hunting_rune_index = getattr(instance, 'current_hunting_rune_index', 0) + 1
                                if hasattr(instance, 'current_hunting_spot_label'):
                                        api.SysMsg(f"Combat: Recalling to {instance.current_hunting_spot_label}...", 65)
                                else:
                                        api.SysMsg(f"Combat: Recalling to hunting spot #{spot}...", 65)
                                RecallToHuntingSpot(instance, spot, requiredMana=20)
                                if hasattr(instance, 'combatWaitingAtHome'):
                                        instance.combatWaitingAtHome = False
                                return True
        
                if hasattr(instance, 'combatWaitingAtHome'):
                        instance.combatWaitingAtHome = True
                if ENABLE_HUNTING_RUNEBOOK_RECALL:
                        api.SysMsg("Combat: Gold unloaded at home. Standing by - no 'Hunting ...' runebook in backpack.", 33)
                else:
                        api.SysMsg("Combat: Gold unloaded at home. Standing by (Hunting runebook recall not yet enabled).", 65)
        else:
                api.SysMsg("Combat: Recall home FAILED - will retry on the next tick.", 33)
                return False
        return True


# --- Durability / repair cycle ---
# Equipped gear with durability < 10 is recalled home, unequipped and dropped in
# RepairBag. The Blacksmith repairs it (tool -> crafting gump -> Repair
# Item button 42 -> target) and files it in RefurbishedBag, where the
# owner re-equips it (checked every 60s). See Class_Blacksmith.HandleRepairCycle.
# Only slots whose items can wear out. Indestructible (no durability):
# Bracelet, Back, Earrings, Footwear, Ring, Robe, Shirt, Skirt, Sleeves, Talisman.
# Names are the API's (TazUO Utility.GetItemLayer): Head->Helmet, Chest->Torso,
# Leggings->Pants, Footwear->Shoes, Sleeves->Arms, Back->Cloak, Sash/Belt->Waist.
EQUIP_LAYERS = ["TwoHanded", "OneHanded", "Helmet", "Neck", "Torso", "Gloves", "Pants", "Waist"]
repair_pending_serials = set()   # serials dropped in the repair bag, awaiting refurbishment


def GetItemDurability(item):
        """Current durability of an item, parsed from its OPL text.
        TazUO tooltip format is 'Durability 45 / 255' (NO colon - see
        tazuo.org/wiki/durability-gump). Requests the OPL first
        (NameAndProps returns name-only until the server replies), waits,
        re-fetches the item, then parses. Returns None when the OPL has no
        durability line (item is not durable)."""
        if item is None:
            return None
        serial = getattr(item, "Serial", 0)
        if serial:
            RequestItemOPL(serial)
            api.Pause(0.35)
            item = FindObjectSafe(serial) or item
        m = re.search(r"Durability:?\s*(\d+)\s*/\s*(\d+)",
                      GetItemFullText(item, preserve_newlines=True))
        return int(m.group(1)) if m else None


def GetEquippedItems():
        """All currently worn items, one per equip layer (deduped by serial)."""
        seen, out = set(), []
        for layer in EQUIP_LAYERS:
            item = FindLayerItem(layer)
            if item and getattr(item, "Serial", 0) and item.Serial not in seen:
                seen.add(item.Serial)
                out.append(item)
        return out


def HandleWornEquipment(check_interval=60.0, threshold=10):
        """Throttled durability scan. Any equipped item with durability < threshold:
        recall home, unequip it, drop it in the repair bag, and remember its serial
        so CheckRefurbishedBag() can re-equip it once the Blacksmith repairs it.
        Returns True when something was sent for repair."""
        if not CheckTimer('wornEquipTimer'):
            return False
        SetTimer('wornEquipTimer', check_interval)
        worn = []
        for layer in EQUIP_LAYERS:
            it = FindLayerItem(layer)
            if it is None:
                continue
            d = GetItemDurability(it)
            if d is not None and d < threshold:
                worn.append((layer, it))
        scan_parts = []
        for layer in EQUIP_LAYERS:
            it = FindLayerItem(layer)
            scan_parts.append(f"{layer}={GetItemDurability(it) if it else '-'}")
        api.SysMsg("[Repair] Durability scan: " + ", ".join(scan_parts), 48)
        if not worn:
            return False
        api.SysMsg(f"[Repair] {len(worn)} item(s) below durability {threshold} - recalling home...", 33)
        if not RecallHomeUsingBook():
            return False
        # Recall lands outside the house - walk into the drop-off (bag range)
        # before unloading, or MoveItem fails out of range.
        PathfindToHomeCoord(timeout_sec=25.0)
        if not AtHomeUnloadSpot():
            api.SysMsg("[Repair] NOT on the home unload spot - will retry next scan.", 33)
            return False
        for layer, it in worn:
            UnEquipItemSafe(it.Serial)
            api.Pause(0.5)
            api.MoveItem(it.Serial, RepairBag, 1)
            repair_pending_serials.add(it.Serial)
            api.Pause(0.5)
            api.SysMsg(f"[Repair] {layer}: {it.Serial} -> repair bag", 65)
        return True


def CheckRefurbishedBag(check_interval=60.0):
        """Every 60s: pull any repaired item (serials remembered by
        HandleWornEquipment) out of the refurbished bag and equip it."""
        if not CheckTimer('refurbishedTimer'):
            return
        SetTimer('refurbishedTimer', check_interval)
        if not repair_pending_serials:
            return
        bp = GetBackpack()
        for it in GetAllContainerItems(RefurbishedBag):
            if it.Serial in repair_pending_serials:
                api.MoveItem(it.Serial, bp, 1)
                api.Pause(0.5)
                EquipItemSafe(it.Serial)
                repair_pending_serials.discard(it.Serial)
                api.SysMsg(f"[Repair] Refurbished item re-equipped: {it.Serial}", 65)


def RepairToolForItem(item):
        """(tool graphic, supply bag serial) for the item's craft: bows/crossbows
        -> Fletcher's Tool, metal (platemail/weapons/shields) -> Tongs, else
        (cloth/leather) -> Sewing Kit. Classified from the item's OPL name text."""
        name = GetItemFullText(item, preserve_newlines=True).lower()
        if "bow" in name or "crossbow" in name:
            return fletchingToolItemID, FletchingToolBag
        if any(k in name for k in ("platemail", "chainmail", "ringmail", "axe", "sword",
                                   "mace", "dagger", "hammer", "spear", "shield", "war fork",
                                   "halberd", "katana", "kryss", "scimitar")):
            return tongsItemID, SmithHammerBag
        return sewingKitItemID, SewingKitBag


def RepairItem(item):
        """Repair one item already in the backpack: open its craft menu with the
        correct tool, click Repair Item (42), target the item. Caller moves the
        item into RefurbishedBag afterwards."""
        tool_id, supply_bag = RepairToolForItem(item)
        tool = api.FindType(tool_id, GetBackpack())
        if not tool:
            spare = api.FindType(tool_id, supply_bag)
            if spare:
                api.MoveItem(spare.Serial, GetBackpack(), 1)
                api.Pause(0.8)
                tool = api.FindType(tool_id, GetBackpack())
        if not tool:
            api.SysMsg(f"[Repair] No tool ({hex(tool_id)}) for {item.Serial} - skipping", 33)
            return False
        api.CancelTarget()
        api.UseObject(tool.Serial)
        if not api.WaitForGump(craftingGumpID, 3.0):
            return False
        api.ReplyGump(CRAFT_REPAIR_ITEM_BUTTON, craftingGumpID)
        api.Pause(0.5)
        if hasattr(api, "WaitForTarget"):
            api.WaitForTarget(timeout=3.0)
        else:
            api.Pause(1.0)
        api.Target(item.Serial)
        api.Pause(1.5)
        if api.HasGump(craftingGumpID):
            api.CloseGump(craftingGumpID)
        return True
