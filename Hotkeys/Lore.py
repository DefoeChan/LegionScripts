# ==========================================
# Hotkeys/Lore.py
# Animal Lore script - bind ALT+R in the client to "Run this script".
#
# On press the script starts, immediately asks you to click a
# target, uses Animal Lore on it. If the client says
# "You can't think of anything you know offhand." it retries
# straight away until lore succeeds (or you stop the script).
# ==========================================

import API
import time

# ==========================================
# --- CONFIGURATION ---
# ==========================================
SKILL_NAME = "Animal Lore"
TARGET_TIMEOUT = 10.0            # seconds to let you click the target
LORE_RESULT_WINDOW = 6.0         # seconds to wait for a lore result after targeting.
                                 # Nothing arrives in this window (no gump, no journal
                                 # entry) = the check failed silently -> retry.
MAX_RETRIES = 0                  # 0 = retry forever (until lore succeeds)

# Fuzzy fragments cover all journal variants ("offhand"/"off hand", curly apostrophes, etc.)
NO_KNOWLEDGE_FRAGMENTS = [
    "think of anything",
    "offhand",
    "off hand",
]
SKILL_GATE_KEYWORD = "You must wait a few moments to use another skill."
TOO_FAR_KEYWORD = "too far away"
DEAD_KEYWORDS = [
    "You have no chance of looting",  # not lore-specific, kept minimal on purpose
]


def ask_for_target():
    """Prompt the player to click the creature/item to lore. Returns serial or None."""
    if API.HasTarget():
        API.CancelTarget()
    API.ClearJournal()
    API.SysMsg("Lore: click the creature you want to identify...", 68)
    try:
        target = API.RequestAnyTarget(timeout=TARGET_TIMEOUT)
        if target is not None:
            return target.Serial
    except Exception:
        pass
    return None


def _is_failure_text(text):
    """True if a journal line is a failure/system message, not lore info."""
    low = text.lower()
    for frag in NO_KNOWLEDGE_FRAGMENTS:
        if frag in low:
            return True
    if "wait a few moments" in low:
        return True
    if TOO_FAR_KEYWORD.lower() in low:
        return True
    return False


def _gump_snapshot():
    try:
        return set(id(g) for g in API.GetAllGumps())
    except Exception:
        return set()


def do_lore_attempt(serial):
    """
    One lore attempt on `serial`.
    Returns: 'success', 'no_knowledge', 'fail', 'too_far'
    """
    API.ClearJournal()
    baseline_gumps = _gump_snapshot()   # gumps already open BEFORE we try

    API.UseSkill(SKILL_NAME)
    if not API.WaitForTarget(timeout=5.0):
        return "fail"
    API.Target(serial)

    start = time.time()
    while time.time() - start < LORE_RESULT_WINDOW:
        if API.StopRequested:
            return "fail"

        # 1) Failure messages first (fuzzy - covers all wording variants)
        if API.InJournal("think of anything", clearMatches=True):
            return "no_knowledge"
        if API.InJournal(TOO_FAR_KEYWORD, clearMatches=True):
            return "too_far"

        # 2) Skill reuse gate: wait a beat, keep polling this attempt
        if API.InJournal(SKILL_GATE_KEYWORD, clearMatches=True):
            API.Pause(1.0)

        # 3) A NEW gump appearing (not one that was already open) = lore result
        if _gump_snapshot() - baseline_gumps:
            return "success"

        # 4) Any journal entry that is NOT a failure message = lore info landed
        for entry in API.GetJournalEntries(0.5):
            if entry.Text and not _is_failure_text(entry.Text):
                return "success"

        API.Pause(0.2)

    # Window elapsed with no gump and no journal entry = the lore check
    # failed silently (this shard shows no "can't think of anything" message).
    return "silent_fail"


def main():
    if API.Player.IsDead:
        API.SysMsg("Lore: you are dead. Move!", 33)
        return

    serial = ask_for_target()
    if serial is None:
        API.SysMsg("Lore: no target selected, script stopped.", 33)
        return

    target_obj = API.FindMobile(serial)
    target_name = target_obj.Name if target_obj else ("0x" + hex(serial))
    API.SysMsg("Lore-checking " + target_name + "...", 68)

    retries = 0
    while not API.StopRequested:
        result = do_lore_attempt(serial)

        if result == "success":
            API.SysMsg("Lore on " + target_name + " complete. Check your journal/gump. Script stopped.", 65)
            return

        if result == "too_far":
            API.SysMsg("Too far away from " + target_name + " - script stopped.", 33)
            return

        if result == "no_knowledge":
            # >>> INSTANT RETRY <<<
            retries += 1
            if MAX_RETRIES and retries > MAX_RETRIES:
                API.SysMsg("Hit retry cap (" + str(MAX_RETRIES) + ") - script stopped.", 33)
                return
            API.SysMsg("Can't think of anything offhand - instant retry #" + str(retries) + "...", 33)
            API.ClearJournal()
            continue  # straight back into do_lore_attempt on the same target

        if result == "silent_fail":
            # No gump / no journal entry arrived = failed lore check -> retry
            retries += 1
            if MAX_RETRIES and retries > MAX_RETRIES:
                API.SysMsg("Hit retry cap (" + str(MAX_RETRIES) + ") - script stopped.", 33)
                return
            API.SysMsg("No lore result - retrying (#" + str(retries) + ")...", 33)
            API.ClearJournal()
            continue  # straight back into do_lore_attempt on the same target

        # fail -> keep retrying with a small pause
        retries += 1
        if MAX_RETRIES and retries > MAX_RETRIES:
            API.SysMsg("Hit retry cap (" + str(MAX_RETRIES) + ") - script stopped.", 33)
            return
        API.SysMsg("Lore attempt failed - retrying (#" + str(retries) + ")...", 33)
        API.ClearJournal()
        API.Pause(0.5)

    API.SysMsg("Lore script stopped.", 33)


main()
