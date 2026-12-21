# Configuration Constants

provocationCooldownSec = 10.2
bandageCooldownSec = 11.0      
chivHealCooldownSec = 2.5      
bushidoSpellCooldownSec = 2.0  
lootDelaySec = 5.0                  # Seconds to wait near a fresh corpse for autoloot to finish
petHealThresholdPct = 0.80          # Heal the Hiryu pet when its HP drops below this fraction of max
petHealCooldownSec = 3.0            # Cooldown between pet heals (Chivalry / Greater Heal)
petCureCooldownSec = 4.0            # Cooldown between pet poison cures
petFeedIntervalSec = 7200.0         # Feed a pet every 2 hours (only while at home, fridge reachable)
blacksmithCheckIntervalSec = 300.0  # Check ore/tool/pickaxe/pen/tongs/sewing/fletching/carpentry bags once every 5 minutes
bodCheckIntervalSec = 1860.0        # Check Blacksmith & Tailor vendors for BOD offers every 31 minutes (1860 sec)
SKIP_MISSING_COLORED_MATS = True    # Skip BODs requiring colored ingots/leather if not stocked in CRAFTING_RESOURCES_BAG
ACCEPT_LARGE_BODS = True            # Accept Large BODs when offered by vendors
WAYPOINT_DETECT_RANGE = 6           # Tile radius to detect and lock onto a rail-walking area set

# Mage Kiting Distance Settings
MAGE_MIN_SAFE_DIST = 5              # ArcherTamer kite trigger; the Mage/Tamer back-off rule is adjacent-only + 3 tiles (see Class_Mage)
MAGE_MAX_CAST_DIST = 8              # Move closer only if target is > 8 tiles away

# Combat Runebook Recall Toggle - recalls to a "Hunting ..." runebook spot after unloading at home
ENABLE_HUNTING_RUNEBOOK_RECALL = True
# Deploy books ("Hunting ..."): ALL 1-16 locations of each book are farming spots.
# The script still scans the book's gump and rotates over exactly the marked runes,
# so an unmarked rune is never recalled to. HUNTING_MARKED_RUNES_PER_BOOK is only a
# FALLBACK if that scan can't read the book: it then assumes runes 1..N are marked.
HUNTING_MARKED_RUNES_PER_BOOK = 16

# Home drop-off (bag) location is read from the '[Tokuno - Bleu Castle]' rail in
# _Rail/ (see Functions.GetHomeBagWaypoint). No hardcoded coordinate here.

# Stock Targets
PICKAXE_STOCK_TARGET = 100
PEN_STOCK_TARGET = 20
TONGS_STOCK_TARGET = 20
SKILLET_STOCK_TARGET = 20   # skillets wear out with use (cooking), keep a healthy stack
SEWING_KIT_STOCK_TARGET = 20
FLETCHING_TOOL_STOCK_TARGET = 20
DRAW_KNIFE_STOCK_TARGET = 20



# ------------------------------------------------------------------ #
#  GUILD PROTECTION -- your guild is 100% your own bot accounts.
#  List every bot account's CHARACTER NAME (exactly as in-game).
#  With zero serials this protects:
#    * the character itself   (name matches exactly)
#    * ALL of its pets        (pets are named '<CharName> <Type>',
#                              e.g. 'Defoe Hiryu' is covered by 'Defoe')
#  Pets tamed later are protected automatically - nothing to update.
# ------------------------------------------------------------------ #
GUILD_CHARACTER_NAMES = [
    # "Defoe",
    # "YourOtherBot",
]

# Last-resort serial blocklist: paste a serial here only if some mobile
# still gets mis-targeted and the name lists above don't cover it.
# Hex or decimal ints both work.
NEVER_TARGET_SERIALS = []
