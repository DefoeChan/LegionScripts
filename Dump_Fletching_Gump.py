# ============================================================
# Dump_Fletching_Gump.py  (one-shot helper)
#
# Same trick as Dump_Tailoring_Gump.py / Dump_Blacksmithing_Gump.py,
# but for FLETCHING: dumps the fletching crafting gump layout to
# fletching_gump_dump.txt so the category / item button IDs can be
# extracted for fletching automation.
#
# Tool: FLETCHER'S TOOL (Data_Items.fletchingToolItemID 0x1022) - FindType
# in backpack -> UseObject -> WaitForGump(craftingGumpID 0x38920ABD).
# The fletching tool bag (Data_Items.fletchingToolBagSerial) is also
# searched if it is carried inside the backpack.
#
# SAFE: it only ever clicks CATEGORY buttons (every 7th: 1, 8,
# 15, ...) and never the known ITEM buttons, so nothing is
# crafted and no materials are used.
#
# Built-in safety nets:
#  - the fletcher's tool is searched ONLY in the backpack and in
#    the fletching tool bag IF that bag is carried in the
#    backpack (no global search -> no "must be in your pack" errors)
#  - the real gump id is DISCOVERED at runtime by diffing
#    GetAllGumps() before/after using the fletcher's tool, in case the
#    fletching menu is not 0x38920ABD on this shard
#  - FALLBACK: if the script can't open the gump itself, it
#    asks you in-game to double-click the fletcher's tool IN YOUR
#    BACKPACK and waits 20s - it will pick up whatever opens
#
# Usage: put the fletcher's tool in the backpack (or in the fletching
# tool bag that is in the backpack), run this script once.
# Output: fletching_gump_dump.txt next to this script.
# ============================================================

import API
import time
import traceback
import os

try:
    from _Data.Data_Items import craftingGumpID as CRAFT_GUMP, fletchingToolItemID as TOOL_GRAPHIC, fletchingToolBagSerial as FLETCHING_BAG
except Exception:
    CRAFT_GUMP = 0x38920ABD
    TOOL_GRAPHIC = 0x1022
    FLETCHING_BAG = 0x409F795C

# Buttons that must NEVER be clicked on the FLETCHING menu.
# (Same gump grid as blacksmithing: 21 = "MAKE LAST" actually
# crafts - exclude it; 0 = EXIT. The dump only clicks category
# buttons every 7th: 1, 8, 15, ...)
ITEM_BUTTONS = {0, 21}

# Category probes: every 7th button (same grid as the tailoring
# / tinkering dumps), minus the known item buttons.
CATEGORY_BUTTONS = [b for b in range(1, 200, 7) if b not in ITEM_BUTTONS]

OUT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fletching_gump_dump.txt")

SKILL_GUMP = CRAFT_GUMP   # may be replaced by runtime discovery
_seen_views = set()
_done = 0


