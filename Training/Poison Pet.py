# ==========================================
# Poison Pet.py (LegionScripts/Training/Poison Pet.py)
# ------------------------------------------
# Companion to Training.py's Veterinary stage.
#
# Repeatedly casts Poison on the nearest ally pet (own or a guildmate's)
# so the guildmate's Veterinary character can train by bandaging/curing
# the poisoned pet.
#
# Recorded working sequence (2026-12-17):
#     API.CastSpell("Poison") -> API.Pause(...) -> API.Target(pet.Serial)
#
# Stops automatically when "Stop Poisoning Pet" shows up in guild chat -
# Training.py sends that message once the vet character reaches 80.0.
#
# Shard quirk (In Nox): poisoning a pet flips its notoriety to GRAY on the
# poisoner's client. The script therefore remembers the target's serial once
# picked and keeps casting on it by serial, even after it is no longer an ally.
#
# HP guard: poisoning is PAUSED while the target pet is below 50% HP and only
# resumes once it is back above 85%, so poison damage can't tick it to death.
# ==========================================

import API
import time

# ==========================================
# Configuration
# ==========================================

STOP_MESSAGE = "Stop Poisoning Pet"   # Exact guild-chat text Training.py sends at Vet 80.0
PET_RANGE = 10                        # Max tiles to a valid ally pet
POISON_MANA_COST = 9                  # Poison spell mana cost (3rd circle Magery, min skill 9.0)
POISON_TARGET_WAIT = 2.0              # Seconds between CastSpell and clicking the pet (recorded: 4.69, incl. idle time)
CAST_RECOVERY_SEC = 4.0               # Pause after targeting - 4s delay between poison casts
NO_PET_RETRY_SEC = 5.0                # Wait when no unpoisoned ally pet is in range
HP_PAUSE_PERCENT = 0.50               # Pause poisoning while target pet is below this HP fraction
HP_RESUME_PERCENT = 0.85              # Resume poisoning once the pet is above this HP fraction
HP_STATUS_INTERVAL = 15.0             # Seconds between "still paused" status messages
STOP_CHECK_CHUNK = 0.5                # Sleep chunk size while waiting (so the stop message is caught quickly)
MANA_RESUME_PERCENT = 0.90            # Meditate up to 90% of max mana if starved

# Poisoning flips the target pet's notoriety to gray on our client, so the
# pet we are working on is remembered by serial and re-targeted regardless
# of notoriety until it dies or leaves range.
_poison_target_serial = None
_poison_gray_noted = False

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
    """True once 'Stop Poisoning Pet' appears anywhere in the journal (guild chat)."""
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


def find_pet_to_poison():
    """Returns (pet, status) for the nearest living ally pet within PET_RANGE.

    Already-poisoned pets are NOT skipped: the user wants continuous repeated
    casts (the vet character cures/bandages between casts).

    Poisoning flips a pet's notoriety from ally to GRAY on our client, so once
    a pet is picked its serial is remembered and it keeps being targeted by
    serial (any notoriety) until it dies or leaves PET_RANGE. Fresh scans only
    accept ALLY notoriety, so wild gray animals are never poisoned.

    status: "ok"         -> living pet found
            "dead_pet"   -> an ally pet is in range but DEAD (poison may have killed it)
            "allies_only"-> allies in range, none matched the pet test
            "no_pet"     -> no ally mobiles in range at all
    """
    global _poison_target_serial, _poison_gray_noted

    try:
        mobiles = API.GetAllMobiles()
    except Exception:
        mobiles = None
    if not mobiles:
        _poison_target_serial = None
        return None, "no_pet"

    remembered = None
    living_pets = []
    ally_count = 0
    dead_pet_count = 0
    for mob in mobiles:
        try:
            if not mob or mob.Serial == API.Player.Serial:
                continue
            # Track the pet we are already working on - any notoriety.
            if _poison_target_serial is not None and mob.Serial == _poison_target_serial:
                remembered = mob
                continue
            if mob.Distance > PET_RANGE:
                continue
            notoriety = str(getattr(mob, "Notoriety", "")).lower()
            if notoriety not in ("ally", "2", "green"):
                continue
            ally_count += 1
            if not is_pet_mobile(mob):
                continue
            if bool(getattr(mob, "IsDead", False)):
                dead_pet_count += 1
                continue
            living_pets.append(mob)
        except Exception:
            continue

    # Prefer the remembered pet even if its notoriety went gray after poisoning.
    if remembered is not None:
        if remembered.Distance > PET_RANGE or bool(getattr(remembered, "IsDead", False)):
            dead_pet_count += 1
            _poison_target_serial = None       # gone - fall through to a fresh scan
            _poison_gray_noted = False
        else:
            notoriety = str(getattr(remembered, "Notoriety", "")).lower()
            if notoriety not in ("ally", "2", "green") and not _poison_gray_noted:
                _poison_gray_noted = True
                API.SysMsg(f"[Poison Pet] Target pet's notoriety is now '{notoriety}' "
                           f"(poison flips it to gray) - keeping it as the target by serial.", 68)
            return remembered, "ok"

    if living_pets:
        living_pets.sort(key=lambda m: m.Distance)
        pet = living_pets[0]
        _poison_target_serial = pet.Serial
        _poison_gray_noted = False
        return pet, "ok"
    if dead_pet_count:
        return None, "dead_pet"
    if ally_count:
        return None, "allies_only"
    return None, "no_pet"


