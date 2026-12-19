# ==========================================
# Clumsy Pet.py (LegionScripts/Training/Clumsy Pet.py)
# ------------------------------------------
# Companion to Training/Poison Pet.py, same pet-targeting logic.
#
# Repeatedly casts Clumsy on the nearest ally pet (own or a guildmate's)
# with the least delay possible between casts.
#
# Working sequence (same proven pattern as Poison Pet.py):
#     API.CastSpell("Clumsy") -> short pause -> API.Target(pet.Serial)
#
# Clumsy deals NO damage, so (unlike Poison Pet.py) there is no HP guard -
# casts run back-to-back continuously.
#
# Stops when "Stop Clumsy Pet" shows up in guild chat, or on script stop.
# ==========================================

import API
import time

# ==========================================
# Configuration
# ==========================================

STOP_MESSAGE = "Stop Clumsy Pet"        # Exact guild-chat text that stops this script
PET_RANGE = 10                          # Max tiles to a valid ally pet
CLUMSY_MANA_COST = 5                    # Clumsy mana cost (1st circle Magery)
CLUMSY_TARGET_WAIT = 0.6                # Seconds between CastSpell and clicking the pet (cursor grace - keep as low as works)
CLUMSY_RECOVERY_SEC = 0.25              # Tiny pause after targeting - minimum delay between casts
NO_PET_RETRY_SEC = 5.0                  # Wait when no ally pet is in range
STOP_CHECK_CHUNK = 0.5                  # Sleep chunk size while waiting (so the stop message is caught quickly)
MANA_RESUME_PERCENT = 0.90              # Meditate up to 90% of max mana if starved

# Clumsy doesn't flip notoriety, but we still remember the target's serial
# and keep casting by serial until it dies or leaves range, so the same pet
# stays the target between scans.
_clumsy_target_serial = None

# Animal mobile graphics - used to identify pets without relying on names
# (player characters have humanoid graphics that never match this set).
ANIMAL_GRAPHICS = {
    0x00F3, 0x00D9, 0x00C9, 0x00C8, 0x00E2, 0x00E4, 0x00CC, 0x00DC, 0x00D6, 0x00E1, 0x00D3,
    0x0006, 0x00D0, 0x00D1, 0x00D8, 0x00DF, 0x00EA, 0x00ED, 0x00CB, 0x00CD, 0x00CF,
    0x00D4, 0x00D7, 0x00DD, 0x00E7, 0x00E8, 0x00E9, 0x00EE, 0x0122, 0x0123, 0x0124
}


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


def is_pet_mobile(mob):
    """Ally-notoriety pet test: UO pet naming convention OR animal body graphic.
    Guildmate/player characters are excluded (humanoid graphics, non-pet names)."""
    name = str(getattr(mob, "Name", "") or "").strip().lower()
    if name:
        if "tamed" in name or "a pet" in name:
            return True
        pname = str(getattr(API.Player, "Name", "") or "").strip().lower()
        if pname and (name == pname or name.startswith(pname + " ")):
            return True
    return getattr(mob, "Graphic", None) in ANIMAL_GRAPHICS


def find_pet_to_clumsy():
    """Returns the nearest living ally pet within PET_RANGE, or None.

    Fresh scans only accept ALLY notoriety, so wild gray animals are never
    targeted. Once a pet is picked its serial is remembered and it keeps
    being targeted by serial until it dies or leaves PET_RANGE.
    """
    global _clumsy_target_serial

    try:
        mobiles = API.GetAllMobiles()
    except Exception:
        mobiles = None
    if not mobiles:
        _clumsy_target_serial = None
        return None

    remembered = None
    living_pets = []
    for mob in mobiles:
        try:
            if not mob or mob.Serial == API.Player.Serial:
                continue
            # Track the pet we are already working on - any notoriety.
            if _clumsy_target_serial is not None and mob.Serial == _clumsy_target_serial:
                remembered = mob
                continue
            if mob.Distance > PET_RANGE:
                continue
            notoriety = str(getattr(mob, "Notoriety", "")).lower()
            if notoriety not in ("ally", "2", "green"):
                continue
            if not is_pet_mobile(mob):
                continue
            if bool(getattr(mob, "IsDead", False)):
                continue
            living_pets.append(mob)
        except Exception:
            continue

    # Prefer the remembered pet even if its notoriety changed.
    if remembered is not None:
        if remembered.Distance > PET_RANGE or bool(getattr(remembered, "IsDead", False)):
            _clumsy_target_serial = None       # gone - fall through to a fresh scan
        else:
            return remembered

    if living_pets:
        living_pets.sort(key=lambda m: m.Distance)
        pet = living_pets[0]
        _clumsy_target_serial = pet.Serial
        return pet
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
    API.SysMsg("[Clumsy Pet] Casting Clumsy on the nearest ally pet, back-to-back. "
               "Send the guild stop phrase (see STOP_MESSAGE) or just stop the script to stop me.", 68)

    while not API.Player.IsDead:
        if stop_requested():
            API.SysMsg("[Clumsy Pet] Received stop phrase - stopping.", 68)
            return

        pet = find_pet_to_clumsy()
        if pet is None:
            API.SysMsg(f"[Clumsy Pet] No ally pet in range ({PET_RANGE} tiles), waiting...", 68)
            if wait_with_stop_check(NO_PET_RETRY_SEC):
                API.SysMsg("[Clumsy Pet] Received stop phrase - stopping.", 68)
                return
            continue

        meditate_for_mana(CLUMSY_MANA_COST)
        if stop_requested() or API.Player.IsDead:
            break
        if API.Player.Mana < CLUMSY_MANA_COST:
            API.SysMsg("[Clumsy Pet] Not enough mana to cast Clumsy, retrying...", 68)
            continue

        # Same working sequence as Poison Pet.py: cast, wait briefly for the
        # target cursor, then click the pet by serial (no WaitForTarget).
        if API.HasTarget():
            API.CancelTarget()
        API.ClearJournal()
        API.CastSpell("Clumsy")
        API.Pause(CLUMSY_TARGET_WAIT)
        if API.StopRequested or API.Player.IsDead:
            break
        API.Target(pet.Serial)
        if API.StopRequested or API.Player.IsDead:
            break
        # Minimum gap before the next cast - chunked only enough to keep the
        # script responsive to stop requests:
        if wait_with_stop_check(CLUMSY_RECOVERY_SEC):
            API.SysMsg("[Clumsy Pet] Received stop phrase - stopping.", 68)
            return

    if not API.Player.IsDead and not stop_requested():
        API.SysMsg("[Clumsy Pet] Player died - stopping.", 68)


main()
