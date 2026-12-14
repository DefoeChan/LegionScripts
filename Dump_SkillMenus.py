# ============================================================
# Dump_SkillMenus.py  (one-shot helper, v2 - self-diagnosing)
#
# Dumps the Crossroads crafting gump layouts for FOUR skills in
# one run, so their item / category button IDs can be extracted
# for automation:
#   - BLACKSMITHING (use Tongs - crafted item, kept in smithHammerBag)
#   - CARPENTRY     (use a Draw Knife - Data_Items.drawKnifeItemID)
#   - FLETCHING     (use a Fletcher's Tool - Data_Items.fletchingToolItemID)
#   - COOKING       (use a Skillet - Data_Items.SKILLET_ID 0x097F)
#
# Same trick as Dump_Tailoring_Gump.py / Dump_Tinkering_Gump.py.
# The earlier blacksmithing failure was a wrong tool graphic
# (tongs are Data_Items.tongsItemID 0x0FBB, same as Role_Blacksmith
# uses: FindType -> UseObject -> WaitForGump(craftingGumpID)).
# As a safety net the real gump id is still DISCOVERED at runtime
# by diffing GetAllGumps() before/after using the tool.
# The root view is dumped, then
# every CATEGORY button probe (every 7th button: 1, 8, 15...)
# is clicked and dumped so sub-menus are captured too.
#
# SAFE: it only ever clicks CATEGORY buttons and explicitly
# EXCLUDES every known ITEM button (cook ribs 22, tinker tool 23,
# cook/draw knife 37, sewing kit 44, tongs 86, pickaxe 114,
# skillet 128, fletching tool 142, scribe pen 156) - nothing is
# crafted and no materials are used.
#
# FALLBACK: if a tool isn't found (or its gump doesn't open),
# the script prompts you in-game to open the menu manually
# (double-click the tool / hearth) and waits 20s for the gump.
#
# Usage: run once on the BLACKSMITH character (hammer + draw
# knife + fletching tool in backpack or their dedicated bags),
# standing near the house hearth (the skillet pass wants raw
# ingredients nearby, though the dump only clicks categories).
# Output: skill_menus_gump_dump.txt next to this script.
# ============================================================

import API
import time
import traceback

# --- config from Data_Items (with hard fallbacks) ------------- #
try:
    from _Data.Data_Items import (
        craftingGumpID as CRAFT_GUMP,
        drawKnifeItemID as DRAW_KNIFE_GRAPHIC,
        fletchingToolItemID as FLETCH_TOOL_GRAPHIC,
        carpentryToolBagSerial as CARPENTRY_BAG,
        fletchingToolBagSerial as FLETCH_BAG,
        smithHammerBagSerial as SMITH_BAG,
        tongsItemID as TONGS_GRAPHIC,
        SKILLET_ID as SKILLET_GRAPHIC,
        SKILLET_BAG,
    )
except Exception:
    CRAFT_GUMP = 0x38920ABD
    DRAW_KNIFE_GRAPHIC = 0x10E4
    FLETCH_TOOL_GRAPHIC = 0x1022
    CARPENTRY_BAG = 0x409F7963
    FLETCH_BAG = 0x409F795C
    SMITH_BAG = 0x40961EE5
    TONGS_GRAPHIC = 0x0FBB
    SKILLET_GRAPHIC = 0x097F
    SKILLET_BAG = 0x40B633EF

# Blacksmithing tool is TONGS (Data_Items.tongsItemID 0x0FBB,
# crafted via tinkering, stored in the smith hammer bag) - same
# tool Role_Blacksmith uses to open the 0x38920ABD crafting gump.
# Hammer graphics kept only as last-resort fallbacks:
BLACKSMITH_TOOL_GRAPHICS = [TONGS_GRAPHIC, 0x13E7, 0x0E84]

# Item buttons that CRAFT something - never click these.
ITEM_BUTTONS = {0, 22, 23, 37, 44, 86, 114, 128, 142, 156}

# Category probes: every 7th button (id % 7 == 1), same grid as
# the tailoring / tinkering dumps.
CATEGORY_BUTTONS = [b for b in range(1, 200, 7) if b not in ITEM_BUTTONS]

# Gump id actually opened for the CURRENT skill. Discovered at
# runtime via GetAllGumps() diffing (menus may not all share
# Data_Items.craftingGumpID on this shard).
SKILL_GUMP = CRAFT_GUMP

OUT_PATH = None  # set at runtime, next to this script
_seen_views = set()   # PacketGumpText hashes already dumped (per file)
_done = 0


