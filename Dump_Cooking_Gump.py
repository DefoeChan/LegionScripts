# ============================================================
# Dump_Cooking_Gump.py  (one-shot helper)
#
# Same trick as Dump_Tailoring_Gump.py / Dump_Carpentry_Gump.py,
# but for COOKING: dumps the cooking gump layout to
# cooking_gump_dump.txt so the button IDs can be extracted for
# cooking automation.
#
# Tool: SKILLET (Data_Items.SKILLET_ID 0x097F) - the cook gump
# (shared crafting gump 0x38920ABD) ONLY opens when the character
# carries BOTH the skillet AND some food. This script therefore
# checks for a cut of raw ribs (0x09F1) in the backpack and, if
# missing, asks you to put one in (30s wait).
# The skillet bag (Data_Items.SKILLET_BAG 0x40B633EF) is also
# searched if it is carried inside the backpack.
#
# SAFETY - the cooking gump is NOT read-only like the craft menus:
#  - known live buttons are NEVER clicked: 0 EXIT, 21 MAKE LAST,
#    37 COOK (really cooks!), 42/49/63 repair/mark/enhance.
#    NOTE: button 22 IS a category here (Grill/Barbecue area) - the
#    root dump of 2026-12-14 proved it sits in the left column, so
#    it is NOT excluded.
#  - probes are DISCOVERED from the gump text at runtime and only
#    LEFT-COLUMN buttons (x <= 50, the category rail) are ever
#    clicked; item/notice-area buttons are never touched, so no
#    food is consumed.
#
# Built-in safety nets:
#  - the skillet is searched ONLY in the backpack and in the
#    skillet bag IF that bag is carried in the backpack
#    (no global search -> no "must be in your pack" errors)
#  - the real gump id is DISCOVERED at runtime by diffing
#    GetAllGumps() before/after using the skillet
#  - FALLBACK: if the script can't open the gump itself, it asks
#    you in-game to double-click the SKILLET IN YOUR BACKPACK and
#    waits 20s - it will pick up whatever opens
#
# Usage: have a skillet AND a cut of raw ribs in the backpack,
# run this script once.
# Output: cooking_gump_dump.txt next to this script.
# ============================================================

import API
import time
import traceback
import os

try:
    from _Data.Data_Items import craftingGumpID as CRAFT_GUMP, SKILLET_ID as TOOL_GRAPHIC, SKILLET_BAG as SKILLET_BAG_ID
except Exception:
    CRAFT_GUMP = 0x38920ABD
    TOOL_GRAPHIC = 0x097F
    SKILLET_BAG_ID = 0x40B633EF

RAW_FOOD_ID = 0x09F1   # cut of raw ribs - needed in the backpack or the gump won't open

# Buttons that must NEVER be clicked on the COOKING gump.
# 22 is NOT in here: the root dump shows it is a left-column
# category button (Training.py's COOK_GUMP_SELECT_BTN=22 is the
# same button id reused inside the item/selection view).
EXCLUDED = {0, 21, 37, 42, 49, 63}

OUT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cooking_gump_dump.txt")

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
            try:
                return int(serial)
            except Exception:
                pass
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
    """Skillet ONLY where it can be used: backpack, or the skillet bag if
    that bag is itself carried in the backpack."""
    bp = get_backpack_serial()
    containers = [("backpack", bp)] if bp else []
    children = backpack_children(bp) if bp else set()
    if SKILLET_BAG_ID:
        if children and int(SKILLET_BAG_ID) not in children:
            log("skilletBag " + hex(int(SKILLET_BAG_ID)) + " NOT carried in backpack - skipping")
        else:
            containers.append(("skilletBag", int(SKILLET_BAG_ID)))
    if not containers:
        log("no backpack serial available - cannot search")
    for label, cid in containers:
        try:
            items = API.FindTypeAll(TOOL_GRAPHIC, cid) or []
        except Exception as e:
            log("FindTypeAll skillet in " + label + " failed: " + str(e))
            items = []
        if items:
            it = items[0]
            log("skillet found in " + label)
            return it.Serial if hasattr(it, "Serial") else it
    log("no skillet found in backpack / carried bags")
    return None


