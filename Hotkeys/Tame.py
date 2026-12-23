# ==========================================
# Hotkeys/Tame.py
# Taming script - bind ALT+T in the client to "Run this script".
#
# On press the script starts, immediately asks you to click a
# target animal, then tames it. It keeps retrying (INSTANTLY when
# the beast gets angered) until:
#   - the animal is tamed, or
#   - it gets too far away / dies / escapes / can't be tamed.
# Then the script exits - it never stays active.
# ==========================================

import API
import time

# ==========================================
# --- CONFIGURATION ---
# ==========================================
TARGET_TIMEOUT = 10.0            # seconds to let you click the animal
ATTEMPT_TIMEOUT = 15.0           # max seconds to wait for a taming result per attempt
RETRY_DELAY = 0.0                # delay before an angry retry (0 = immediate)
MAX_DISTANCE = 10                # tiles: keep retrying while within this; stop only beyond it
SKILL_NAME = "Animal Taming"

SUCCESS_KEYWORDS = [
    "accepts you as a master",       # tamed (normal)
    "wasn\'t even challenging",      # tamed (easy)
    "seems to accept",               # tamed (journal variant)
]
ANGER_KEYWORDS = [
    "You seem to anger the beast!",  # angered -> retry NOW
    "too angry to continue taming",  # still angry -> retry NOW
]
FAIL_KEYWORDS = [
    "You fail to tame the creature.",
]
SKILL_GATE_KEYWORD = "You must wait a few moments to use another skill."
NOC_HANCE_KEYWORDS = [
    "You have no chance of taming this creature",
    "That creature cannot be tamed",
    "This animal has had too many owners",
    "That animal looks tame already",
]
TOO_FAR_KEYWORD = "too far away"


def ask_for_target():
    """Prompt the player to click the animal. Returns serial or None."""
    if API.HasTarget():
        API.CancelTarget()
    API.ClearJournal()
    API.SysMsg("Taming: click the animal you want to tame...", 68)
    try:
        target = API.RequestAnyTarget(timeout=TARGET_TIMEOUT)
        if target is not None:
            return target.Serial
    except Exception:
        pass
    return None


def do_tame_attempt(serial):
    """
    One full taming attempt on `serial`.
    Returns: 'success', 'no_chance', 'anger', 'fail', 'too_far', 'timeout'
    """
    API.ClearJournal()
    API.UseSkill(SKILL_NAME)
    if not API.WaitForTarget(timeout=5.0):
        return "fail"
    API.Target(serial)

    start = time.time()
    while time.time() - start < ATTEMPT_TIMEOUT:
        if API.StopRequested:
            return "timeout"

        if API.InJournalAny(SUCCESS_KEYWORDS, clearMatches=True):
            return "success"
        if API.InJournalAny(ANGER_KEYWORDS, clearMatches=True):
            return "anger"
        if API.InJournalAny(NOC_HANCE_KEYWORDS, clearMatches=True):
            return "no_chance"
        if API.InJournal(TOO_FAR_KEYWORD, clearMatches=True):
            return "too_far"
        if API.InJournalAny(FAIL_KEYWORDS, clearMatches=True):
            return "fail"
        if API.InJournal(SKILL_GATE_KEYWORD, clearMatches=True):
            # Skill reuse gate: wait a beat and keep polling this attempt.
            API.Pause(1.0)
        API.Pause(0.2)

    return "timeout"


def main():
    if API.Player.IsDead:
        API.SysMsg("Taming: you are dead. Move!", 33)
        return

    serial = ask_for_target()
    if serial is None:
        API.SysMsg("Taming: no target selected, script stopped.", 33)
        return

    animal = API.FindMobile(serial)
    animal_name = animal.Name if animal else "the creature"
    API.SysMsg("Taming " + animal_name + "...", 68)

    retries = 0
    while not API.StopRequested:
        animal = API.FindMobile(serial)
        if animal is None:
            # Animal died or escaped - stop. Next ALT+T press picks a new target.
            API.SysMsg(animal_name + " got away! Script stopped.", 33)
            return

        result = do_tame_attempt(serial)

        if result == "success":
            API.SysMsg("Tamed " + animal_name + "! Script stopped.", 65)
            return

        if result == "too_far":
            # Server said "too far away" but the beast may still be in reach:
            # only stop if it is genuinely beyond MAX_DISTANCE tiles.
            animal = API.FindMobile(serial)
            if animal is not None and animal.Distance <= MAX_DISTANCE:
                API.SysMsg("Too far away (" + str(animal.Distance) + " tiles) - still within " + str(MAX_DISTANCE) + ", retrying...", 68)
                retries += 1
                API.Pause(0.5)
                continue
            API.SysMsg("Too far away from " + animal_name + " - script stopped.", 33)
            return

        if result == "no_chance":
            API.SysMsg(animal_name + " cannot be tamed at this skill level - script stopped.", 33)
            return

        if result == "anger":
            retries += 1
            API.SysMsg("Angered the beast! Instant retry #" + str(retries) + "...", 33)
            if RETRY_DELAY > 0:
                API.Pause(RETRY_DELAY)
            continue  # straight back into do_tame_attempt on the same animal

        # plain fail or timeout -> keep retrying
        retries += 1
        API.SysMsg("Tame failed on " + animal_name + " - retrying (#" + str(retries) + ")...", 33)
        API.Pause(0.5)

    API.SysMsg("Taming script stopped.", 33)


main()
