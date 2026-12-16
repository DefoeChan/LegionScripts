import sys
import time
import re
import json
import os
import traceback

# --- Force fresh imports of bot modules on every run ---
# TazUO keeps sys.modules between script runs; without this, re-running the
# script after editing _Roles/_Utils/_Data silently executes stale bytecode.
for _stale in [m for m in list(sys.modules) if m.split(".")[0] in ("_Roles", "_Utils", "_Data")]:
    del sys.modules[_stale]

import _Utils.Utils as Utils
# NOTE: the line below must stay EXACTLY 'import API' (no trailing comment):
# the TazUO engine strips that exact line before running the script and injects
# the real game API object into builtins; it is kept only for IDE autocomplete.
import API
from _Roles.Role_Factory import RoleFactory
from _Data.Data_Items import FACETS

# --- Configuration ---
# Set to a role name (e.g. "RailWalker") to bypass skill-based detection for testing.
MANUAL_ROLE = None

# --- Orchestrator Logic ---

def Log(msg):
    """Write to the in-game SysMsg so you can always see what's happening."""
    timestamp = time.strftime("%H:%M:%S")
    line = f"[{timestamp}] {msg}"
    try:
        API.SysMsg(line, 117)  # yellow
    except Exception:
        pass

def LogError(msg):
    """Log an error with full traceback in-game."""
    tb = traceback.format_exc()
    try:
        # Keep the short red headline, then the traceback lines (one SysMsg each)
        API.SysMsg(f"ERROR: {msg}", 33)  # red
        for line in tb.strip().splitlines():
            API.SysMsg(line, 33)  # red
    except Exception:
        pass


def DetermineRole():
    # NOTE: skill/role checks MUST go through the Utils helpers. The TazUO API
    # object has no GetBlacksmithSkill/IsKnight/etc., and API.GetSkill() returns
    # a Skill object (use .Value, which Utils.GetSkill already does).
    has_smith = Utils.GetBlacksmithSkill() >= 40.0
    has_tailor = Utils.GetTailoringSkill() >= 40.0

    # Single Blacksmith role: Blacksmithing OR Tailoring >= 40. The
    # blacksmith build (Builds.ods: Mining 100 / Smithing 120 / Tailoring 120)
    # trains both crafting skills -- there are no separate Crafter/Tailor
    # roles anymore. Must be checked before the Mining branch or the miner
    # marker (Mining >= 40) swallows him.
    if has_smith or has_tailor:
        return "Blacksmith"
    # Miner: per the build template, Mining >= 40 is the miner marker.
    # Hunting mode: if Archery is set to "up" on the skill sheet, run that
    # miner as an Archer Tamer (dungeon hunting) instead of mining.
    # Checked before IsArcherTamer() because the miner template's high
    # Archery/Taming/Lore would also satisfy IsArcherTamer().
    elif Utils.GetSkill('Mining') >= 40.0:
        return "Archer Tamer" if Utils.IsSkillUp('Archery') else "Miner"
    elif Utils.GetSkill('Lumberjacking') >= 40.0:
        # Lumberjack is knight-like (sword/parry/tactics/bushido/chivalry) but carries
        # Lumberjacking, so it must be matched before IsKnight() swallows it.
        return "Lumberjack"
    elif (Utils.GetSkill('Animal Taming') >= 115.0
          and Utils.GetSkill('Animal Lore') >= 115.0
          and Utils.GetSkill('Veterinary') > 30.0
          and Utils.GetSkill('Magery') >= 100.0):
        # Tamer build: Taming 120 / Lore 120 / Vet 100 / Magery 100 / EI 100 /
        # Meditation 80 / Resisting Spells 100. High taming+lore WITH real Magery
        # -> mage-combat pet tank. Checked before IsArcherTamer()/IsKnight() so a
        # taming-heavy char is never misrouted (IsArcherTamer wants Archery/Chivalry
        # >= 40, which this build lacks, but the explicit check keeps it obvious).
        return "Tamer"
    elif Utils.IsKnight():
        return "Knight"
    elif Utils.IsArcherTamer():
        return "Archer Tamer"
    elif Utils.IsDiscordMage():
        return "Discord Mage"
    elif Utils.IsMage():
        return "Mage"
    elif Utils.HasWeaponSkillAbove30():
        return "Combat (Default)"
    # Last-resort inference when no marker skill matched: Tactics >= 40 fights
    # like a Knight, Magery >= 40 casts like a Mage. Checked in that order.
    if Utils.GetSkill('Tactics') >= 40.0:
        return "Knight"
    if Utils.GetSkill('Magery') >= 40.0:
        return "Mage"
    return "Default"


# ==========================================
# Single-instance guard
# ------------------------------------------
# TazUO can exec this script AGAIN while a previous run is still alive
# (e.g. pressing "play" twice, or re-triggering after it looks stuck). That
# stacks a SECOND bot loop on the same character -> two loops fight for
# control = frozen / not movable. We therefore hold a shared-var lock for the
# lifetime of one run:
#   * acquire on start (refuse if another LIVE instance already holds it),
#   * heartbeat every few seconds while running (so long 24/7 runs stay fresh),
#   * release on any exit path (finally).
# A lock older than LOCK_STALE_SEC is treated as abandoned (crash) and cleared.
RUN_LOCK_KEY = "LEGION_AUTOBOT_RUNNING"
LOCK_TOUCH_SEC = 3.0    # refresh at least this often while a run is alive
LOCK_STALE_SEC = 20.0   # no heartbeat for this long => considered dead


