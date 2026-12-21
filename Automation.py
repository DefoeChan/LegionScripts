import sys
import time
import re
import json
import os
import traceback

# --- Force fresh imports of bot modules on every run ---
# TazUO keeps sys.modules between script runs; without this, re-running the
# script after editing _Classes/_Functions/_Data silently executes stale bytecode.
for _stale in [m for m in list(sys.modules) if m.split(".")[0] in ("_Classes", "_Functions", "_Data")]:
    del sys.modules[_stale]

import _Functions.Functions as Functions
# NOTE: the line below must stay EXACTLY 'import API' (no trailing comment):
# the TazUO engine strips that exact line before running the script and injects
# the real game API object into builtins; it is kept only for IDE autocomplete.
import API
from _Classes.Class_Factory import ClassFactory
from _Data.Data_Items import FACETS

# --- Configuration ---
# Set to a role name (e.g. "RailWalker") to bypass skill-based detection for testing.
MANUAL_ROLE = None

# --- Orchestrator Logic ---

# --- File logging (multi-instance safe) ---
# TazUO has no stdout, and SysMsg is invisible when the client is minimized.
# With several clients on one machine we never share a file: each process writes
# to Logs/autobot_<character>_<YYYYMMDD>.log, so instances can't interleave or
# corrupt each other. Daily filenames rotate; old files are pruned on start.
LOG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Logs")
LOG_ERROR_RATE_SEC = 60.0
_LOG_ERROR_STATES = {}

def _log_path():
    try:
        os.makedirs(LOG_DIR, exist_ok=True)
    except Exception:
        pass
    char = ""
    try:
        player = getattr(API, "Player", None)
        if player is not None:
            char = str(getattr(player, "Name", "") or "")
    except Exception:
        pass
    safe = "".join(c for c in char if c.isalnum() or c in "-_")[:32]
    if not safe:
        safe = f"pid{os.getpid()}"
    return os.path.join(LOG_DIR, f"autobot_{safe}_{time.strftime('%Y%m%d')}.log")