def ensure_food(wait_s=30):
    """The cook gump only opens with food carried. Check the backpack for a
    cut of raw ribs; if missing, ask the user and poll for up to wait_s."""
    bp = get_backpack_serial()
    def have_food():
        try:
            return bool(bp and API.FindType(RAW_FOOD_ID, bp))
        except Exception:
            return False
    if have_food():
        log("raw ribs found in backpack")
        return True
    API.SysMsg("[Dump] cooking: put a CUT OF RAW RIBS in your backpack (30s)...", 33)
    log("waiting up to " + str(wait_s) + "s for raw ribs in backpack...")
    deadline = time.time() + wait_s
    while time.time() < deadline:
        if have_food():
            log("raw ribs appeared in backpack")
            return True
        API.Pause(0.5)
    log("no raw ribs in backpack after wait - trying anyway")
    return False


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


def left_column_buttons(view_text):
    """SAFE probe candidates: only LEFT-COLUMN (x <= 50) buttons, i.e. the
    category rail. Item / notice / action buttons (x >= 165) are excluded so
    nothing can trigger cooking. Known live buttons are excluded too."""
    ids = []
    for line in view_text.splitlines():
        line = line.strip()
        if not line.startswith("button "):
            continue
        parts = line.split()
        if len(parts) < 8:
            continue
        try:
            x = int(parts[1])
            bid = int(parts[7])
        except Exception:
            continue
        if x <= 50 and bid not in EXCLUDED and bid not in ids:
            ids.append(bid)
    ids.sort()
    return ids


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
    """Poll until the crafting gump opens OR any brand-new gump id appears.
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
    """Ask the user to double-click the skillet in the backpack."""
    API.SysMsg("[Dump] cooking: double-click your SKILLET IN YOUR BACKPACK now (20s)", 33)
    log("waiting up to 20s for manual gump open...")
    before = set(get_all_gump_ids())
    if wait_for_new_gump(before, 20.0):
        log("gump opened manually")
        return True
    log("FAIL: cooking gump never opened")
    return False


def main():
    global _done
    with open(OUT_PATH, "w", encoding="utf-8", errors="replace") as f:
        f.write("Cooking gump dump - " + time.strftime("%Y-%m-%d %H:%M:%S") + "\n")
        f.write("expected gump: " + hex(CRAFT_GUMP) + ", tool: skillet " + hex(TOOL_GRAPHIC) + "\n")
        f.write("excluded live buttons (never clicked): " + ", ".join(str(b) for b in sorted(EXCLUDED)) + "\n")
    log("dump started")

    ensure_food()
    tool = find_tool()
    if tool is None:
        log("skillet not found in backpack - falling back to manual open")
    ok = (tool is not None and open_tool_gump(tool)) or (tool is None and False)
    if tool is not None and not ok:
        log("gump did not open via UseObject - falling back to manual open")
        ok = manual_fallback()
    elif tool is None:
        ok = manual_fallback()
    if not ok:
        API.SysMsg("Cooking gump dump: no gump opened.", 33)
        return
    log("cooking gump opened (id " + hex(SKILL_GUMP) + ")")

    # root view
    txt = gump_dump_text()
    with open(OUT_PATH, "a", encoding="utf-8", errors="replace") as f:
        f.write("\n===== COOKING ROOT =====\n" + txt + "\n")
    _seen_views.add(hash(txt))
    _done += 1
    log("root gump dumped")

    # SAFE probes: only left-column buttons discovered in the current view
    probes = left_column_buttons(txt)
    log("left-column probe buttons: " + (", ".join(str(b) for b in probes) if probes else "(none)"))

    for cat in probes:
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
            f.write("\n===== COOKING CATEGORY " + str(cat) + " =====\n" + after + "\n")
        log("category " + str(cat) + " dumped (" + str(_done) + " views so far)")
        API.SysMsg("Cooking dump: category " + str(cat) + "...", 62)

    try:
        API.CloseGump(SKILL_GUMP)
    except Exception:
        pass
    log("dump complete - " + str(_done) + " views written")
    API.SysMsg("Cooking dump complete -> cooking_gump_dump.txt", 62)


try:
    main()
except Exception:
    try:
        log("EXCEPTION:\n" + traceback.format_exc())
        API.SysMsg("Cooking gump dump crashed - see cooking_gump_dump.txt", 33)
    except Exception:
        pass
