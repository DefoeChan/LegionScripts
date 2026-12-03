# Configuration Constants

provocationCooldownSec = 10.2
bandageCooldownSec = 11.0      
chivHealCooldownSec = 2.5      
bushidoSpellCooldownSec = 2.0  
lootDelaySec = 5.0                  # Seconds to wait near a fresh corpse for autoloot to finish
petHealThresholdPct = 0.80          # Heal the Hiryu pet when its HP drops below this fraction of max
petHealCooldownSec = 3.0            # Cooldown between pet heals (Chivalry / Greater Heal)
petCureCooldownSec = 4.0            # Cooldown between pet poison cures
blacksmithCheckIntervalSec = 300.0  # Check ore/tool/pickaxe/pen/tongs/sewing/fletching/carpentry bags once every 5 minutes
bodCheckIntervalSec = 1860.0        # Check Blacksmith & Tailor vendors for BOD offers every 31 minutes (1860 sec)
SKIP_MISSING_COLORED_MATS = True    # Skip BODs requiring colored ingots/leather if not stocked in CRAFTING_RESOURCES_BAG
ACCEPT_LARGE_BODS = True            # Accept Large BODs when offered by vendors
WAYPOINT_DETECT_RANGE = 6           # Tile radius to detect and lock onto a rail-walking area set

# Mage Kiting Distance Settings
MAGE_MIN_SAFE_DIST = 5              # Back off if any aggressive mob gets within <= 5 tiles
MAGE_MAX_CAST_DIST = 8              # Move closer only if target is > 8 tiles away

# Combat Runebook Recall Toggle (keep False until "Hunting ..." runebooks are created)
ENABLE_HUNTING_RUNEBOOK_RECALL = False

# Home drop-off (bag) location is read from the '[Tokuno - Bleu Castle]' rail in
# _Rail/ (see Utils.GetHomeBagWaypoint). No hardcoded coordinate here.

# Stock Targets
PICKAXE_STOCK_TARGET = 100
PEN_STOCK_TARGET = 20
TONGS_STOCK_TARGET = 20
SEWING_KIT_STOCK_TARGET = 20
FLETCHING_TOOL_STOCK_TARGET = 20
DRAW_KNIFE_STOCK_TARGET = 20

