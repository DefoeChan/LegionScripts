# Legion Scripts: Automation Agents

## Project Overview
This project is an automated botting system for the **UO Crossroads** (ML-era) shard, using the **TazUO** client and the **Legion Scripts** API. The goal is a 24/7 autonomous operation with distinct roles assigned to specific character skillsets.

## Core Instructions & Rules
- **BOD Handling:** Only the **Blacksmith** role is responsible for Bulk Order Deeds (BODs). 
    - **Miner** and all other roles are prohibited from performing BOD operations.
    - Blacksmith will:
        - Periodically check Blacksmith vendors for new offers.
        - Fill and turn in Small Blacksmith BODs found in the backpack.
- **Role-Based Logic:** Each class is encapsulated within its own class in `_Classes/` (all inherit from `Class_Base.ClassBase`).
- **Automation Loop:** The `Automation.py` orchestrator determines the character's role and manages the execution of that role's `main_loop`.
- **Movement Speed:** Always **Run** when moving, EXCEPT on **Felucca**, where you must **Walk** (running around towns risks guard aggro). Enforced by passing `use_walk=(facet == "Felucca")` to `Functions.RunToTile()`.
- **Waypoint Precision:** A waypoint counts as reached only when standing on the **exact tile**, EXCEPT on **Felucca**, where a **3x3** around the tile is acceptable. Enforced by `ARRIVE_RADIUS_EXACT = 0` vs `ARRIVE_RADIUS_FELUCCA = 1` in `_Functions/RailWalker.py`.

## Rail Walker (Waypoint Navigation)
`_Functions/RailWalker.py` (`RailWalker`) walks pre-saved waypoint "rails". One plain-text file per facet lives in `_Rail/`:
`rail_felucca.txt`, `rail_trammel.txt`, `rail_ilshenar.txt`, `rail_malas.txt`, `rail_tokuno.txt`, `rail_termur.txt`.

**File format** (easy to edit by hand):
```
[Area Name]                 <- starts a new NAMED rail (a route walked in order)
BOX: nwX,nwY seX,seY        <- the square that ACTIVATES this rail:
                              nwX,nwY = your NORTHWEST-most point (smallest x,y)
                              seX,seY = your SOUTHEAST-most point  (biggest  x,y)
X,Y  or  X,Y,Z              <- one waypoint per line; Z is optional (only a real other-floor WP)
#                           <- comment
```

**Rules:**
- A rail only **starts** when the character walks **inside its BOX**. Once active it is **not dropped** if you step outside the box (a final WP may sit just past a gate/bridge) — it keeps walking until the last waypoint is reached, then stops.
- If several boxes overlap at your position, the rail with the **nearest waypoint** wins. A facet file can hold many rails (surface + dungeons share the same `map.mul`).
- When you are outside every box the walker stays **silent** (no journal spam) — free roaming.
- Waypoints may carry an optional Z floor; omit Z for normal ground-level rails.

## Folder & File Structure

### Root Directory
- `Automation.py`: The main orchestrator and entry point.
- `AGENTS.md`: Project documentation and agent instructions.
- `API.py`: Interface for the TazUO client.
- `LegionScripts.csproj`: Project configuration.

## Durability / Repair Cycle
`Functions.HandleWornEquipment()` (every 60s, all classes): equipped item with durability < 10 (parsed from OPL `Durability: N / M`) -> recall home, unequip, drop in repair bag `0x40E09C76`, serial remembered. `Class_Blacksmith.HandleRepairCycle()` (priority in its loop): repair-bag item -> backpack -> correct tool (Fletcher's Tool for bows, Tongs for metal, Sewing Kit otherwise) -> crafting gump `0x38920ABD` -> Repair Item button 42 -> target item -> refurbished bag `0x40E09C6D`. `Functions.CheckRefurbishedBag()` (every 60s): re-equip remembered serials from the refurbished bag.

### `_Data/` (Configuration & Data)
- `Data_Config.py`: Global configuration settings (timers, serials, etc.).
- `Data_Items.py`: Item IDs for crafting, mining, and BODs.
- `Data_Materials.py`: Material definitions (colors, hues, names).
- `Data_BOD.py`: Specific BOD item requirements and mappings.
- `Data_Minable.py`: Mining-specific data (ore types, node locations).
- `friends.json`: Guild friend serials in TazUO's own friends.json format. Written/maintained by `Functions.SyncFriendsFile()` at start-up; copy it over each client profile's `friends.json` (`Data/Profiles/<account>/<server>/<character>/`) to update the in-game lists.

### `_Classes/` (Agent Class Implementations)
Each file contains a class inheriting from `ClassBase` (`Class_Base.py`), defining the behavior for that role.
- `Class_Base.py`: The base class all roles inherit from.
- `Class_Factory.py`: The factory class that maps role names to their respective classes.
- `RailWalker.py (`_Functions/`)`: Walks pre-saved waypoint rails (see "Rail Walker" section above).
- `Class_Blacksmith.py`: Handles blacksmithing, smelting, and **BOD turn-ins**.
- `Class_Miner.py`: Handles mining cycles and home unloading.
- `Class_Mage.py`: Handles combat, magery, and meditation.
- `Class_Knight.py`: Handles combat and tanking.
- `Class_ArcherTamer.py`: Handles archery and animal taming.
- `Class_Tamer.py`: Mage-combat pet tank (Taming/Lore 115+, Vet 30+, Magery 100+). Subclasses Class_Mage: Energy Bolt combat, meditation, corpse looting. Kites adjacent-only (backs off 3 tiles only when an enemy is directly next to it); while bandaging an injured pet (vet > 30, not hurt) it holds and keeps following the pet instead of backing off.
- `Class_Bowyer.py`: Handles bow making.
- `Class_Cook.py`: Handles cooking.
- `Class_Lumberjack.py`: Handles woodcutting.
- `Class_DiscordMage.py`: Specialized magic role.
- `Class_WraithTamer.py`: Specialized taming role.
- `Class_TreasureHunter.py`: Specialized looting role.

### `_Rail/` (Navigation Data)
- One waypoint file per facet: `rail_felucca.txt`, `rail_trammel.txt`, `rail_ilshenar.txt`, `rail_malas.txt`, `rail_tokuno.txt`, `rail_termur.txt`. Format and activation rules are in the "Rail Walker" section above.

### `_Utils/` (Helper Modules)
- `Utils.py`: Common utility functions (timers, movement helpers, etc.).

## Technical Stack
- **Client:** TazUO
- **Language:** Python 3
- **API:** Legion Scripts API
- **Environment:** ML-era UO Shard (Crossroads)

## ⚠️ Development Instruction
- **Mandatory Save Location**: All code changes and file updates MUST be saved to `C:\Games\The Crossroads\TazUO\LegionScripts`. Always ensure the target directory is updated after development.
- **Do NOT Modify API.py**: `API.py` is the TazUO client interface file — it is read-only. Never edit it (including its docstrings). All changes go in the project files: `Automation.py`, `_Data/`, `_Roles/`, `_Rail/`, `_Utils/`.