def log(msg):
    try:
        line = time.strftime("%H:%M:%S ") + msg + "\n"
        with open(OUT_PATH, "a", encoding="utf-8") as f:
            f.write(line)
    except Exception:
        pass


def get_backpack_serial():
    try:
        for candidate in (getattr(API, "Backpack", None), getattr(API.Player, "Backpack", None)):
            if candidate:
                return API.Serial(candidate) if not isinstance(candidate, int) else candidate
    except Exception as e:
        log("get_backpack_serial failed: " + str(e))
    return None


def backpack_children(bp):
    """Serials of items directly inside the backpack (the bags it carries)."""
    out = set()
    try:
        for it in (API.ItemsInContainer(bp) or []):
            s = getattr(it, "Serial", None)
            if s is None:
                s = getattr(it, "serial", None)
            if s:
                out.add(int(s))
    except Exception as e:
        log("ItemsInContainer failed: " + str(e))
    return out


def find_tool(graphics, bags):
    """Find the tool graphic ONLY where it can actually be used: the
    backpack, or a dedicated bag that is itself carried in the backpack.
    NO global search - an item in a house container / on the ground makes
    UseObject fail with 'That must be in your pack for you to use it.'"""
    bp = get_backpack_serial()
    containers = [("backpack", bp)] if bp else []
    children = backpack_children(bp) if bp else set()
    for bag in bags:
        if not bag:
            continue
        if children and int(bag) not in children:
            log(hex(bag) + " is NOT carried in the backpack - skipping its contents")
            continue
        containers.append((hex(bag), bag))
    if not containers:
        log("no backpack serial available - cannot search")
    for graphic in graphics:
        for label, cid in containers:
            try:
                items = API.FindTypeAll(graphic, cid) or []
            except Exception as e:
                log("FindTypeAll " + hex(graphic) + " in " + label + " failed: " + str(e))
                items = []
            if items:
                log(hex(graphic) + " found in " + label)
                try:
                    return API.Serial(items[0])
                except Exception:
                    return items[0]
    log("none of " + ", ".join(hex(g) for g in graphics) + " found in backpack/carried bags")
    return None


def gump_dump_text():
    parts = []
    try:
        parts.append("-- GetGumpContents --")
        parts.append(API.GetGumpContents(SKILL_GUMP) or "(empty)")
    except Exception as e:
        parts.append("-- GetGumpContents failed: " + str(e) + " --")
    try:
        g = API.GetGump(SKILL_GUMP)
        raw = getattr(g, "PacketGumpText", None) if g is not None else None
        parts.append("-- PacketGumpText --")
        parts.append(raw if raw else "(empty)")
    except Exception as e:
        parts.append("-- GetGump failed: " + str(e) + " --")
    return "\n".join(parts)


def get_all_gump_ids():
    """Ids of all currently open gumps (best effort across attr names)."""
    ids = []
    try:
        for g in (API.GetAllGumps() or []):
            for attr in ("ID", "GumpID", "Id", "id", "Serial"):
                v = getattr(g, attr, None)
                if isinstance(v, int):
                    ids.append(v)
                    break
    except Exception as e:
        log("GetAllGumps failed: " + str(e))
    return ids


def wait_for_new_gump(before, timeout):
    """Poll until the known craft gump opens OR a brand-new gump id
    appears. Sets SKILL_GUMP to the id to work with."""
    global SKILL_GUMP
    deadline = time.time() + timeout
    while time.time() < deadline:
        if API.WaitForGump(CRAFT_GUMP, 0.3):
            SKILL_GUMP = CRAFT_GUMP
            return True
        try:
            new = [i for i in get_all_gump_ids() if i not in before]
        except Exception:
            new = []
        if new:
            log("discovered gump ids: " + ", ".join(hex(i) for i in new))
            SKILL_GUMP = new[0]
            return True
        API.Pause(0.3)
    return False


def use_and_wait(ser, timeout=5.0):
    API.CancelTarget()
    before = set(get_all_gump_ids())
    API.UseObject(ser)
    API.Pause(0.4)
    return wait_for_new_gump(before, timeout)


def manual_fallback(skill_name, tool_ser):
    """Last resort: ask the user to open the menu manually."""
    API.SysMsg("[Dump] " + skill_name + ": gump did not open - double-click your "
               + skill_name + " tool IN YOUR BACKPACK NOW (20s)", 33)
    log(skill_name + ": waiting up to 20s for manual gump open...")
    before = set(get_all_gump_ids())
    if wait_for_new_gump(before, 20.0):
        log(skill_name + ": gump opened manually")
        return True
    log("FAIL: " + skill_name + " gump never opened - skipping")
    return False


