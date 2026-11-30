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
LOG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "automation.log")

# Set to a role name (e.g. "RailWalker") to bypass skill-based detection for testing.
MANUAL_ROLE = None

# --- Orchestrator Logic ---

def Log(msg):
    """Write to both the in-game SysMsg and a log file so you can always see what's happening."""
    timestamp = time.strftime("%H:%M:%S")
    line = f"[{timestamp}] {msg}"
    try:
        API.SysMsg(line, 117)  # yellow
    except Exception:
        pass
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass

def LogError(msg):
    """Log an error with full traceback to file, and a short message in-game."""
    tb = traceback.format_exc()
    try:
        API.SysMsg(f"ERROR: {msg}", 33)  # red
    except Exception:
        pass
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"[{time.strftime('%H:%M:%S')}] ERROR: {msg}\n{tb}\n")
    except Exception:
        pass


def DetermineRole():
    # NOTE: skill/role checks MUST go through the Utils helpers. The TazUO API
    # object has no GetBlacksmithSkill/IsKnight/etc., and API.GetSkill() returns
    # a Skill object (use .Value, which Utils.GetSkill already does).
    has_smith = Utils.GetBlacksmithSkill() >= 40.0
    has_tailor = Utils.GetTailoringSkill() >= 40.0

    if (
        Utils.GetSkill('Mining') >= 40.0
        and Utils.GetSkill('Magery') >= 100.0
        and Utils.GetSkill('Meditation') >= 100.0
        and Utils.GetSkill('Animal Taming') >= 100.0
        and Utils.GetSkill('Animal Lore') >= 100.0
    ):
        return "Miner"
    elif has_smith and has_tailor:
        return "Crafter"
    elif has_smith:
        return "Blacksmith"
    elif has_tailor:
        return "Tailor"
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
    return "Unknown"


# ==========================================
# Main Bot Execution Loop
# ==========================================

def main():
    # Populate Utils context
    Utils.api = API
    Utils.timers = {}

    Log("=== Auto Bot: ON ===")

    # Wait for player to be ready
    while not API.StopRequested:
        if API.Player and not API.Player.IsDead:
            break
        API.Pause(0.5)

    if API.StopRequested:
        return

    characterRole = MANUAL_ROLE or DetermineRole()
    Log(f"=== Role Detected: {characterRole} ===")

    # Map roles that need the same handler
    role_aliases = {
        "Crafter": "Blacksmith",   # Crafter uses Blacksmith BOD logic
        "Tailor": "Blacksmith",    # Tailor also handled by Blacksmith role (BODs)
        "Combat (Default)": "Knight"  # Default combat uses Knight logic
    }
    factory_name = role_aliases.get(characterRole, characterRole)

    if characterRole == "Unknown":
        Log("ERROR: No role matched. Check your character's skills.")
        return

    role = RoleFactory.get_role(factory_name, API, Utils)
    if not role:
        Log(f"ERROR: Factory returned None for '{factory_name}'.")
        return

    role.on_start()
    Log(f"Role '{role.name}' started. Entering main loop.")

    last_map = API.GetMap()
    while not API.StopRequested and not API.Player.IsDead:
        try:
            current_map = API.GetMap()
            if current_map != last_map:
                Log(f"Map change: {last_map} -> {current_map}")
                last_map = current_map
            role.main_loop()
            API.Pause(0.2)
        except Exception as e:
            LogError(f"{role.name} main_loop: {e}")
            API.Pause(5.0)

    Log("=== Auto Bot: STOPPED ===")

# TazUO execs the script without setting __name__ to "__main__",
# so main() MUST be called at top level (same pattern as the original script).
main()
