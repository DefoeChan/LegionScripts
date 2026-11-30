# Legion Scripts: Automation Agents

## Project Overview
This project is an automated botting system for the **UO Crossroads** (ML-era) shard, using the **TazUO** client and the **Legion Scripts** API. The goal is a 24/7 autonomous operation with distinct roles assigned to specific character skillsets.

## Core Instructions & Rules
- **BOD Handling:** Only the **Blacksmith** role is responsible for Bulk Order Deeds (BODs). 
    - **Miner** and all other roles are prohibited from performing BOD operations.
    - Blacksmith will:
        - Periodically check Blacksmith vendors for new offers.
        - Fill and turn in Small Blacksmith BODs found in the backpack.
- **Role-Based Logic:** Each role is encapsulated within its own class in `_Roles/`.
- **Automation Loop:** The `Automation.py` orchestrator determines the character's role and manages the execution of that role's `main_loop`.

## Folder & File Structure

### Root Directory
- `Automation.py`: The main orchestrator and entry point.
- `AGENTS.md`: Project documentation and agent instructions.
- `API.py`: Interface for the TazUO client.
- `LegionScripts.csproj`: Project configuration.

### `_Data/` (Configuration & Data)
- `Data_Config.py`: Global configuration settings (timers, serials, etc.).
- `Data_Items.py`: Item IDs for crafting, mining, and BODs.
- `Data_Materials.py`: Material definitions (colors, hues, names).
- `Data_BOD.py`: Specific BOD item requirements and mappings.
- `Data_Mining.py`: Mining-specific data (ore types, node locations).

### `_Roles/` (Agent Role Implementations)
Each file contains a class inheriting from `RoleBase`, defining the behavior for that role.
- `Role_Blacksmith.py`: Handles blacksmithing, smelting, and **BOD turn-ins**.
- `Role_Miner.py`: Handles mining cycles and home unloading.
- `Role_Mage.py`: Handles combat, magery, and meditation.
- `Role_Knight.py`: Handles combat and tanking.
- `Role_ArcherTamer.py`: Handles archery and animal taming.
- `Role_Bowyer.py`: Handles bow making.
- `Role_Cook.py`: Handles cooking.
- `Role_Lumberjack.py`: Handles woodcutting.
- `Role_Tailor.py`: Handles tailoring (BODs handled by Blacksmith).
- `Role_Factory.py`: The factory class that maps role names to their respective classes.
- `Role_DiscordMage.py`: Specialized magic role.
- `Role_WraithTamer.py`: Specialized taming role.
- `Role_TreasureHunter.py`: Specialized looting role.

### `_Rail/` (Navigation Data)
- Contains `.txt` files defining rail/pathing information for different regions (e.g., `Rail_Felucca.txt`, `Rail_Ilshenar.txt`).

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