def hp_percent(mob):
    """Returns the pet's HP as a 0.0-1.0 fraction, or None if HP is unavailable."""
    try:
        hits = getattr(mob, "Hits", None)
        hits_max = getattr(mob, "HitsMax", None) or 0
        if hits is None or hits_max <= 0:
            return None
        return hits / hits_max
    except Exception:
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
    API.SysMsg("[Poison Pet] Poisoning ally pets for Veterinary training. "
               "Training.py sends the stop phrase to the guild at Vet 80.0, "
               "or you can send it manually in guild chat to stop me.", 68)

    while not API.Player.IsDead:
        if stop_requested():
            API.SysMsg("[Poison Pet] Received 'Stop Poisoning Pet' - stopping.", 68)
            return

        pet, status = find_pet_to_poison()
        if pet is None:
            if status == "dead_pet":
                API.SysMsg("[Poison Pet] Ally pet in range is DEAD (poison may have killed it) - waiting for a living one...", 68)
            elif status == "allies_only":
                API.SysMsg("[Poison Pet] Allies in range but none matched as a pet - waiting...", 68)
            else:
                API.SysMsg(f"[Poison Pet] No ally pet in range ({PET_RANGE} tiles), waiting...", 68)
            if wait_with_stop_check(NO_PET_RETRY_SEC):
                API.SysMsg("[Poison Pet] Received 'Stop Poisoning Pet' - stopping.", 68)
                return
            continue

        # HP guard: don't poison a pet below 50% HP - wait until it is back
        # above 85% so the poison damage-over-time can't kill it.
        pct = hp_percent(pet)
        if pct is not None and pct < HP_PAUSE_PERCENT:
            API.SysMsg(f"[Poison Pet] {pet.Name} is at {pct * 100:.0f}% HP - pausing poison "
                       f"until it is above {HP_RESUME_PERCENT * 100:.0f}%...", 68)
            last_status = time.time()
            while not API.Player.IsDead:
                if stop_requested():
                    API.SysMsg("[Poison Pet] Received 'Stop Poisoning Pet' - stopping.", 68)
                    return
                cur, _status = find_pet_to_poison()
                if cur is None or cur.Serial != pet.Serial:
                    break                    # pet died/left - main loop will re-scan
                cur_pct = hp_percent(cur)
                if cur_pct is None:
                    break                    # can't read HP anymore
                if cur_pct > HP_RESUME_PERCENT:
                    API.SysMsg(f"[Poison Pet] {cur.Name} healed to {cur_pct * 100:.0f}% HP - resuming poison.", 68)
                    break
                if time.time() - last_status >= HP_STATUS_INTERVAL:
                    last_status = time.time()
                    API.SysMsg(f"[Poison Pet] Still paused: {cur.Name} at {cur_pct * 100:.0f}% HP "
                               f"(resumes above {HP_RESUME_PERCENT * 100:.0f}%).", 68)
                time.sleep(STOP_CHECK_CHUNK)
            continue

        meditate_for_mana(POISON_MANA_COST)
        if stop_requested() or API.Player.IsDead:
            break
        if API.Player.Mana < POISON_MANA_COST:
            API.SysMsg("[Poison Pet] Not enough mana to cast Poison, retrying...", 68)
            continue

        # Recorded working sequence: cast, wait for the target cursor, then
        # click the pet by serial (no WaitForTarget - unreliable in this client).
        # After the click, wait CAST_RECOVERY_SEC (4s) before the next cast.
        if API.HasTarget():
            API.CancelTarget()
        API.ClearJournal()
        API.CastSpell("Poison")
        API.Pause(POISON_TARGET_WAIT)
        if API.StopRequested or API.Player.IsDead:
            break
        API.Target(pet.Serial)
        if wait_with_stop_check(CAST_RECOVERY_SEC):
            API.SysMsg("[Poison Pet] Received 'Stop Poisoning Pet' - stopping.", 68)
            return

    if not API.Player.IsDead and not stop_requested():
        API.SysMsg("[Poison Pet] Player died - stopping.", 68)


main()
