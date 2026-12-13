# ============================================================
# Dump_Tinkering_Gump.py  (one-shot helper, v2 - self-diagnosing)
#
# Dumps the Crossroads tinkering crafting gump layout so ALL
# tinkering gump views / button IDs can be extracted - most
# importantly the SKILLET button (skillets are tinkered on this
# server and wear out like tinker tools / scribe pens).
#
# Same trick as Dump_Tailoring_Gump.py: the tinkering gump
# (0x38920ABD, opened with a Tinker's Tool) is dumped at the
# root, then every CATEGORY button probe is clicked and dumped
# so sub-menus are captured too.
#
# SAFE: it only ever clicks buttons on the known CATEGORY grid
# (every 7th button: 1, 8, 15, ...), and explicitly EXCLUDES
# every known ITEM button from Data_Items (tinker tool 23,
# draw knife 37, sewing kit 44, tongs 86, pickaxe 114,
# fletching tool 142, scribe pen 156) - so nothing is crafted
# and no materials are used.
#
# Usage: run this script once with a Tinker's Tool anywhere on
# the character (backpack / tinker tool bag / ground).
# Output: tinkering_gump_dump.txt next to this script.
# ============================================================

import API
import time
import traceback

# --- config from Data_Items (with hard fallbacks) ------------- #
try:
    from _Data.Data_Items import (
        tinkeringGumpID as CRAFT_GUMP,
        tinkerToolItemID as TINKER_TOOL_GRAPHIC,
        tinkerToolBagSerial as TINKER_TOOL_BAG,
        tinkerToolGumpButton, drawKnifeGumpButton, sewingKitGumpButton,
        tongsGumpButton, pickaxeGumpButton, fletchingToolGumpButton,
        scribePenGumpButton,
    )
except Exception:
    CRAFT_GUMP = 0x38920ABD
    TINKER_TOOL_GRAPHIC = 0x1EB8
    TINKER_TOOL_BAG = 0x400F9444
    tinkerToolGumpButton = 23
    drawKnifeGumpButton = 37
    sewingKitGumpButton = 44
    tongsGumpButton = 86
    pickaxeGumpButton = 114
    fletchingToolGumpButton = 142
    scribePenGumpButton = 156

# Item buttons that CRAFT something - never click these.
ITEM_BUTTONS = {
    int(tinkerToolGumpButton), int(drawKnifeGumpButton), int(sewingKitGumpButton),
    int(tongsGumpButton), int(pickaxeGumpButton), int(fletchingToolGumpButton),
    int(scribePenGumpButton),
}

# Category probes: every 7th button (same grid as the tailoring
# gump - "Tools" category is button 8), skipping anything that
# looks like a known item button.
CATEGORY_BUTTONS = [b for b in range(1, 200, 7) if b not in ITEM_BUTTONS]

OUT_PATH = r"C:\Games\The Crossroads\TazUO\LegionScripts\tinkering_gump_dump.txt"

_f = None  # output file handle


def log(msg):
    """Timestamped line to the dump file (and console when available)."""
    line = time.strftime("[%H:%M:%S] ") + str(msg)
    try:
        if _f:
            _f.write(line + "\n")
            _f.flush()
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


def find_tinker_tool():
    """Search backpack, then the tinker tool bag, then anywhere reachable."""
    containers = []
    bp = get_backpack_serial()
    if bp:
        containers.append(("backpack", bp))
    if TINKER_TOOL_BAG and int(TINKER_TOOL_BAG) > 0:
        containers.append(("tinker tool bag", int(TINKER_TOOL_BAG)))
    for label, cid in containers:
        try:
            items = API.FindTypeAll(TINKER_TOOL_GRAPHIC, cid) or []
        except Exception as e:
            log("FindTypeAll in " + label + " failed: " + str(e))
            items = []
        if items:
            it = items[0]
            log("tinker tool found in " + label)
            return (it.Serial if hasattr(it, "Serial") else it), label
    try:
        items = API.FindTypeAll(TINKER_TOOL_GRAPHIC) or []
        if items:
            it = items[0]
            log("tinker tool found via global search")
            return (it.Serial if hasattr(it, "Serial") else it), "global"
    except Exception as e:
        log("global FindTypeAll failed: " + str(e))
    return None, None