def dump_skill(name, tool_ser, reopen):
    """Dump root + all category views for one skill menu."""
    global _done, SKILL_GUMP
    SKILL_GUMP = CRAFT_GUMP
    log("=" * 50)
    log("SKILL: " + name.upper())
    if tool_ser is None:
        log(name + ": tool not found in backpack - please open the menu manually")
        if not manual_fallback(name, None):
            return
    else:
        if not use_and_wait(tool_ser):
            if not manual_fallback(name, tool_ser):
                return
    log(name + ": craft gump opened")

    # root view
    txt = gump_dump_text()
    key = hash(txt)
    if key not in _seen_views:
        _seen_views.add(key)
        _done += 1
        with open(OUT_PATH, "a", encoding="utf-8") as f:
            f.write("\n===== " + name.upper() + " ROOT =====\n" + txt + "\n")
        log(name + ": root gump dumped")

    # category probes: close, reopen, click category, compare
    for cat in CATEGORY_BUTTONS:
        try:
            API.CloseGump(SKILL_GUMP)
        except Exception:
            pass
        API.Pause(0.3)
        if not reopen():
            log("category " + str(cat) + ": could not reopen gump - aborting remaining categories")
            return
        before = gump_dump_text()
        API.ReplyGump(cat, SKILL_GUMP)
        API.Pause(0.8)
        if not API.WaitForGump(SKILL_GUMP, 3.0):
            log("category " + str(cat) + ": gump closed - aborting remaining categories")
            return
        after = gump_dump_text()
        if hash(after) == hash(before):
            continue  # not a category button
        key = hash(after)
        if key in _seen_views:
            continue
        _seen_views.add(key)
        _done += 1
        with open(OUT_PATH, "a", encoding="utf-8") as f:
            f.write("\n===== " + name.upper() + " CATEGORY " + str(cat) + " =====\n" + after + "\n")
        log("category " + str(cat) + " dumped (" + str(_done) + " new views so far)")

    try:
        API.CloseGump(SKILL_GUMP)
    except Exception:
        pass


def main():
    global OUT_PATH
    import os
    OUT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "skill_menus_gump_dump.txt")
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        f.write("Skill menu gump dump - " + time.strftime("%Y-%m-%d %H:%M:%S") + "\n")
        f.write("gump id: " + hex(CRAFT_GUMP) + " (shared by all Crossroads crafting menus)\n")
        f.write("excluded item buttons (never clicked): " + ", ".join(str(b) for b in sorted(ITEM_BUTTONS)) + "\n")

    # 1) Blacksmithing - tongs, search backpack + smith hammer bag
    smith_tool = find_tool(BLACKSMITH_TOOL_GRAPHICS, [SMITH_BAG])
    dump_skill("blacksmithing", smith_tool,
               lambda: use_and_wait(smith_tool) if smith_tool else manual_fallback("blacksmithing", None))

    # 2) Carpentry - draw knife, search backpack + carpentry tool bag
    carp_tool = find_tool([DRAW_KNIFE_GRAPHIC], [CARPENTRY_BAG])
    dump_skill("carpentry", carp_tool,
               lambda: use_and_wait(carp_tool) if carp_tool else manual_fallback("carpentry", None))

    # 3) Fletching - fletching tool, search backpack + fletching tool bag
    fletch_tool = find_tool([FLETCH_TOOL_GRAPHIC], [FLETCH_BAG])
    dump_skill("fletching", fletch_tool,
               lambda: use_and_wait(fletch_tool) if fletch_tool else manual_fallback("fletching", None))

    # 4) Cooking - the skillet (0x097F, kept in backpack + skillet bag)
    cook_tool = find_tool([SKILLET_GRAPHIC], [SKILLET_BAG])
    dump_skill("cooking", cook_tool,
               lambda: use_and_wait(cook_tool) if cook_tool else manual_fallback("cooking", None))

    log("dump complete - " + str(_done) + " category views written")
    API.SysMsg("Skill menu dump complete -> skill_menus_gump_dump.txt", 62)


try:
    main()
except Exception:
    try:
        log("EXCEPTION:\n" + traceback.format_exc())
        API.SysMsg("Skill menu dump crashed - see skill_menus_gump_dump.txt", 33)
    except Exception:
        pass