def _lock_age():
    """Seconds since the lock was last touched, or None if it isn't set."""
    try:
        last = API.GetSharedVar(RUN_LOCK_KEY)
    except Exception:
        return None
    if last is None:
        return None
    try:
        return time.time() - float(last)
    except Exception:
        return None


def _acquire_lock():
    """Take the single-instance lock. False if a live run already holds it."""
    age = _lock_age()
    if age is not None and age < LOCK_STALE_SEC:
        return False
    try:
        API.SetSharedVar(RUN_LOCK_KEY, time.time())
    except Exception:
        pass
    return True


def _touch_lock():
    try:
        API.SetSharedVar(RUN_LOCK_KEY, time.time())
    except Exception:
        pass


def _release_lock():
    try:
        API.RemoveSharedVar(RUN_LOCK_KEY)
    except Exception:
        pass


# ==========================================
# Main Bot Execution Loop
# ==========================================

def main():
    # --- Single-instance guard: never stack a 2nd loop on top of a live one ---
    if not _acquire_lock():
        Log("Auto Bot already running - ignoring this start (no double-loop).")
        return

    try:
        # Populate Utils context.
        # NOTE: Utils.py references the client as BOTH 'api' (lowercase) and 'API'
        # (uppercase, in ~140 call sites). Only the lowercase name was previously
        # injected, so every uppercase 'API.*' call raised NameError and was silently
        # swallowed by surrounding try/except - which is why pet feeding did nothing.
        # Bind both to the same live object so either spelling works.
        Utils.api = API
        Utils.API = API
        Utils.timers = {}

        Log("=== Auto Bot: ON ===")

        # Wait for player to be ready
        last_touch = 0.0
        while not API.StopRequested:
            if API.Player and not API.Player.IsDead:
                break
            now = time.time()
            if now - last_touch >= LOCK_TOUCH_SEC:
                _touch_lock()
                last_touch = now
            API.Pause(0.5)

        if API.StopRequested:
            return

        characterRole = MANUAL_ROLE or DetermineRole()
        Log(f"=== Role Detected: {characterRole} ===")

        # Map roles that need the same handler
        role_aliases = {
            "Combat (Default)": "Knight"  # Default combat uses Knight logic
        }
        factory_name = role_aliases.get(characterRole, characterRole)

        if characterRole == "Default":
            Log("ERROR: No role matched. Check your character's skills.")
            return

        role = RoleFactory.get_role(factory_name, API, Utils)
        if not role:
            Log(f"ERROR: Factory returned None for '{factory_name}'.")
            return

        # One-time pet scan: remember the tamed pet's name + serial NOW so per-tick
        # code (feeding / healing) never scans the mobile list for it again.
        try:
            Utils.RememberPet()
        except Exception as pe:
            LogError(f"RememberPet: {pe}")

        # Register this char + pet in _Data/friends.json (written in TazUO's
        # own friends.json format -- copy it over each client profile's
        # friends.json to update the in-game lists).
        try:
            Utils.SyncFriendsFile()
        except Exception as pe:
            LogError(f"SyncFriendsFile: {pe}")

        role.on_start()
        Log(f"Role '{role.name}' started. Entering main loop.")

        last_map = API.GetMap()
        last_touch = time.time()
        while not API.StopRequested and not API.Player.IsDead:
            try:
                current_map = API.GetMap()
                if current_map != last_map:
                    Log(f"Map change: {last_map} -> {current_map}")
                    last_map = current_map
                role.main_loop()
                try:
                    Utils.FieldCutHides()   # field-cut autoloooted hides for ANY role, every cycle (throttled internally to 3s)
                except Exception as ce:
                    LogError(f"FieldCutHides: {ce}")
                try:
                    Utils.FeedPetIfNeeded(role)   # feed a tamed pet every 2h while at home (no-op otherwise)
                except Exception as fe:
                    LogError(f"FeedPetIfNeeded: {fe}")
                try:
                    Utils.EnsurePetRemembered()   # lazy retry: re-scan every 60s for the first 10 min if the start-up scan missed the pet
                except Exception as pre:
                    LogError(f"EnsurePetRemembered: {pre}")
                try:
                    Utils.EnsurePetGuarding()     # one-shot at start: whisper 'All guard', retry until the journal confirms; no-op without a pet
                except Exception as ge:
                    LogError(f"EnsurePetGuarding: {ge}")
                try:
                    Utils.CheckRewardToken()   # announce reward tokens found in the backpack in guild channel (throttled to 10 min internally)
                except Exception as re_:
                    LogError(f"CheckRewardToken: {re_}")
                API.Pause(0.2)
            except Exception as e:
                LogError(f"{role.name} main_loop: {e}")
                API.Pause(5.0)
            # Keep the single-instance lock fresh so a long run is never "stale".
            now = time.time()
            if now - last_touch >= LOCK_TOUCH_SEC:
                _touch_lock()
                last_touch = now

        Log("=== Auto Bot: STOPPED ===")
    finally:
        # Always give the lock back, whatever path took us out of the loop.
        _release_lock()


# TazUO execs the script without setting __name__ to "__main__",
# so main() MUST be called at top level (same pattern as the original script).
main()
