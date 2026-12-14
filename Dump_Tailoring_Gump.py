# ============================================================
# Dump_Tailoring_Gump.py  (one-shot helper, v2 - self-diagnosing)
#
# Dumps the Crossroads tailoring crafting gump (Sewing Kit gump
# 0x38920ABD) layout to tailoring_gump_dump.txt so the item /
# category button IDs can be extracted for the wiki training
# tiers (fur cape, fur boots, kasa, ninja tabi, oil cloth,
# studded hiro sode, studded do).
#
# SAFE: it only ever clicks CATEGORY buttons, never item
# buttons, so nothing is crafted and no materials are used.
#
# v2 changes:
#  - the output file is created IMMEDIATELY with timestamped
#    step logs, so a failed run still tells us where it stopped
#  - Sewing Kit is searched in: backpack, the dedicated
#    sewing-kit bag (Data_Items.sewingKitBagSerial), then
#    anywhere reachable
#  - every exception is caught, logged to the file, and
#    reported via SysMsg instead of dying silently
#  - in-game progress messages per category
#
# Usage: run this script once (sewing kit anywhere on the
# character is fine now).
# ============================================================

import API
import time
import traceback

CRAFT_GUMP = 0x38920ABD
SEWING_KIT_GRAPHIC = 0x0F9D
OUT_PATH = r"C:\Games\The Crossroads\TazUO\LegionScripts\tailoring_gump_dump.txt"

# Known category buttons from _Data/Data_BOD.py (they step by 7:
# 1, 8, 15, 22, 29, 36), plus probes beyond the last known one.
CATEGORY_BUTTONS = [1, 8, 15, 22, 29, 36, 43, 50, 57, 64, 71, 78]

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


def find_sewing_kit():
    """Search backpack, then the sewing-kit bag, then anywhere reachable."""
    containers = []
    bp = get_backpack_serial()
    if bp:
        containers.append(("backpack", bp))
    try:
        from _Data.Data_Items import sewingKitBagSerial
        if sewingKitBagSerial and int(sewingKitBagSerial) > 0:
            containers.append(("sewing-kit bag", int(sewingKitBagSerial)))
    except Exception as e:
        log("could not import sewingKitBagSerial: " + str(e))
    for label, cid in containers:
        try:
            items = API.FindTypeAll(SEWING_KIT_GRAPHIC, cid) or []
        except Exception as e:
            log("FindTypeAll in " + label + " failed: " + str(e))
            items = []
        if items:
            it = items[0]
            log("sewing kit found in " + label)
            return (it.Serial if hasattr(it, "Serial") else it), label
    try:
        items = API.FindTypeAll(SEWING_KIT_GRAPHIC) or []
        if items:
            it = items[0]
            log("sewing kit found via global search")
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


def open_gump(kit_serial):
    API.CancelTarget()
    API.UseObject(kit_serial)
    API.Pause(0.4)
    return API.WaitForGump(CRAFT_GUMP, 5.0)


def main():
    global _f
    _f = open(OUT_PATH, "w", encoding="utf-8", errors="replace")
    log("dump started (v2)")

    kit, where = find_sewing_kit()
    if not kit:
        log("FAIL: no Sewing Kit found (backpack, sewing-kit bag, or anywhere nearby)")
        API.SysMsg("Gump dump: no Sewing Kit found - check backpack / sewing kit bag.", 33)
        return

    if not open_gump(kit):
        log("FAIL: crafting gump 0x38920ABD did not open after using the sewing kit")
        API.SysMsg("Gump dump: crafting gump did not open.", 33)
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
        if not open_gump(kit):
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
    API.SysMsg("Gump dump complete -> tailoring_gump_dump.txt", 62)


try:
    main()
except Exception:
    log("EXCEPTION:\n" + traceback.format_exc())
    try:
        API.SysMsg("Gump dump crashed - see tailoring_gump_dump.txt", 33)
    except Exception:
        pass
