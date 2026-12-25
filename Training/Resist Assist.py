# ==========================================
# Resist Assist.py (LegionScripts/Training/Resist Assist.py)
# ------------------------------------------
# Companion to Training/Poison Pet.py, same cast pattern.
#
# On start it prompts you ONCE to click a target (pet, player, anything),
# then repeatedly casts the Magery spell Clumsy on that target - each Clumsy
# makes the TARGET roll their Resisting Spells skill, training it.
#
# Working sequence (same proven pattern as Poison Pet.py):
#     API.CastSpell("Clumsy") -> short pause -> API.Target(serial)
#
# Resisting Spells deals NO damage - casts run back-to-back continuously.
#
# Stops when "Stop Resist Assist" shows up in guild chat, or on script stop.
# ==========================================

import API
import time

# ==========================================
# Configuration
# ==========================================

STOP_MESSAGE = "Stop Resist Assist"     # Exact guild-chat text that stops this script
TARGET_TIMEOUT = 10.0                   # seconds to let you click the target at start
PET_RANGE = 10                          # Max tiles to a valid target
RESIST_MANA_COST = 5                    # Clumsy mana cost (1st circle Magery)
RESIST_TARGET_WAIT = 2.0                # Seconds between CastSpell and clicking the target (same as Poison Pet.py - shorter and the click lands before the cursor is up)
CAST_RECOVERY_SEC = 2.5                 # Wait after targeting for cast recovery (base FCR; lower if you have FCR gear)
STOP_CHECK_CHUNK = 0.5                  # Sleep chunk size while waiting (so the stop message is caught quickly)
MANA_RESUME_PERCENT = 0.90              # Meditate up to 90% of max mana if starved

# ==========================================
# Helpers
# ==========================================

def stop_requested():
    """True once the stop phrase appears anywhere in the journal (guild chat)."""
    try:
        return API.InJournalAny([STOP_MESSAGE], clearMatches=True)
    except Exception:
        return False


def wait_with_stop_check(seconds):
    """Sleeps in small chunks so the guild stop message is caught promptly. Returns True if stop was seen."""
    end = time.time() + seconds
    while time.time() < end:
        if stop_requested():
            return True
        if API.Player.IsDead:
            return False
        time.sleep(STOP_CHECK_CHUNK)
    return False


def ask_for_target():
    """Prompt the player to click the target once. Returns serial or None."""
    if API.HasTarget():
        API.CancelTarget()
    API.ClearJournal()
    API.SysMsg("Resist Assist: click the target to buff with Resisting Spells...", 68)
    try:
        target = API.RequestAnyTarget(timeout=TARGET_TIMEOUT)
        if target is not None:
            return target.Serial
    except Exception:
        pass
    return None


def meditate_for_mana(needed):
    """Meditates until mana covers the spell cost. Aborts early on death or the guild stop message."""
    p = API.Player
    if p.Mana >= needed or p.IsDead:
        return

    mana_max = getattr(p, "ManaMax", 0) or 0
    target_mana = max(needed, int(mana_max * MANA_RESUME_PERCENT)) if mana_max > 0 else needed

    API.ClearJournal()
    API.UseSkill("Meditation")
    while API.Player.Mana < target_mana and not API.Player.IsDead:
        if stop_requested():
            return
        if API.InJournalAny(["You cannot focus your concentration", "You stop meditating"]):
            API.ClearJournal()
            time.sleep(1.0)
            if stop_requested() or API.Player.IsDead:
                return
            API.UseSkill("Meditation")
        time.sleep(0.5)


# ==========================================
# Main loop
# ==========================================

def main():
    # NOTE: never print the exact stop phrase in our own messages - InJournal is a
    # substring search and TazUO logs system messages, so a self-match would
    # make the script stop the instant it starts.
    API.ClearJournal()
    serial = ask_for_target()
    if serial is None:
        API.SysMsg("[Resist Assist] No target selected, script stopped.", 33)
        return

    target = API.FindMobile(serial)
    target_name = target.Name if target else "the target"
    API.SysMsg(f"[Resist Assist] Casting Resisting Spells on {target_name}, back-to-back. "
               "Send the guild stop phrase (see STOP_MESSAGE) or just stop the script to stop me.", 68)

    while not API.Player.IsDead:
        if stop_requested():
            API.SysMsg("[Resist Assist] Received stop phrase - stopping.", 68)
            return

        target = API.FindMobile(serial)
        if target is None or bool(getattr(target, "IsDead", False)) or target.Distance > PET_RANGE:
            API.SysMsg(f"[Resist Assist] {target_name} died, escaped, or left range ({PET_RANGE} tiles) - script stopped.", 33)
            return

        meditate_for_mana(RESIST_MANA_COST)
        if stop_requested() or API.Player.IsDead:
            break
        if API.Player.Mana < RESIST_MANA_COST:
            API.SysMsg("[Resist Assist] Not enough mana to cast Resisting Spells, retrying...", 68)
            continue

        # Clumsy on the target: the target's Resisting Spells rolls each hit.
        if API.HasTarget():
            API.CancelTarget()
        API.ClearJournal()
        API.CastSpell("Clumsy")
        API.Pause(RESIST_TARGET_WAIT)
        if API.StopRequested or API.Player.IsDead:
            break
        API.Target(serial)
        if API.StopRequested or API.Player.IsDead:
            break
        # Wait out cast recovery before the next cast (chunked so the stop
        # phrase is still caught promptly).
        if wait_with_stop_check(CAST_RECOVERY_SEC):
            API.SysMsg("[Resist Assist] Received stop phrase - stopping.", 68)
            return

    if not API.Player.IsDead and not stop_requested():
        API.SysMsg("[Resist Assist] Player died - stopping.", 68)


main()