def _log(level, msg):
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} [{level}] {msg}"
    try:
        with open(_log_path(), "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass
    return line

def _prune_logs(days=7):
    """Delete our own autobot_*.log files older than `days`."""
    try:
        if not os.path.isdir(LOG_DIR):
            return
        cutoff = time.time() - days * 86400
        for fn in os.listdir(LOG_DIR):
            if not (fn.startswith("autobot_") and fn.endswith(".log")):
                continue
            path = os.path.join(LOG_DIR, fn)
            try:
                if os.path.getmtime(path) < cutoff:
                    os.remove(path)
            except Exception:
                pass
    except Exception:
        pass

def Log(msg):
    """File log (always) + in-game SysMsg mirror."""
    _log("INFO", msg)
    try:
        API.SysMsg(msg, 117)  # yellow
    except Exception:
        pass

def LogError(msg):
    """File log always; SysMsg throttled per error signature (LOG_ERROR_RATE_SEC).

    Without the throttle, one persistent exception prints a full traceback every
    tick and floods the journal (and the log).
    """
    try:
        tb = traceback.format_exc()
    except Exception:
        tb = ""
    head = msg.strip().splitlines()[0] if msg and msg.strip() else "error"
    now = time.time()
    if now - _LOG_ERROR_STATES.get(head, 0.0) < LOG_ERROR_RATE_SEC:
        _log("ERROR", f"[suppressed] {head}")
        return
    _LOG_ERROR_STATES[head] = now
    _log("ERROR", msg + ("\n" + tb if tb else ""))
    try:
        API.SysMsg(f"ERROR: {msg}", 33)  # red
        for line in (tb.strip().splitlines() if tb else []):
            API.SysMsg(line, 33)  # red
    except Exception:
        pass


def DetermineRole():
    # NOTE: skill/role checks MUST go through the Functions helpers. The TazUO API
    # object has no GetBlacksmithSkill/IsKnight/etc., and API.GetSkill() returns
    # a Skill object (use .Value, which Functions.GetSkill already does).
    has_smith = Functions.GetBlacksmithSkill() >= 40.0
    has_tailor = Functions.GetTailoringSkill() >= 40.0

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
    elif Functions.GetSkill('Mining') >= 40.0:
        return "Archer Tamer" if Functions.IsSkillUp('Archery') else "Miner"
    elif Functions.GetSkill('Lumberjacking') >= 40.0:
        # Lumberjack is knight-like (sword/parry/tactics/bushido/chivalry) but carries
        # Lumberjacking, so it must be matched before IsKnight() swallows it.
        return "Lumberjack"
    elif (Functions.GetSkill('Animal Taming') >= 115.0
          and Functions.GetSkill('Animal Lore') >= 115.0
          and Functions.GetSkill('Veterinary') > 30.0
          and Functions.GetSkill('Magery') >= 100.0):
        # Tamer build: Taming 120 / Lore 120 / Vet 100 / Magery 100 / EI 100 /
        # Meditation 80 / Resisting Spells 100. High taming+lore WITH real Magery
        # -> mage-combat pet tank. Checked before IsArcherTamer()/IsKnight() so a
        # taming-heavy char is never misrouted (IsArcherTamer wants Archery/Chivalry
        # >= 40, which this build lacks, but the explicit check keeps it obvious).
        return "Tamer"
    elif Functions.IsKnight():
        return "Knight"
    elif Functions.IsArcherTamer():
        return "Archer Tamer"
    elif Functions.IsDiscordMage():
        return "Discord Mage"
    elif Functions.IsMage():
        return "Mage"
    elif Functions.HasWeaponSkillAbove30():
        return "Combat (Default)"
    # Last-resort inference when no marker skill matched: Tactics >= 40 fights
    # like a Knight, Magery >= 40 casts like a Mage. Checked in that order.
    if Functions.GetSkill('Tactics') >= 40.0:
        return "Knight"
    if Functions.GetSkill('Magery') >= 40.0:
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
# Progress watchdog
# ==========================================
# The single-instance lock only proves the loop is alive, not that the role is
# doing anything. If position/map don't change and nobody is aggro, the role is
# probably stuck (stuck pathfind, frozen menu, etc.) - flag it in the log.
# Limitation: this runs between ticks, so it catches roles that return without
# progress; it cannot interrupt a role stuck inside one infinite loop.
WATCHDOG_WARN_SEC = 180.0        # 3 min idle -> warning
WATCHDOG_RESTART_SEC = 900.0     # 15 min idle -> optional re-arm
WATCHDOG_RESTART = False         # True = call role.on_start() after the above
WATCHDOG_CHECK_SEC = 30.0        # re-evaluate idle state at most this often
WATCHDOG_COMBAT_CHECK_SEC = 5.0  # combat polling interval while idle

def _player_pos():
    player = getattr(API, "Player", None)
    if player is None:
        return None
    return (getattr(player, "X", None), getattr(player, "Y", None), getattr(player, "Z", None))

def _in_combat():
    try:
        return len(Functions.GetAggressiveMobs()) > 0
    except Exception:
        return False


def _ensure_remote_bridge():
    """Make sure the read-only remote bridge (Remote/RemoteBridge.py) is running
    in this client so external tools (TazUO-MCP) can inspect the game state.
    Never fatal: if it fails to start, the bot loop continues unaffected."""
    try:
        if API.IsScriptRunning("Remote/RemoteBridge.py"):
            return
        API.PlayScript("Remote/RemoteBridge.py")
        Log("Remote bridge started (Remote/RemoteBridge.py).")
    except Exception as be:
        LogError(f"Remote bridge start failed: {be}")


# ==========================================
# Main Bot Execution Loop
# ==========================================

def main():
    # --- Single-instance guard: never stack a 2nd loop on top of a live one ---
    if not _acquire_lock():
        Log("Auto Bot already running - ignoring this start (no double-loop).")
        return

    try:
        # Populate Functions context.
        # NOTE: Functions.py references the client as BOTH 'api' (lowercase) and 'API'
        # (uppercase, in ~140 call sites). Only the lowercase name was previously
        # injected, so every uppercase 'API.*' call raised NameError and was silently
        # swallowed by surrounding try/except - which is why pet feeding did nothing.
        # Bind both to the same live object so either spelling works.
        Functions.api = API
        Functions.API = API
        Functions.timers = {}

        Log("=== Auto Bot: ON ===")

        # Read-only remote bridge for external inspection (TazUO-MCP).
        _ensure_remote_bridge()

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

        role = ClassFactory.get_role(factory_name, API, Functions)
        if not role:
            Log(f"ERROR: Factory returned None for '{factory_name}'.")
            return

        # One-time pet scan: remember the tamed pet's name + serial NOW so per-tick
        # code (feeding / healing) never scans the mobile list for it again.
        try:
            Functions.RememberPet()
        except Exception as pe:
            LogError(f"RememberPet: {pe}")

        # Register this char + pet in _Data/friends.json (written in TazUO's
        # own friends.json format -- copy it over each client profile's
        # friends.json to update the in-game lists).
        try:
            Functions.SyncFriendsFile()
        except Exception as pe:
            LogError(f"SyncFriendsFile: {pe}")

        role.on_start()
        Log(f"Role '{role.name}' started. Entering main loop.")

        last_map = API.GetMap()
        last_pos = _player_pos()
        last_progress = time.time()
        last_combat_check = 0.0
        wd_warned = False
        last_touch = time.time()
        while not API.StopRequested:
            try:
                player = getattr(API, "Player", None)
                if player is None:
                    # Null context: the old while-condition dereferenced this
                    # outside the per-tick try and would kill the whole script.
                    Log("Player context lost (None) - waiting for it to return.")
                    API.Pause(1.0)
                    continue
                if player.IsDead:
                    break

                current_map = API.GetMap()
                if current_map != last_map:
                    Log(f"Map change: {last_map} -> {current_map}")
                    last_map = current_map

                pos = _player_pos()
                if pos != last_pos:
                    last_pos = pos
                    last_progress = time.time()
                    wd_warned = False
                elif time.time() - last_progress >= WATCHDOG_CHECK_SEC:
                    now = time.time()
                    if now - last_combat_check >= WATCHDOG_COMBAT_CHECK_SEC:
                        last_combat_check = now
                        if _in_combat():
                            # Fighting = activity; don't flag a tank that stands still.
                            last_progress = now
                            wd_warned = False
                        elif now - last_progress >= WATCHDOG_RESTART_SEC and WATCHDOG_RESTART and not wd_warned:
                            Log(f"WATCHDOG: no progress for {int(now - last_progress)}s - re-arming role '{role.name}'.")
                            try:
                                role.on_start()
                            except Exception:
                                LogError("Role re-arm (on_start) failed")
                            last_progress = now
                            wd_warned = True
                        elif now - last_progress >= WATCHDOG_WARN_SEC and not wd_warned:
                            Log(f"WATCHDOG: no movement/map change for {int(now - last_progress)}s with no aggro (role='{role.name}').")
                            wd_warned = True

                role.main_loop()
                try:
                    Functions.FieldCutHides()   # field-cut autoloooted hides for ANY role, every cycle (throttled internally to 3s)
                except Exception as ce:
                    LogError(f"FieldCutHides: {ce}")
                try:
                    Functions.FeedPetIfNeeded(role)   # feed a tamed pet every 2h while at home (no-op otherwise)
                except Exception as fe:
                    LogError(f"FeedPetIfNeeded: {fe}")
                try:
                    Functions.EnsurePetRemembered()   # lazy retry: re-scan every 60s for the first 10 min if the start-up scan missed the pet
                except Exception as pre:
                    LogError(f"EnsurePetRemembered: {pre}")
                try:
                    Functions.EnsurePetGuarding()     # one-shot at start: whisper 'All guard', retry until the journal confirms; no-op without a pet
                except Exception as ge:
                    LogError(f"EnsurePetGuarding: {ge}")
                try:
                    Functions.CheckRewardToken()   # announce reward tokens found in the backpack in guild channel (throttled to 10 min internally)
                except Exception as re_:
                    LogError(f"CheckRewardToken: {re_}")
                try:
                    Functions.HandleWornEquipment()   # durability < 10: recall home, unequip, drop in repair bag (throttled to 60s)
                except Exception as we_:
                    LogError(f"HandleWornEquipment: {we_}")
                try:
                    Functions.CheckRefurbishedBag()   # re-equip repaired items from the refurbished bag (throttled to 60s)
                except Exception as rb_:
                    LogError(f"CheckRefurbishedBag: {rb_}")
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