def gump_dump_text():
    parts = []
    try:
        parts.append("-- GetGumpContents --")
        parts.append(API.GetGumpContents(CRAFT_GUMP) or "(empty)")
    except Exception as e:
        parts.append("-- GetGumpContents failed: " + str(e) + " --")
    try:
        g = API.GetGump(CRAFT_GUMP)
        raw = getattr(g, "PacketGumpText", None) if g is not None else None
        parts.append("-- PacketGumpText --")
        parts.append(raw if raw else "(empty)")
    except Exception as e:
        parts.append("-- GetGump failed: " + str(e) + " --")
    return "\n".join(parts)


def open_gump(tool_serial):
    API.CancelTarget()
    API.UseObject(tool_serial)
    API.Pause(0.4)
    return API.WaitForGump(CRAFT_GUMP, 5.0)


def main():
    global _f
    _f = open(OUT_PATH, "w", encoding="utf-8", errors="replace")
    log("tinkering gump dump started (v2)")
    log("gump id: " + hex(CRAFT_GUMP) + ", tool graphic: " + hex(TINKER_TOOL_GRAPHIC))
    log("excluded item buttons (never clicked): " + ", ".join(str(b) for b in sorted(ITEM_BUTTONS)))

    tool, where = find_tinker_tool()
    if not tool:
        log("FAIL: no Tinker's Tool found (backpack, tinker tool bag, or anywhere nearby)")
        API.SysMsg("Gump dump: no Tinker's Tool found - check backpack / tinker tool bag.", 33)
        return

    if not open_gump(tool):
        log("FAIL: tinkering gump did not open after using the Tinker's Tool")
        API.SysMsg("Gump dump: tinkering gump did not open.", 33)
        return
    log("crafting gump opened")

    root = gump_dump_text()
    _f.write("=" * 70 + "\n== ROOT GUMP (category list)\n" + "=" * 70 + "\n" + root + "\n\n")
    _f.flush()
    log("root gump dumped")
    seen = {root}

    done = 0
    for i, cat in enumerate(CATEGORY_BUTTONS):
        try:
            API.CloseGump(CRAFT_GUMP)
        except Exception:
            pass
        API.Pause(0.3)
        if not open_gump(tool):
            log("category " + str(cat) + ": could not reopen gump - aborting remaining categories")
            break
        API.ReplyGump(cat, CRAFT_GUMP)
        API.Pause(0.8)
        text = gump_dump_text()
        if text in seen:
            _f.write("=" * 70 + "\n== CATEGORY BUTTON " + str(cat) + " (no change - probably not a category)\n" + "=" * 70 + "\n")
            log("category " + str(cat) + ": no change (not a category button?)")
            continue
        seen.add(text)
        _f.write("=" * 70 + "\n== CATEGORY BUTTON " + str(cat) + "\n" + "=" * 70 + "\n" + text + "\n\n")
        _f.flush()
        done += 1
        log("category " + str(cat) + " dumped (" + str(done) + " new views so far)")
        API.SysMsg("Gump dump: category " + str(i + 1) + "/" + str(len(CATEGORY_BUTTONS)) + "...", 62)

    try:
        API.CloseGump(CRAFT_GUMP)
    except Exception:
        pass
    log("dump complete - " + str(done) + " category views written")
    API.SysMsg("Gump dump complete -> tinkering_gump_dump.txt", 62)


try:
    main()
except Exception:
    try:
        log("EXCEPTION:\n" + traceback.format_exc())
    except Exception:
        pass
    try:
        API.SysMsg("Gump dump crashed - see tinkering_gump_dump.txt", 33)
    except Exception:
        pass