def log(msg):
    line = time.strftime("[%H:%M:%S] ") + str(msg)
    try:
        with open(OUT_PATH, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass
    try:
        print(line)
    except Exception:
        pass


def get_backpack_serial():
    for candidate in (getattr(API, "Backpack", None), getattr(API.Player, "Backpack", None)):
        if candidate:
            serial = candidate.Serial if hasattr(candidate, "Serial") else candidate
            if serial and int(serial) > 0:
                return int(serial)
    return None


def backpack_children(bp):
    """Serials of items directly inside the backpack (the bags it carries)."""
    out = set()
    try:
        for it in (API.ItemsInContainer(bp) or []):
            s = getattr(it, "Serial", None) or getattr(it, "serial", None)
            if s:
                out.add(int(s))
    except Exception as e:
        log("ItemsInContainer failed: " + str(e))
    return out


def find_tool():
    """Fletcher's tool ONLY where it can be used: backpack, or the fletching
    tool bag if that bag is itself carried in the backpack."""
    bp = get_backpack_serial()
    containers = [("backpack", bp)] if bp else []
    children = backpack_children(bp) if bp else set()
    if FLETCHING_BAG:
        if children and int(FLETCHING_BAG) not in children:
            log("fletchingToolBag " + hex(int(FLETCHING_BAG)) + " NOT carried in backpack - skipping")
        else:
            containers.append(("fletchingToolBag", int(FLETCHING_BAG)))
    if not containers:
        log("no backpack serial available - cannot search")
    for label, cid in containers:
        try:
            items = API.FindTypeAll(TOOL_GRAPHIC, cid) or []
        except Exception as e:
            log("FindTypeAll fletcher's tool in " + label + " failed: " + str(e))
            items = []
        if items:
            it = items[0]
            log("fletcher's tool found in " + label)
            return it.Serial if hasattr(it, "Serial") else it
    log("no fletcher's tool found in backpack / carried bags")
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
    """Poll until 0x38920ABD opens OR any brand-new gump id appears.
    Sets SKILL_GUMP to the id to work with."""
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
            log("discovered gump id(s): " + ", ".join(hex(i) for i in new))
            SKILL_GUMP = new[0]
            return True
        API.Pause(0.3)
    return False


def open_tool_gump(tool_ser):
    global SKILL_GUMP
    SKILL_GUMP = CRAFT_GUMP
    API.CancelTarget()
    before = set(get_all_gump_ids())
    API.UseObject(tool_ser)
    API.Pause(0.4)
    return wait_for_new_gump(before, 5.0)


def manual_fallback():
    """Ask the user to double-click the fletcher's tool in the backpack."""
    API.SysMsg("[Dump] fletching: double-click your FLETCHER'S TOOL IN YOUR BACKPACK now (20s)", 33)
    log("waiting up to 20s for manual gump open...")
    before = set(get_all_gump_ids())
    if wait_for_new_gump(before, 20.0):
        log("gump opened manually")
        return True
    log("FAIL: fletching gump never opened")
    return False


def main():
    global _done
    with open(OUT_PATH, "w", encoding="utf-8", errors="replace") as f:
        f.write("Fletching gump dump - " + time.strftime("%Y-%m-%d %H:%M:%S") + "\n")
        f.write("expected gump: " + hex(CRAFT_GUMP) + ", tool: fletcher's tool " + hex(TOOL_GRAPHIC) + "\n")
        f.write("excluded item buttons (never clicked): " + ", ".join(str(b) for b in sorted(ITEM_BUTTONS)) + "\n")
    log("dump started")

    tool = find_tool()
    if tool is None:
        log("fletcher's tool not found in backpack - falling back to manual open")
    ok = (tool is not None and open_tool_gump(tool)) or (tool is None and False)
    if tool is not None and not ok:
        log("gump did not open via UseObject - falling back to manual open")
        ok = manual_fallback()
    elif tool is None:
        ok = manual_fallback()
    if not ok:
        API.SysMsg("Fletching gump dump: no gump opened.", 33)
        return
    log("fletching gump opened (id " + hex(SKILL_GUMP) + ")")

    # root view
    txt = gump_dump_text()
    with open(OUT_PATH, "a", encoding="utf-8", errors="replace") as f:
        f.write("\n===== FLETCHING ROOT =====\n" + txt + "\n")
    _seen_views.add(hash(txt))
    _done += 1
    log("root gump dumped")

    # category probes: close, reopen, click category, compare
    for cat in CATEGORY_BUTTONS:
        try:
            API.CloseGump(SKILL_GUMP)
        except Exception:
            pass
        API.Pause(0.3)
        if tool is not None and not open_tool_gump(tool):
            if not manual_fallback():
                log("category " + str(cat) + ": could not reopen gump - aborting")
                break
        elif tool is None and not manual_fallback():
            log("category " + str(cat) + ": could not reopen gump - aborting")
            break
        before = gump_dump_text()
        API.ReplyGump(cat, SKILL_GUMP)
        API.Pause(0.8)
        if not API.WaitForGump(SKILL_GUMP, 3.0):
            log("category " + str(cat) + ": gump closed - aborting remaining categories")
            break
        after = gump_dump_text()
        if hash(after) == hash(before):
            continue  # not a category button
        if hash(after) in _seen_views:
            continue
        _seen_views.add(hash(after))
        _done += 1
        with open(OUT_PATH, "a", encoding="utf-8", errors="replace") as f:
            f.write("\n===== FLETCHING CATEGORY " + str(cat) + " =====\n" + after + "\n")
        log("category " + str(cat) + " dumped (" + str(_done) + " views so far)")
        API.SysMsg("Fletching dump: category " + str(cat) + "...", 62)

    try:
        API.CloseGump(SKILL_GUMP)
    except Exception:
        pass
    log("dump complete - " + str(_done) + " views written")
    API.SysMsg("Fletching dump complete -> fletching_gump_dump.txt", 62)


try:
    main()
except Exception:
    try:
        log("EXCEPTION:\n" + traceback.format_exc())
        API.SysMsg("Fletching gump dump crashed - see fletching_gump_dump.txt", 33)
    except Exception:
        pass
