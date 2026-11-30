import sys
import time
import re
import json
import os
import API

# ==========================================
# Configuration
# ==========================================

provocationCooldownSec = 10.2
bandageCooldownSec = 11.0      
chivHealCooldownSec = 2.5      
bushidoSpellCooldownSec = 2.0  
lootDelaySec = 2.0                  # Seconds to wait near a fresh corpse for autoloot to finish
blacksmithCheckIntervalSec = 300.0  # Check ore/tool/pickaxe/pen/tongs/sewing/fletching/carpentry bags once every 5 minutes
bodCheckIntervalSec = 1860.0        # Check Blacksmith & Tailor vendors for BOD offers every 31 minutes (1860 sec)
WAYPOINT_DETECT_RANGE = 6           # Tile radius to detect and lock onto a rail-walking area set

# Mage Kiting Distance Settings
MAGE_MIN_SAFE_DIST = 5              # Back off if any aggressive mob gets within <= 5 tiles
MAGE_MAX_CAST_DIST = 8              # Move closer only if target is > 8 tiles away

# Combat Runebook Recall Toggle (keep False until "Hunting ..." runebooks are created)
ENABLE_HUNTING_RUNEBOOK_RECALL = False

# Direct Home Destination Coordinates after recalling home
HOME_DEST_X = 765
HOME_DEST_Y = 1160
HOME_DEST_Z = 25

instruments = [0x0E9E, 0x2805, 0x0E9C, 0x0EB3, 0x0EB1, 0x0EB2, 0x0E9D]
bandageItemID = 0x0E21
goldItemID = 0x0EED
pickaxeItemID = 0x0E86
penItemID = 0x0FBF
tongsItemID = 0x0FBB
sewingKitItemID = 0x0F9D
fletchingToolItemID = 0x1022
drawKnifeItemID = 0x10E4
scissorsItemID = 0x0F9E

dropChestSerial = 0x4039D1EA
goldBagSerial = 0x400F9448           # Dedicated bag for unloading gold coins (0x0EED)
oreBagSerial = 0x4039D1EA            # Container/bag where Miner drops raw ore (update if separate from dropChestSerial)
forgeSerial = 0x00000000             # Set specific Forge serial, or leave 0x00000000 to auto-detect nearby forge
pickaxeSupplyBagSerial = 0x400DA706
penSupplyBagSerial = 0x40A9FA04      # Dedicated bag for crafted Scribe's Pens
smithHammerBagSerial = 0x40961EE5    # Dedicated bag for crafted Tongs / Blacksmithy tools
sewingKitBagSerial = 0x40961EE6      # Dedicated bag for crafted Sewing Kits
fletchingToolBagSerial = 0x409F795C  # Dedicated bag for crafted Fletcher's Tools
carpentryToolBagSerial = 0x409F7963  # Dedicated bag for crafted Draw Knives / Carpentry tools
tinkerToolBagSerial = 0x400F9444
CRAFTING_RESOURCES_BAG = 0x400DA707  # Crafting resources bag where ingots, cloth, leather, and rare mining gems are stored
ingotBagSerial = CRAFTING_RESOURCES_BAG
ingotItemID = 0x1BF2
ingotColor = 0x0000
tinkerToolItemID = 0x1EB8

# BOD & Vendor Configuration
blacksmithVendorSerial = 0x00000000  # Set Blacksmith NPC serial, or leave 0x00000000 to auto-detect nearby Blacksmith NPC
tailorVendorSerial = 0x00000000      # Set Tailor NPC serial, or leave 0x00000000 to auto-detect nearby Tailor NPC
trashBarrelSerial = 0x00000000       # Set Trash Barrel serial, or leave 0x00000000 to auto-detect nearby Trash Barrel (0x0E77)
bodBookSerial = 0x00000000           # Optional Bulk Order Book (0x2259) serial to store Large/skipped BODs
BOD_VENDOR_CONTEXT_INDEX = 1         # Vendor context menu index for "Bulk Order Info" (1 on standard ServUO/OSI)
ACCEPT_LARGE_BODS = True             # Accept Large BODs when offered by vendors
SKIP_MISSING_COLORED_MATS = True     # Skip BODs requiring colored ingots/leather if not stocked in CRAFTING_RESOURCES_BAG

# Stock Targets
PICKAXE_STOCK_TARGET = 100
PEN_STOCK_TARGET = 20
TONGS_STOCK_TARGET = 20
SEWING_KIT_STOCK_TARGET = 20
FLETCHING_TOOL_STOCK_TARGET = 20
DRAW_KNIFE_STOCK_TARGET = 20

# Rare Mining Gem Graphic ItemIDs
# Blue Diamond, Brilliant Amber, Dark Sapphire, Ecru Citrine, Fire Ruby, Perfect Emerald, Turquoise, White Pearl
rareMiningGemIDs = [
    0x3198,  # Blue Diamond
    0x3199,  # Brilliant Amber
    0x3192,  # Dark Sapphire
    0x3195,  # Ecru Citrine
    0x3197,  # Fire Ruby
    0x3194,  # Perfect Emerald
    0x3193,  # Turquoise
    0x3196   # White Pearl
]

# Recorded Crafting Gump ID & Tinkering Button IDs (0x38920ABD)
craftingGumpID = 0x38920ABD
tinkeringGumpID = 0x38920ABD
tinkerToolGumpButton = 23
drawKnifeGumpButton = 37
sewingKitGumpButton = 44
tongsGumpButton = 86
pickaxeGumpButton = 114
fletchingToolGumpButton = 142
scribePenGumpButton = 156

# BOD Graphic & Gump IDs
bodItemID = 0x2258
bodBookItemID = 0x2259
trashBarrelGraphicID = 0x0E77
SMALL_BOD_GUMP_IDS = (0x54F555DF, 0x9BADE6EA)
LARGE_BOD_GUMP_IDS = (0x29591502, 0xBE0DAD1E)
BOD_OFFER_GUMP_IDS = (0x9BADE6EA, 0xBE0DAD1E)

# Tailoring Material Graphic IDs
clothItemIDs = [0x1766, 0x1767, 0x1765, 0x1768]
boltOfClothItemIDs = [0x0F95, 0x0F96, 0x0F97, 0x0F98, 0x0F99, 0x0F9A, 0x0F9B, 0x0F9C]
leatherItemIDs = [0x1081, 0x1067]
hideItemIDs = [0x1078, 0x1079]

# Crafting Gump Material Selection (Button 7 opens material menu in 0x38920ABD)
CRAFT_MATERIAL_MENU_BUTTON = 7

INGOT_MATERIALS = {
    "iron":        {"hue": 0x0000, "btn": 6},
    "dull copper": {"hue": 0x0973, "btn": 13},
    "shadow iron": {"hue": 0x0966, "btn": 20},
    "copper":      {"hue": 0x096D, "btn": 27},
    "bronze":      {"hue": 0x0972, "btn": 34},
    "gold":        {"hue": 0x08A5, "btn": 41},
    "golden":      {"hue": 0x08A5, "btn": 41},
    "agapite":     {"hue": 0x0979, "btn": 48},
    "verite":      {"hue": 0x089F, "btn": 55},
    "valorite":    {"hue": 0x08AB, "btn": 62},
}

LEATHER_MATERIALS = {
    "regular": {"hue": 0x0000, "btn": 6},
    "spined":  {"hue": 0x08AC, "btn": 13},
    "horned":  {"hue": 0x0845, "btn": 20},
    "barbed":  {"hue": 0x0851, "btn": 27},
}

# Embedded Blacksmithy Small BOD Item Database (Standard ServUO/OSI 0x38920ABD Buttons)
# Format: "bod item name": {"itemID": graphic, "catBtn": category_button, "itemBtn": item_button, "res": "ingot", "cost": amount}
BLACKSMITH_BOD_ITEMS = {
    # Category 0 (btn 1): Metal Armor
    "ringmail gloves":    {"itemID": 0x13EB, "catBtn": 1,  "itemBtn": 2,  "res": "ingot", "cost": 10},
    "ringmail leggings":  {"itemID": 0x13F0, "catBtn": 1,  "itemBtn": 9,  "res": "ingot", "cost": 16},
    "ringmail sleeves":   {"itemID": 0x13EE, "catBtn": 1,  "itemBtn": 16, "res": "ingot", "cost": 14},
    "ringmail tunic":     {"itemID": 0x13EC, "catBtn": 1,  "itemBtn": 23, "res": "ingot", "cost": 18},
    "chainmail coif":     {"itemID": 0x13BB, "catBtn": 1,  "itemBtn": 30, "res": "ingot", "cost": 10},
    "chainmail leggings": {"itemID": 0x13BE, "catBtn": 1,  "itemBtn": 37, "res": "ingot", "cost": 18},
    "chainmail tunic":    {"itemID": 0x13BF, "catBtn": 1,  "itemBtn": 44, "res": "ingot", "cost": 20},
    "platemail arms":     {"itemID": 0x1410, "catBtn": 1,  "itemBtn": 51, "res": "ingot", "cost": 18},
    "platemail gloves":   {"itemID": 0x1414, "catBtn": 1,  "itemBtn": 58, "res": "ingot", "cost": 12},
    "platemail gorget":   {"itemID": 0x1413, "catBtn": 1,  "itemBtn": 65, "res": "ingot", "cost": 10},
    "platemail legs":     {"itemID": 0x1411, "catBtn": 1,  "itemBtn": 72, "res": "ingot", "cost": 20},
    "platemail tunic":    {"itemID": 0x1415, "catBtn": 1,  "itemBtn": 79, "res": "ingot", "cost": 25},
    "female plate":       {"itemID": 0x1C04, "catBtn": 1,  "itemBtn": 86, "res": "ingot", "cost": 20},

    # Category 1 (btn 8): Helmets
    "bascinet":           {"itemID": 0x140C, "catBtn": 8,  "itemBtn": 2,  "res": "ingot", "cost": 15},
    "close helmet":       {"itemID": 0x1408, "catBtn": 8,  "itemBtn": 9,  "res": "ingot", "cost": 15},
    "helmet":             {"itemID": 0x140A, "catBtn": 8,  "itemBtn": 16, "res": "ingot", "cost": 15},
    "norse helm":         {"itemID": 0x140E, "catBtn": 8,  "itemBtn": 23, "res": "ingot", "cost": 15},
    "plate helm":         {"itemID": 0x1412, "catBtn": 8,  "itemBtn": 30, "res": "ingot", "cost": 15},

    # Category 2 (btn 15): Shields
    "buckler":            {"itemID": 0x1B73, "catBtn": 15, "itemBtn": 2,  "res": "ingot", "cost": 10},
    "bronze shield":      {"itemID": 0x1B72, "catBtn": 15, "itemBtn": 9,  "res": "ingot", "cost": 12},
    "heater shield":      {"itemID": 0x1B76, "catBtn": 15, "itemBtn": 16, "res": "ingot", "cost": 18},
    "metal shield":       {"itemID": 0x1B7B, "catBtn": 15, "itemBtn": 23, "res": "ingot", "cost": 14},
    "metal kite shield":  {"itemID": 0x1B74, "catBtn": 15, "itemBtn": 30, "res": "ingot", "cost": 16},
    "tear kite shield":   {"itemID": 0x1B79, "catBtn": 15, "itemBtn": 37, "res": "ingot", "cost": 8},

    # Category 3 (btn 22): Bladed
    "broadsword":         {"itemID": 0x0F5E, "catBtn": 22, "itemBtn": 2,  "res": "ingot", "cost": 10},
    "cutlass":            {"itemID": 0x1441, "catBtn": 22, "itemBtn": 9,  "res": "ingot", "cost": 8},
    "dagger":             {"itemID": 0x0F51, "catBtn": 22, "itemBtn": 16, "res": "ingot", "cost": 3},
    "katana":             {"itemID": 0x13FF, "catBtn": 22, "itemBtn": 23, "res": "ingot", "cost": 8},
    "kryss":              {"itemID": 0x1401, "catBtn": 22, "itemBtn": 30, "res": "ingot", "cost": 8},
    "longsword":          {"itemID": 0x0F61, "catBtn": 22, "itemBtn": 37, "res": "ingot", "cost": 12},
    "scimitar":           {"itemID": 0x13B6, "catBtn": 22, "itemBtn": 44, "res": "ingot", "cost": 10},
    "viking sword":       {"itemID": 0x13B9, "catBtn": 22, "itemBtn": 51, "res": "ingot", "cost": 14},

    # Category 4 (btn 29): Axes
    "axe":                {"itemID": 0x0F49, "catBtn": 29, "itemBtn": 2,  "res": "ingot", "cost": 14},
    "battle axe":         {"itemID": 0x0F47, "catBtn": 29, "itemBtn": 9,  "res": "ingot", "cost": 14},
    "double axe":         {"itemID": 0x0F4B, "catBtn": 29, "itemBtn": 16, "res": "ingot", "cost": 12},
    "executioner's axe":  {"itemID": 0x0F45, "catBtn": 29, "itemBtn": 23, "res": "ingot", "cost": 14},
    "large battle axe":   {"itemID": 0x13FB, "catBtn": 29, "itemBtn": 30, "res": "ingot", "cost": 12},
    "two handed axe":     {"itemID": 0x1443, "catBtn": 29, "itemBtn": 37, "res": "ingot", "cost": 16},
    "war axe":            {"itemID": 0x13B0, "catBtn": 29, "itemBtn": 44, "res": "ingot", "cost": 16},

    # Category 5 (btn 36): Polearms
    "bardiche":           {"itemID": 0x0F4D, "catBtn": 36, "itemBtn": 2,  "res": "ingot", "cost": 18},
    "halberd":            {"itemID": 0x143E, "catBtn": 36, "itemBtn": 9,  "res": "ingot", "cost": 20},
    "short spear":        {"itemID": 0x1403, "catBtn": 36, "itemBtn": 16, "res": "ingot", "cost": 6},
    "spear":              {"itemID": 0x0F62, "catBtn": 36, "itemBtn": 23, "res": "ingot", "cost": 12},
    "war fork":           {"itemID": 0x1405, "catBtn": 36, "itemBtn": 30, "res": "ingot", "cost": 12},

    # Category 6 (btn 43): Bashing
    "hammer pick":        {"itemID": 0x143D, "catBtn": 43, "itemBtn": 2,  "res": "ingot", "cost": 16},
    "mace":               {"itemID": 0x0F5C, "catBtn": 43, "itemBtn": 9,  "res": "ingot", "cost": 6},
    "maul":               {"itemID": 0x143B, "catBtn": 43, "itemBtn": 16, "res": "ingot", "cost": 10},
    "war mace":           {"itemID": 0x1407, "catBtn": 43, "itemBtn": 23, "res": "ingot", "cost": 14},
    "war hammer":         {"itemID": 0x1439, "catBtn": 43, "itemBtn": 30, "res": "ingot", "cost": 16},
}

# Embedded Tailoring Small BOD Item Database (Standard ServUO/OSI 0x38920ABD Buttons)
TAILOR_BOD_ITEMS = {
    # Category 0 (btn 1): Hats
    "skullcap":             {"itemID": 0x1544, "catBtn": 1,  "itemBtn": 2,  "res": "cloth",   "cost": 2},
    "bandana":              {"itemID": 0x1540, "catBtn": 1,  "itemBtn": 9,  "res": "cloth",   "cost": 2},
    "floppy hat":           {"itemID": 0x1713, "catBtn": 1,  "itemBtn": 16, "res": "cloth",   "cost": 11},
    "cap":                  {"itemID": 0x1715, "catBtn": 1,  "itemBtn": 23, "res": "cloth",   "cost": 11},
    "wide-brim hat":        {"itemID": 0x1714, "catBtn": 1,  "itemBtn": 30, "res": "cloth",   "cost": 12},
    "straw hat":            {"itemID": 0x1717, "catBtn": 1,  "itemBtn": 37, "res": "cloth",   "cost": 10},
    "tall straw hat":       {"itemID": 0x1716, "catBtn": 1,  "itemBtn": 44, "res": "cloth",   "cost": 13},
    "wizard's hat":         {"itemID": 0x1718, "catBtn": 1,  "itemBtn": 51, "res": "cloth",   "cost": 15},
    "bonnet":               {"itemID": 0x1719, "catBtn": 1,  "itemBtn": 58, "res": "cloth",   "cost": 11},
    "feathered hat":        {"itemID": 0x171A, "catBtn": 1,  "itemBtn": 65, "res": "cloth",   "cost": 12},
    "tricorne hat":         {"itemID": 0x171B, "catBtn": 1,  "itemBtn": 72, "res": "cloth",   "cost": 12},
    "jester hat":           {"itemID": 0x171C, "catBtn": 1,  "itemBtn": 79, "res": "cloth",   "cost": 15},

    # Category 1 (btn 8): Shirts & Pants
    "doublet":              {"itemID": 0x1F7B, "catBtn": 8,  "itemBtn": 2,  "res": "cloth",   "cost": 8},
    "shirt":                {"itemID": 0x1517, "catBtn": 8,  "itemBtn": 9,  "res": "cloth",   "cost": 8},
    "fancy shirt":          {"itemID": 0x1EFD, "catBtn": 8,  "itemBtn": 16, "res": "cloth",   "cost": 8},
    "tunic":                {"itemID": 0x1FA1, "catBtn": 8,  "itemBtn": 23, "res": "cloth",   "cost": 12},
    "surcoat":              {"itemID": 0x1FFD, "catBtn": 8,  "itemBtn": 30, "res": "cloth",   "cost": 14},
    "plain dress":          {"itemID": 0x1F01, "catBtn": 8,  "itemBtn": 37, "res": "cloth",   "cost": 10},
    "fancy dress":          {"itemID": 0x1F00, "catBtn": 8,  "itemBtn": 44, "res": "cloth",   "cost": 12},
    "cloak":                {"itemID": 0x1515, "catBtn": 8,  "itemBtn": 51, "res": "cloth",   "cost": 14},
    "robe":                 {"itemID": 0x1F03, "catBtn": 8,  "itemBtn": 58, "res": "cloth",   "cost": 16},
    "jester suit":          {"itemID": 0x1F9F, "catBtn": 8,  "itemBtn": 65, "res": "cloth",   "cost": 24},
    "short pants":          {"itemID": 0x152E, "catBtn": 8,  "itemBtn": 72, "res": "cloth",   "cost": 6},
    "long pants":           {"itemID": 0x1539, "catBtn": 8,  "itemBtn": 79, "res": "cloth",   "cost": 8},
    "kilt":                 {"itemID": 0x1537, "catBtn": 8,  "itemBtn": 86, "res": "cloth",   "cost": 8},
    "skirt":                {"itemID": 0x1516, "catBtn": 8,  "itemBtn": 93, "res": "cloth",   "cost": 10},

    # Category 2 (btn 15): Miscellaneous
    "body sash":            {"itemID": 0x1541, "catBtn": 15, "itemBtn": 2,  "res": "cloth",   "cost": 4},
    "half apron":           {"itemID": 0x153B, "catBtn": 15, "itemBtn": 9,  "res": "cloth",   "cost": 6},
    "full apron":           {"itemID": 0x153D, "catBtn": 15, "itemBtn": 16, "res": "cloth",   "cost": 10},

    # Category 3 (btn 22): Footwear
    "sandals":              {"itemID": 0x170D, "catBtn": 22, "itemBtn": 2,  "res": "leather", "cost": 4},
    "shoes":                {"itemID": 0x170F, "catBtn": 22, "itemBtn": 9,  "res": "leather", "cost": 6},
    "boots":                {"itemID": 0x170B, "catBtn": 22, "itemBtn": 16, "res": "leather", "cost": 8},
    "thigh boots":          {"itemID": 0x1711, "catBtn": 22, "itemBtn": 23, "res": "leather", "cost": 10},

    # Category 4 (btn 29): Leather Armor
    "leather gorget":       {"itemID": 0x13C7, "catBtn": 29, "itemBtn": 2,  "res": "leather", "cost": 4},
    "leather cap":          {"itemID": 0x1DB9, "catBtn": 29, "itemBtn": 9,  "res": "leather", "cost": 2},
    "leather gloves":       {"itemID": 0x13C6, "catBtn": 29, "itemBtn": 16, "res": "leather", "cost": 3},
    "leather sleeves":      {"itemID": 0x13CD, "catBtn": 29, "itemBtn": 23, "res": "leather", "cost": 8},
    "leather leggings":     {"itemID": 0x13CB, "catBtn": 29, "itemBtn": 30, "res": "leather", "cost": 10},
    "leather tunic":        {"itemID": 0x13CC, "catBtn": 29, "itemBtn": 37, "res": "leather", "cost": 12},

    # Category 5 (btn 36): Studded Armor
    "studded gorget":       {"itemID": 0x13D6, "catBtn": 36, "itemBtn": 2,  "res": "leather", "cost": 6},
    "studded gloves":       {"itemID": 0x13D5, "catBtn": 36, "itemBtn": 9,  "res": "leather", "cost": 8},
    "studded sleeves":      {"itemID": 0x13DC, "catBtn": 36, "itemBtn": 16, "res": "leather", "cost": 10},
    "studded leggings":     {"itemID": 0x13DA, "catBtn": 36, "itemBtn": 23, "res": "leather", "cost": 12},
    "studded tunic":        {"itemID": 0x13DB, "catBtn": 36, "itemBtn": 30, "res": "leather", "cost": 14},

    # Category 6 (btn 43): Female Armor
    "leather shorts":       {"itemID": 0x1C00, "catBtn": 43, "itemBtn": 2,  "res": "leather", "cost": 8},
    "leather skirt":        {"itemID": 0x1C08, "catBtn": 43, "itemBtn": 9,  "res": "leather", "cost": 6},
    "leather bustier":      {"itemID": 0x1C0A, "catBtn": 43, "itemBtn": 16, "res": "leather", "cost": 6},
    "studded bustier":      {"itemID": 0x1C0C, "catBtn": 43, "itemBtn": 23, "res": "leather", "cost": 8},
    "female leather armor": {"itemID": 0x1C06, "catBtn": 43, "itemBtn": 30, "res": "leather", "cost": 8},
    "studded armor":        {"itemID": 0x1C02, "catBtn": 43, "itemBtn": 37, "res": "leather", "cost": 10},
}

# Ore Graphic ItemIDs & Forge Graphic IDs
oreItemIDs = [0x19B7, 0x19B8, 0x19B9, 0x19BA]
ORE_UNIT_WEIGHTS = {
    0x19B7: 2,   # Small single ore (needs 2+ to smelt -> 0.5 ingots/unit)
    0x19BA: 7,   # Medium-small ore (needs 2+ to smelt -> 0.5 ingots/unit)
    0x19B8: 7,   # Medium ore (needs 2+ to smelt -> 0.5 ingots/unit)
    0x19B9: 12   # Large ore pile (1+ yields 2 ingots/unit)
}
ORE_INGOT_YIELD = {
    0x19B7: 0.5,
    0x19BA: 0.5,
    0x19B8: 0.5,
    0x19B9: 2.0
}
forgeGraphicIDs = {
    0x0FB1,
    0x197A, 0x197E, 0x1982, 0x1986, 0x198A, 0x198E, 0x1992, 0x1996,
    0x199A, 0x199E, 0x19A2, 0x19A6, 0x19AA, 0x19AE, 0x19B2, 0x19B6
}

# Mineable Tile Graphics (Land / Statics from AutoMiner)
CAVE_MINEABLE = [
    0x053B, 0x053C, 0x053D, 0x053E, 0x053F, 0x0540, 0x0541, 0x0542, 0x0543, 0x0544,
    0x0545, 0x0546, 0x0547, 0x0548, 0x0549, 0x054A, 0x054B, 0x054C, 0x054D, 0x054E,
    0x054F, 0x0551, 0x0552, 0x0553, 0x056A,
]
MOUNTAIN_MINEABLE = [
    0x00DC, 0x00DD, 0x00DE, 0x00DF, 0x00E0, 0x00E1, 0x00E2, 0x00E3, 0x00E4, 0x00E5,
    0x00E6, 0x00E7, 0x00EC, 0x00ED, 0x00EE, 0x00EF, 0x00F0, 0x00F1, 0x00F2, 0x00F3,
    0x00F4, 0x00F5, 0x00F6, 0x00F7, 0x00FC, 0x00FD, 0x00FE, 0x00FF, 0x0100, 0x0101,
    0x0102, 0x0103, 0x0104, 0x0105, 0x0106, 0x0107, 0x010C, 0x010D, 0x010E, 0x010F,
    0x0110, 0x0111, 0x0112, 0x0113, 0x0114, 0x0115, 0x0116, 0x0117, 0x011E, 0x011F,
    0x0120, 0x0121, 0x0122, 0x0123, 0x0124, 0x0125, 0x0126, 0x0127, 0x0128, 0x0129,
    0x0141, 0x0142, 0x0143, 0x0144, 0x01D3, 0x01D4, 0x01D5, 0x01D6, 0x01D7, 0x01D8,
    0x01D9, 0x01DA, 0x01DB, 0x01DC, 0x01DD, 0x01DE, 0x01DF, 0x01E0, 0x01E1, 0x01E2,
    0x01E3, 0x01E4, 0x01E5, 0x01E6, 0x01E7, 0x01EC, 0x01ED, 0x01EE, 0x01EF, 0x021F,
    0x0220, 0x0221, 0x0222, 0x0223, 0x0224, 0x0225, 0x0226, 0x0227, 0x0228, 0x0229,
    0x022A, 0x022B, 0x022C, 0x022D, 0x022E, 0x022F, 0x0230, 0x0231, 0x0232, 0x0233,
    0x0234, 0x0235, 0x0236, 0x0237, 0x0238, 0x0239, 0x023A, 0x023B, 0x023C, 0x023D,
    0x023E, 0x023F, 0x0240, 0x0241, 0x0242, 0x0243, 0x0244, 0x0245, 0x0246, 0x0247,
    0x0248, 0x0249, 0x024A, 0x024B, 0x024C, 0x024D, 0x024E, 0x024F, 0x0250, 0x0251,
    0x0252, 0x0253, 0x0254, 0x0255, 0x0256, 0x0257, 0x0258, 0x0259, 0x025A, 0x025B,
    0x025C, 0x025D, 0x025E, 0x025F, 0x0260, 0x0261, 0x0262, 0x0263, 0x0264, 0x0265,
    0x0266, 0x0267, 0x0268, 0x0269, 0x026A, 0x026B, 0x026C, 0x026D, 0x026E, 0x026F,
    0x0270, 0x0271, 0x0272, 0x0273, 0x0274, 0x0275, 0x0276, 0x0277, 0x0278, 0x0279,
    0x027A, 0x027B, 0x027C, 0x027D, 0x027E, 0x027F, 0x0280, 0x0281, 0x0282, 0x0283,
    0x0284, 0x0285, 0x0286, 0x0287, 0x0288, 0x0289, 0x028A, 0x028B, 0x028C, 0x028D,
    0x028E, 0x028F, 0x0290, 0x0291, 0x0292, 0x0293, 0x0294, 0x0295, 0x0296, 0x0297,
    0x0298, 0x0299, 0x029A, 0x029B, 0x029C, 0x029D, 0x029E, 0x02E2, 0x02E3, 0x02E4,
    0x02E5, 0x02E6, 0x02E7, 0x02E8, 0x02E9, 0x02EA, 0x02EB, 0x02EC, 0x02ED, 0x02EE,
    0x02EF, 0x02F0, 0x02F1, 0x02F2, 0x02F3, 0x02F4, 0x02F5, 0x02F6, 0x02F7, 0x02F8,
    0x02F9, 0x02FA, 0x02FB, 0x02FC, 0x02FD, 0x02FE, 0x02FF, 0x0300, 0x0301, 0x0302,
    0x0303, 0x0304, 0x0305, 0x0306, 0x0307, 0x0308, 0x0309, 0x030A, 0x030B, 0x030C,
    0x030D, 0x030E, 0x030F, 0x0310, 0x0311, 0x0312, 0x0313, 0x0314, 0x0315, 0x0316,
    0x0317, 0x0318, 0x0319, 0x031A, 0x031B, 0x031C, 0x031D, 0x031E, 0x031F, 0x0320,
    0x0321, 0x0322, 0x0323, 0x0324, 0x0325, 0x0326, 0x0327, 0x0328, 0x0329, 0x032A,
    0x032B, 0x032C, 0x032D, 0x032E, 0x032F, 0x0330, 0x0331, 0x0332, 0x0333, 0x0334,
    0x0335, 0x0336, 0x0337, 0x0338, 0x0339, 0x033A, 0x033B, 0x033C, 0x033D, 0x033E,
    0x033F, 0x0340, 0x0341, 0x0342, 0x0343, 0x03F2, 0x06CD, 0x06CE, 0x06CF, 0x06D0,
    0x06D1, 0x06D2, 0x06D3, 0x06D4, 0x06D5, 0x06D6, 0x06D7, 0x06D8, 0x06D9, 0x06DA,
    0x06DB, 0x06DC, 0x06ED, 0x06EE, 0x06EF, 0x06F0, 0x06F1, 0x06F2, 0x06F3, 0x06F4,
    0x06F5, 0x06F6, 0x06F7, 0x06F8, 0x06F9, 0x06FA, 0x06FB, 0x06FC, 0x06FD, 0x06FE,
    0x06FF, 0x0700, 0x0709, 0x070A, 0x070B, 0x070C, 0x070D, 0x070E, 0x070F, 0x0710,
    0x0711, 0x0712, 0x0713, 0x0714, 0x0715, 0x0716, 0x0717, 0x0718, 0x0719, 0x071A,
    0x071B, 0x071C, 0x071D, 0x071E, 0x071F, 0x0720, 0x0721, 0x0722, 0x0723, 0x0724,
    0x0725, 0x0726, 0x0727, 0x0728, 0x0729, 0x072A, 0x072B, 0x072C, 0x072D, 0x072E,
    0x072F, 0x0730, 0x0731, 0x0732, 0x0733, 0x0734, 0x0735, 0x0736, 0x0737, 0x0738,
    0x0739, 0x073A, 0x073B, 0x073C, 0x073D, 0x073E, 0x073F, 0x0740, 0x0741, 0x0742,
    0x0743, 0x0744, 0x0745, 0x0746, 0x0747, 0x0748, 0x0749, 0x074A, 0x074B, 0x074C,
    0x074D, 0x074E, 0x074F, 0x0750, 0x0751, 0x0752, 0x0753, 0x0754, 0x0755, 0x0756,
    0x0757, 0x0758, 0x0759, 0x075A, 0x075B, 0x075C, 0x075D, 0x075E, 0x075F, 0x0760,
    0x0761, 0x0762, 0x0763, 0x0764, 0x0765, 0x0766, 0x0767, 0x0768, 0x0769, 0x076A,
    0x076B, 0x076C, 0x076D, 0x076E, 0x076F, 0x0770, 0x0771, 0x0772, 0x0773, 0x0774,
    0x0775, 0x0776, 0x0777, 0x0778, 0x0779, 0x077A, 0x077B, 0x077C, 0x077D, 0x077E,
    0x077F, 0x0780, 0x0781, 0x0782, 0x0783, 0x0784, 0x0785, 0x0786, 0x0787, 0x0788,
    0x0789, 0x078A, 0x078B, 0x078C, 0x078D, 0x078E, 0x078F, 0x0790, 0x0791, 0x0792,
    0x0793, 0x0794, 0x0795, 0x0796, 0x0797, 0x0798, 0x0799, 0x079A, 0x079B, 0x079C,
    0x079D, 0x079E, 0x079F, 0x07A0, 0x07A1, 0x07A2, 0x07A3, 0x07A4, 0x07A5, 0x083C,
    0x083D, 0x083E, 0x083F, 0x0840, 0x0841, 0x0842, 0x0843, 0x0844, 0x0845, 0x0846,
    0x0847, 0x0848, 0x0849, 0x084A, 0x084B, 0x084C, 0x084D, 0x084E, 0x084F, 0x0850,
    0x0851, 0x0852, 0x0853, 0x0854, 0x0855, 0x0856, 0x0857, 0x0858, 0x0859, 0x085A,
    0x085B, 0x085C, 0x085D, 0x085E, 0x085F, 0x0860, 0x0861, 0x0862, 0x0863, 0x0864,
    0x0865, 0x0866, 0x0867, 0x0868, 0x0869, 0x086A, 0x086B, 0x086C, 0x086D, 0x086E,
    0x086F, 0x0870, 0x0871, 0x0872, 0x0873, 0x0874, 0x0875, 0x0876, 0x0877, 0x0878,
    0x0879, 0x087A, 0x087B, 0x087C, 0x087D, 0x087E, 0x087F, 0x0880, 0x0881, 0x0882,
    0x0883, 0x0884, 0x0885, 0x0886, 0x0887, 0x0888, 0x0889, 0x088A, 0x088B, 0x088C,
    0x088D, 0x088E, 0x088F, 0x0890, 0x0891, 0x0892, 0x0893, 0x0894, 0x0895, 0x0896,
    0x0897, 0x0898, 0x0899, 0x089A, 0x089B, 0x089C, 0x089D, 0x089E, 0x089F, 0x08A0,
    0x08A1, 0x08A2, 0x08A3, 0x08A4, 0x08A5, 0x08A6, 0x08A7, 0x08A8, 0x08A9, 0x08AA,
    0x08AB, 0x08AC, 0x08AD, 0x08AE, 0x08AF, 0x08B0, 0x08B1, 0x08B2, 0x08B3, 0x08B4,
    0x08B5, 0x08B6, 0x08B7, 0x08B8, 0x08B9, 0x08BA, 0x08BB, 0x08BC, 0x08BD, 0x08BE,
    0x08BF, 0x08C0, 0x08C1, 0x08C2, 0x08C3, 0x08C4, 0x08C5, 0x08C6, 0x08C7, 0x08C8,
    0x08C9, 0x08CA, 0x08CB, 0x08CC, 0x08CD, 0x08CE, 0x08CF, 0x08D0, 0x08D1, 0x08D2,
    0x08D3, 0x08D4, 0x08D5, 0x08D6, 0x08D7, 0x08D8, 0x08D9, 0x08DA, 0x08DB, 0x08DC,
    0x08DD, 0x08DE, 0x08DF, 0x08E0, 0x08E1, 0x08E2, 0x08E3, 0x08E4, 0x08E5, 0x08E6,
    0x08E7, 0x08E8, 0x08E9, 0x08EA, 0x08EB, 0x08EC, 0x08ED, 0x08EE, 0x08EF, 0x08F0,
    0x08F1, 0x08F2, 0x08F3, 0x08F4, 0x08F5, 0x08F6, 0x08F7, 0x08F8, 0x08F9, 0x08FA,
    0x08FB, 0x08FC, 0x08FD, 0x08FE, 0x08FF, 0x0900, 0x0901, 0x0902, 0x0903, 0x0904,
    0x0905, 0x0906, 0x0907, 0x0908, 0x0909, 0x090A, 0x090B, 0x090C, 0x090D, 0x090E,
    0x090F, 0x0910, 0x0911, 0x0912, 0x0913, 0x0914, 0x0915, 0x0916, 0x0917, 0x0918,
    0x0919, 0x091A, 0x091B, 0x091C, 0x091D, 0x091E, 0x091F, 0x0920, 0x0921, 0x0922,
    0x0923, 0x0924, 0x0925, 0x0926, 0x0927, 0x0928, 0x0929, 0x092A, 0x092B, 0x092C,
    0x092D, 0x092E, 0x092F, 0x0930, 0x0931, 0x0932, 0x0933, 0x0934, 0x0935, 0x0936,
    0x0937, 0x0938, 0x0939, 0x093A, 0x093B, 0x093C, 0x093D, 0x093E, 0x093F, 0x0940,
    0x0941, 0x0942, 0x0943, 0x0944, 0x0945, 0x0946, 0x0947, 0x0948, 0x0949, 0x094A,
    0x094B, 0x094C, 0x094D, 0x094E, 0x094F, 0x0950, 0x0951, 0x0952, 0x0953, 0x0954,
    0x0955, 0x0956, 0x0957, 0x0958, 0x0959, 0x095A, 0x095B, 0x095C, 0x095D, 0x095E,
    0x095F, 0x0960, 0x0961, 0x0962, 0x0963, 0x0964, 0x0965, 0x0966, 0x0967, 0x0968,
    0x0969, 0x096A, 0x096B, 0x096C, 0x096D, 0x096E, 0x096F, 0x0970, 0x0971, 0x0972,
    0x0973, 0x0974, 0x0975, 0x0976, 0x0977, 0x0978, 0x0979, 0x097A, 0x097B, 0x097C,
    0x097D, 0x097E, 0x097F, 0x0980, 0x0981, 0x0982, 0x0983, 0x0984, 0x0985, 0x0986,
    0x0987, 0x0988, 0x0989, 0x098A, 0x098B, 0x098C, 0x098D, 0x098E, 0x098F, 0x0990,
    0x0991, 0x0992, 0x0993, 0x0994, 0x0995, 0x0996, 0x0997, 0x0998, 0x0999, 0x099A,
    0x099B, 0x099C, 0x099D, 0x099E, 0x099F, 0x09A0, 0x09A1, 0x09A2, 0x09A3, 0x09A4,
    0x09A5, 0x09A6, 0x09A7, 0x09A8, 0x09A9, 0x09AA, 0x09AB, 0x09AC, 0x09AD, 0x09AE,
    0x09AF, 0x09B0, 0x09B1, 0x09B2, 0x09B3, 0x09B4, 0x09B5, 0x09B6, 0x09B7, 0x09B8,
    0x09B9, 0x09BA, 0x09BB, 0x09BC, 0x09BD, 0x09BE, 0x09BF, 0x09C0, 0x09C1, 0x09C2,
    0x09C3, 0x09C4, 0x09C5, 0x09C6, 0x09C7, 0x09C8, 0x09C9, 0x09CA, 0x09CB, 0x09CC,
    0x09CD, 0x09CE, 0x09CF, 0x09D0, 0x09D1, 0x09D2, 0x09D3, 0x09D4, 0x09D5, 0x09D6,
    0x09D7, 0x09D8, 0x09D9, 0x09DA, 0x09DB, 0x09DC, 0x09DD, 0x09DE, 0x09DF, 0x09E0,
    0x09E1, 0x09E2, 0x09E3, 0x09E4, 0x09E5, 0x09E6, 0x09E7, 0x09E8, 0x09E9, 0x09EA,
    0x09EB, 0x09EC, 0x09ED, 0x09EE, 0x09EF, 0x09F0, 0x09F1, 0x09F2, 0x09F3, 0x09F4,
    0x09F5, 0x09F6, 0x09F7, 0x09F8, 0x09F9, 0x09FA, 0x09FB, 0x09FC, 0x09FD, 0x09FE,
    0x09FF, 0x0A00, 0x0A01, 0x0A02, 0x0A03, 0x0A04, 0x0A05, 0x0A06, 0x0A07, 0x0A08,
    0x0A09, 0x0A0A, 0x0A0B, 0x0A0C, 0x0A0D, 0x0A0E, 0x0A0F, 0x0A10, 0x0A11, 0x0A12,
    0x0A13, 0x0A14, 0x0A15, 0x0A16, 0x0A17, 0x0A18, 0x0A19, 0x0A1A, 0x0A1B, 0x0A1C,
    0x0A1D, 0x0A1E, 0x0A1F, 0x0A20, 0x0A21, 0x0A22, 0x0A23, 0x0A24, 0x0A25, 0x0A26,
    0x0A27, 0x0A28, 0x0A29, 0x0A2A, 0x0A2B, 0x0A2C, 0x0A2D, 0x0A2E, 0x0A2F, 0x0A30,
    0x0A31, 0x0A32, 0x0A33, 0x0A34, 0x0A35, 0x0A36, 0x0A37, 0x0A38, 0x0A39, 0x0A3A,
    0x0A3B, 0x0A3C, 0x0A3D, 0x0A3E, 0x0A3F, 0x0A40, 0x0A41, 0x0A42, 0x0A43, 0x0A44,
    0x0A45, 0x0A46, 0x0A47, 0x0A48, 0x0A49, 0x0A4A, 0x0A4B, 0x0A4C, 0x0A4D, 0x0A4E,
    0x0A4F, 0x0A50, 0x0A51, 0x0A52, 0x0A53, 0x0A54, 0x0A55, 0x0A56, 0x0A57, 0x0A58,
    0x0A59, 0x0A5A, 0x0A5B, 0x0A5C, 0x0A5D, 0x0A5E, 0x0A5F, 0x0A60, 0x0A61, 0x0A62,
    0x0A63, 0x0A64, 0x0A65, 0x0A66, 0x0A67, 0x0A68, 0x0A69, 0x0A6A, 0x0A6B, 0x0A6C,
    0x0A6D, 0x0A6E, 0x0A6F, 0x0A70, 0x0A71, 0x0A72, 0x0A73, 0x0A74, 0x0A75, 0x0A76,
    0x0A77, 0x0A78, 0x0A79, 0x07A0, 0x0A7B, 0x0A7C, 0x0A7D, 0x0A7E, 0x0A7F, 0x0A80,
    0x0A81, 0x0A82, 0x0A83, 0x0A84, 0x0A85, 0x0A86, 0x0A87, 0x0A88, 0x0A89, 0x0A8A,
    0x0A8B, 0x0A8C, 0x0A8D, 0x0A8E, 0x0A8F, 0x0A90, 0x0A91, 0x0A92, 0x0A93, 0x0A94,
    0x0A95, 0x0A96, 0x0A97, 0x0A98, 0x0A99, 0x0A9A, 0x0A9B, 0x0A9C, 0x0A9D, 0x0A9E,
    0x0A9F, 0x0AA0, 0x0AA1, 0x0AA2, 0x0AA3, 0x0AA4, 0x0AA5, 0x0AA6, 0x0AA7, 0x0AA8,
    0x0AA9,
]
ROCK_MINEABLE = [
    0x453B, 0x453C, 0x453D, 0x453E, 0x453F, 0x4540, 0x4541, 0x4542, 0x4543, 0x4544,
    0x4545, 0x4546, 0x4547, 0x4548, 0x4549, 0x454A, 0x454B, 0x454C, 0x454D, 0x454E,
    0x454F,
]
SUPPORT_MOUNTAINSIDE_MINING = True
MINEABLE_GRAPHICS = set(CAVE_MINEABLE + ROCK_MINEABLE)
if SUPPORT_MOUNTAINSIDE_MINING:
    MINEABLE_GRAPHICS.update(MOUNTAIN_MINEABLE)

# Journal phrases for smart tile depletion & sight tracking
NO_ORE_JOURNAL_TEXTS = (
    "There is no metal here to mine.",
    "You cannot see that location.",
)
INVALID_TILE_JOURNAL_TEXTS = (
    "You can't mine there.",
    "You cannot mine that.",
)
SIGHT_FAILOVER_JOURNAL_TEXTS = (
    "Target cannot be seen.",
    "You have no line of sight",
)
DIG_PROGRESS_JOURNAL_TEXTS = (
    "You dig some",
    "You loosen some rocks but fail to find any useable ore.",
)

# Ammunition ItemIDs
arrowItemID = 0x0F3F
boltItemID = 0x1BFB

# Graphic IDs
bowIDs = [0x13B2, 0x26C2]
crossbowIDs = [0x0F4F, 0x13FD, 0x26C3]
shieldIDs = [0x1B72, 0x1B73, 0x1B74, 0x1B76, 0x1B7B, 0x1B7A, 0x1B78, 0x1B79, 0x1B71, 0x1B75]
corpseItemID = 0x2006
runebookItemID = 0x22C5

FACETS = {
    0: "felucca",
    1: "trammel",
    2: "ilshenar",
    3: "malas",
    4: "tokuno",
    5: "termur"
}

# Categorized Melee Weapon Databases
WEAPON_DB = {
    'Swordsmanship': {
        '1H_Whirlwind': [0x2D2D, 0x27A4, 0x2D27, 0x257E],
        '1H_Single':    [0x0F45, 0x0E89, 0x13FF, 0x13F6, 0x257E, 0x13B9, 0x0F5E],
        '2H_Whirlwind': [0x143E, 0x0F4D, 0x0F4B, 0x26BA],
        '2H_Single':    [0x27A9, 0x13B9]
    },
    'Mace Fighting': {
        '1H_Whirlwind': [0x13B0, 0x0E86], 
        '1H_Single':    [0x1406, 0x0F5C, 0x13B4, 0x13B0, 0x0E86, 0x0E85, 0x27A6, 0x0E89, 0x13E3, 0x143B], 
        '2H_Whirlwind': [0x1439, 0x0DF0], 
        '2H_Single':    [0x27A6, 0x1438]  
    },
    'Fencing': {
        '1H_Whirlwind': [0x0E8D, 0x0E8E],
        '1H_Single':    [0x0F62, 0x1401, 0x2D2F, 0x0F51, 0x1405], 
        '2H_Whirlwind': [0x27A8, 0x27A7],
        '2H_Single':    [0x0F63, 0x1403]  
    }
}

# State Variables
botActive = False
characterRole = "Unknown"
lastTargetSerial = 0
lastTargetPos = None
tempIgnore = {}  
honoredTargets = {}
discordedTargets = {}
chaseStartTime = 0
stuckPosCounter = 0
lastStepPos = (0, 0)
lastPathfindDest = (0, 0)
currentMiningRuneIndex = 1  
currentMiningSpotLabel = "Spot #1"
currentHuntingRuneIndex = 1
currentHuntingSpotLabel = "Hunting Spot #1"
miningState = "STATE_IDLE"  
savedMiningSpot = None  
combatWaitingAtHome = False
skippedBodSerials = {}

# Per-spot mining tile caches (learned from AutoMiner)
NO_ORE_TILE_CACHE = set()
NON_MINEABLE_TILE_CACHE = set()
TARGET_FAILOVER_CACHE = set()
LAST_MINING_CACHE_POS = None

allFacetAreas = {}
activeWaypoints = []
activeAreaName = ""
currentWaypointIndex = -1
wasInCombat = False

# Timers
timers = {}


# ==========================================
# Utility Helpers
# ==========================================

def CheckTimer(name):
    return time.time() > timers.get(name, 0)

def SetTimer(name, delay_sec):
    timers[name] = time.time() + delay_sec

def GetSkill(name):
    skill = API.GetSkill(name)
    return skill.Value if skill else 0.0

def GetBlacksmithSkill():
    return max(GetSkill('Blacksmithy'), GetSkill('Blacksmith'))

def GetTailoringSkill():
    return GetSkill('Tailoring')

def GetEvalIntelSkill():
    return max(GetSkill('Eval Intel'), GetSkill('Evaluating Intelligence'))

def GetPlayerFollowers():
    """Returns the player's current follower slot count safely."""
    for attr in ("Followers", "FollowerCount", "FollowersCurrent"):
        val = getattr(API.Player, attr, None)
        if val is not None:
            try:
                return int(val)
            except Exception:
                pass
    return 0

def MinerHasPetBodyguard():
    """True when the Miner has >= 2 follower slots occupied (bonded pet bodyguard active)."""
    return GetPlayerFollowers() >= 2

def SendGuildMessage(text):
    """Sends a message to the UO guild chat channel using the standard '\\ ' prefix."""
    clean_text = str(text).strip()
    if not clean_text:
        return
    if hasattr(API, "GuildMsg"):
        try:
            API.GuildMsg(clean_text)
            return
        except Exception:
            pass
    if hasattr(API, "Msg"):
        API.Msg(f"\\ {clean_text}")
    elif hasattr(API, "Say"):
        API.Say(f"\\ {clean_text}")

def GetPlayerStamina():
    """Returns (current_stam, max_stam) safely across TazUO ApiPlayer property names."""
    cur = getattr(API.Player, "Stamina", getattr(API.Player, "Stam", 100))
    mx = getattr(API.Player, "StaminaMax", getattr(API.Player, "MaxStamina", getattr(API.Player, "StamMax", cur)))
    return cur, mx

def ResetMiningTileCaches():
    """Clears per-spot depleted, non-mineable, and failover tile caches."""
    global LAST_MINING_CACHE_POS
    NO_ORE_TILE_CACHE.clear()
    NON_MINEABLE_TILE_CACHE.clear()
    TARGET_FAILOVER_CACHE.clear()
    LAST_MINING_CACHE_POS = (int(API.Player.X), int(API.Player.Y), int(API.Player.Z))

def ResetMiningCachesIfMoved():
    """Clears per-spot caches if the miner's coordinates changed."""
    global LAST_MINING_CACHE_POS
    pos = (int(API.Player.X), int(API.Player.Y), int(API.Player.Z))
    if LAST_MINING_CACHE_POS is None:
        LAST_MINING_CACHE_POS = pos
        return
    if pos != LAST_MINING_CACHE_POS:
        ResetMiningTileCaches()

def GetMineableTileInfo(tx, ty):
    """
    Inspects map tile (tx, ty) across GetTile, GetStaticsAt, and GetLandTile.
    Returns (tile_obj, graphic_int_or_None, tile_z, is_mineable, is_land).
    If no tile API returns valid data, returns (None, None, int(API.Player.Z), True, False) so the bot still attempts mining.
    """
    candidates = []
    default_z = int(getattr(API.Player, "Z", 0) or 0)

    if hasattr(API, "GetTile"):
        try:
            t = API.GetTile(int(tx), int(ty))
            if t is not None:
                candidates.append(t)
        except Exception:
            pass

    if hasattr(API, "GetStaticsAt"):
        try:
            statics = API.GetStaticsAt(int(tx), int(ty)) or []
            for s in statics:
                if s is not None:
                    candidates.append(s)
        except Exception:
            pass

    if hasattr(API, "GetLandTile"):
        try:
            lt = API.GetLandTile(int(tx), int(ty))
            if lt is not None:
                candidates.append(lt)
        except Exception:
            pass

    if not candidates:
        return None, None, default_z, True, False

    parsed = []
    for c in candidates:
        g = getattr(c, "Graphic", getattr(c, "ItemID", getattr(c, "TileID", None)))
        if g is None:
            continue
        g_int = int(g)
        tz = int(getattr(c, "Z", default_z) or default_z)
        parsed.append((c, g_int, tz, g_int in MINEABLE_GRAPHICS, g_int < 0x4000))

    if not parsed:
        return None, None, default_z, True, False

    for item in parsed:
        if item[3]:
            return item

    return parsed[0]

def TargetTileSafe(x, y, z, graphic=0):
    """Targets a map tile (x, y, z) using TazUO's overloaded API.Target(x, y, z)."""
    if hasattr(API, "TargetXYZ"):
        API.TargetXYZ(x, y, z)
        return
    if hasattr(API, "TargetTile"):
        try:
            API.TargetTile(x, y, z, graphic)
            return
        except TypeError:
            API.TargetTile(x, y, z)
            return
    if hasattr(API, "TargetGround"):
        try:
            API.TargetGround(x, y, z, graphic)
            return
        except TypeError:
            API.TargetGround(x, y, z)
            return
    try:
        API.Target(x, y, z, graphic)
    except TypeError:
        API.Target(x, y, z)

def TargetMineTileSafe(tx, ty, tileZ, graphic=None, is_land=False, use_failover=False):
    """
    Smart tile targeting for cave, rock, and mountainside tiles:
    - Uses TargetLandRel(dx, dy) for land/mountain tiles (< 0x4000) or failover attempts.
    - Uses TargetTileRel(dx, dy, graphic) for static cave/rock graphics (>= 0x4000).
    - Falls back to absolute TargetTileSafe(tx, ty, tileZ, graphic) if relative helpers fail or are absent.
    """
    dx = int(tx) - int(API.Player.X)
    dy = int(ty) - int(API.Player.Y)

    if (is_land or use_failover) and hasattr(API, "TargetLandRel"):
        API.TargetLandRel(dx, dy)
        API.Pause(0.15)
        if not API.HasTarget():
            return

    if graphic is not None and not is_land and hasattr(API, "TargetTileRel"):
        for _ in range(3):
            if not API.HasTarget():
                API.WaitForTarget(timeout=0.35)
            API.TargetTileRel(dx, dy, int(graphic))
            API.Pause(0.15)
            if not API.HasTarget():
                return

    if API.HasTarget():
        TargetTileSafe(tx, ty, tileZ, int(graphic) if graphic is not None else 0)
        API.Pause(0.15)
    if API.HasTarget():
        API.CancelTarget()

def FindObjectSafe(serial):
    """TazUO Legion replacement for FindObject: checks FindItem then FindMobile."""
    if hasattr(API, "FindItem"):
        item = API.FindItem(serial)
        if item:
            return item
    if hasattr(API, "FindMobile"):
        mob = API.FindMobile(serial)
        if mob:
            return mob
    return None

def GetBackpack():
    for candidate in (getattr(API, "Backpack", None), getattr(API.Player, "Backpack", None)):
        if candidate:
            serial = candidate.Serial if hasattr(candidate, "Serial") else candidate
            if serial and int(serial) > 0:
                return int(serial)
    return None

def EnsureBackpackOpened():
    bp = GetBackpack()
    if bp:
        API.UseObject(bp)
        API.Pause(0.8)
    return bp

def GetAllContainerItems(container_serial):
    """Retrieves all items inside container_serial using UInt32-safe API calls."""
    if not container_serial:
        return []
    if hasattr(API, "ItemsInContainer"):
        items = API.ItemsInContainer(container_serial)
        if items:
            return list(items)
    if hasattr(API, "FindTypeAll"):
        for wildcard in (0, 0xFFFF):
            try:
                items = API.FindTypeAll(wildcard, container_serial)
                if items:
                    return list(items)
            except Exception:
                pass
    return []

def RequestItemOPL(serial):
    """Requests Object Property List (tooltip properties) from TazUO/server for a specific item serial."""
    for req_fn in ("RequestItemProperties", "WaitForItemProperties", "UpdateItemProperties"):
        if hasattr(API, req_fn):
            try:
                getattr(API, req_fn)(serial)
            except TypeError:
                try:
                    getattr(API, req_fn)(serial, 1.0)
                except Exception:
                    pass
            except Exception:
                pass

def GetItemFullText(item, preserve_newlines=False):
    """Extracts Name + full Object Property List (Properties/NameAndProps/Tooltip) for an item."""
    if item is None:
        return ""

    serial = getattr(item, "Serial", 0)
    parts = []

    for attr in ("NameAndProps", "PropertyList", "Properties", "Tooltip", "Props", "Description", "Text", "Data", "Name"):
        val = getattr(item, attr, None)
        if callable(val):
            try:
                val = val()
            except Exception:
                val = None
        if val:
            if isinstance(val, (list, tuple)):
                parts.extend(str(p) for p in val)
            else:
                parts.append(str(val))

    for api_fn in ("ItemNameAndProps", "GetItemProperties", "GetPropertyList", "GetTooltip", "ItemProperties", "GetItemProps"):
        if hasattr(API, api_fn) and serial:
            try:
                raw = getattr(API, api_fn)(serial)
                if raw:
                    if isinstance(raw, (list, tuple)):
                        parts.extend(str(p) for p in raw)
                    else:
                        parts.append(str(raw))
            except Exception:
                pass

    combined_preview = " ".join(parts).strip()
    if serial and (not combined_preview or combined_preview.lower() in ("runebook", "a bulk order deed", "bulk order deed")):
        RequestItemOPL(serial)
        API.Pause(0.35)
        refreshed = FindObjectSafe(serial) or item
        for attr in ("NameAndProps", "PropertyList", "Properties", "Tooltip", "Props", "Name"):
            val = getattr(refreshed, attr, None)
            if callable(val):
                try:
                    val = val()
                except Exception:
                    val = None
            if val:
                if isinstance(val, (list, tuple)):
                    parts.extend(str(p) for p in val)
                else:
                    parts.append(str(val))
        for api_fn in ("ItemNameAndProps", "GetItemProperties", "GetPropertyList", "GetTooltip"):
            if hasattr(API, api_fn):
                try:
                    raw = getattr(API, api_fn)(serial)
                    if raw:
                        if isinstance(raw, (list, tuple)):
                            parts.extend(str(p) for p in raw)
                        else:
                            parts.append(str(raw))
                except Exception:
                    pass

    sep = "\n" if preserve_newlines else " "
    combined = sep.join(parts)
    cleaned = re.sub(r'<[^>]+>', sep, combined)
    if preserve_newlines:
        lines = [re.sub(r'[ \t]+', ' ', ln).strip() for ln in cleaned.splitlines()]
        return "\n".join(ln for ln in lines if ln)
    cleaned = re.sub(r'\s+', ' ', cleaned).strip()
    return cleaned

def FindLayerItem(layer_name):
    if hasattr(API, "FindLayer"):
        return API.FindLayer(layer_name)
    if hasattr(API, "GetItemOnLayer"):
        return API.GetItemOnLayer(layer_name)
    if hasattr(API.Player, "FindLayer"):
        return API.Player.FindLayer(layer_name)
    return None

def GetItemHue(item):
    return int(getattr(item, "Hue", getattr(item, "Color", 0)) or 0)

def CountTypeInContainer(graphic, container_serial, color=-1):
    total = 0
    if hasattr(API, "FindTypeAll"):
        items = API.FindTypeAll(graphic, container_serial) or []
        for it in items:
            if color == -1 or GetItemHue(it) == color:
                total += getattr(it, "Amount", 1) or 1
    else:
        item = API.FindType(graphic, container_serial)
        if item and (color == -1 or GetItemHue(item) == color):
            total = getattr(item, "Amount", 1) or 1
    return total

def GetTotalOreCountInBackpack(bp=None):
    if bp is None:
        bp = GetBackpack()
    total = 0
    for oreId in oreItemIDs:
        total += CountTypeInContainer(oreId, bp)
    return total

def GetTotalRareGemCountInBackpack(bp=None):
    if bp is None:
        bp = GetBackpack()
    total = 0
    for gemId in rareMiningGemIDs:
        total += CountTypeInContainer(gemId, bp)
    return total

def GetTotalGoldCountInBackpack(bp=None):
    if bp is None:
        bp = GetBackpack()
    return CountTypeInContainer(goldItemID, bp)

def IsOverweightThreshold(ratio=0.90):
    cur_weight = getattr(API.Player, "Weight", 0) or 0
    max_weight = getattr(API.Player, "WeightMax", getattr(API.Player, "MaxWeight", 400)) or 400
    return cur_weight >= (max_weight * ratio)

def UnloadGoldFromBackpack(bp=None, target_bag_serial=goldBagSerial, max_passes=4):
    """Moves all gold coins (0x0EED) in backpack into goldBagSerial (0x400F9448)."""
    if bp is None:
        bp = GetBackpack()
    if GetTotalGoldCountInBackpack(bp) == 0:
        return True

    target_bag = FindObjectSafe(target_bag_serial)
    if not target_bag:
        API.SysMsg(f"Gold Unload ERROR: Gold bag 0x{target_bag_serial:X} not found nearby!", 33)
        return False

    for attempt in range(max_passes):
        if API.StopRequested or not botActive or API.Player.IsDead:
            return False

        if GetTotalGoldCountInBackpack(bp) == 0:
            return True

        API.UseObject(target_bag.Serial)
        API.Pause(0.8)

        if hasattr(API, "FindTypeAll"):
            gold_stacks = API.FindTypeAll(goldItemID, bp) or []
        else:
            single = API.FindType(goldItemID, bp)
            gold_stacks = [single] if single else []

        for g in gold_stacks:
            if API.StopRequested or not botActive:
                return False
            API.MoveItem(g.Serial, target_bag.Serial, 0)
            API.Pause(0.9)

        if GetTotalGoldCountInBackpack(bp) == 0:
            API.SysMsg("Gold Unload: All gold unloaded into gold bag.", 65)
            return True

        API.SysMsg(f"Gold Unload: Retrying leftover gold unload (attempt {attempt + 2}/{max_passes})...", 48)
        API.Pause(1.0)

    return GetTotalGoldCountInBackpack(bp) == 0

def UnloadOresFromBackpack(bp, chest_serial, max_passes=4):
    """Moves all ores in backpack into chest_serial with retries to recover from action-throttle delays."""
    chest = FindObjectSafe(chest_serial)
    if not chest:
        return False

    for attempt in range(max_passes):
        if API.StopRequested or not botActive or API.Player.IsDead:
            return False

        if GetTotalOreCountInBackpack(bp) == 0:
            return True

        API.UseObject(chest.Serial)
        API.Pause(1.0)

        for oreId in oreItemIDs:
            if hasattr(API, "FindTypeAll"):
                ores = API.FindTypeAll(oreId, bp) or []
            else:
                single = API.FindType(oreId, bp)
                ores = [single] if single else []

            for ore in ores:
                if API.StopRequested or not botActive:
                    return False
                API.MoveItem(ore.Serial, chest.Serial, 0)
                API.Pause(1.1)

        if GetTotalOreCountInBackpack(bp) == 0:
            return True

        API.SysMsg(f"Miner: Retrying leftover ore unload (attempt {attempt + 2}/{max_passes})...", 48)
        API.Pause(1.2)

    return GetTotalOreCountInBackpack(bp) == 0

def UnloadGemsFromBackpack(bp, target_bag_serial, max_passes=3):
    """Moves all rare mining gems in backpack into crafting resources / reagent bag (CRAFTING_RESOURCES_BAG)."""
    if GetTotalRareGemCountInBackpack(bp) == 0:
        return True

    target_bag = FindObjectSafe(target_bag_serial)
    if not target_bag:
        return False

    for attempt in range(max_passes):
        if API.StopRequested or not botActive or API.Player.IsDead:
            return False

        if GetTotalRareGemCountInBackpack(bp) == 0:
            return True

        API.UseObject(target_bag.Serial)
        API.Pause(0.8)

        for gemId in rareMiningGemIDs:
            if hasattr(API, "FindTypeAll"):
                gems = API.FindTypeAll(gemId, bp) or []
            else:
                single = API.FindType(gemId, bp)
                gems = [single] if single else []

            for gem in gems:
                if API.StopRequested or not botActive:
                    return False
                API.MoveItem(gem.Serial, target_bag.Serial, 0)
                API.Pause(0.85)

        if GetTotalRareGemCountInBackpack(bp) == 0:
            return True

        API.SysMsg(f"Miner: Retrying leftover gem unload (attempt {attempt + 2}/{max_passes})...", 48)
        API.Pause(1.0)

    return GetTotalRareGemCountInBackpack(bp) == 0

def MoveAllTypeFromBackpackToContainer(graphic, bp, dest_serial, label="item", keep_count=0):
    """Moves matching items in the backpack into dest_serial while retaining `keep_count` items in backpack."""
    if hasattr(API, "FindTypeAll"):
        items = API.FindTypeAll(graphic, bp) or []
    else:
        single = API.FindType(graphic, bp)
        items = [single] if single else []

    if len(items) <= keep_count:
        return True

    for it in items[keep_count:]:
        if API.StopRequested or not botActive:
            return False
        API.MoveItem(it.Serial, dest_serial, 0)
        API.Pause(0.75)

    remaining = CountTypeInContainer(graphic, bp)
    if remaining > keep_count:
        API.SysMsg(f"Tinker WARNING: {remaining - keep_count} extra {label}(s) remained in backpack (supply bag may be full or unreachable).", 33)
        return False
    return True

def EnsureToolRetainedInBackpack(graphic, bp, supply_bag_serial, label="tool"):
    """Ensures at least 1 of `graphic` stays in the Crafter's backpack, pulling from `supply_bag_serial` if missing."""
    if CountTypeInContainer(graphic, bp) >= 1:
        return True

    API.UseObject(supply_bag_serial)
    API.Pause(0.75)
    spare = API.FindType(graphic, supply_bag_serial)
    if spare:
        API.MoveItem(spare.Serial, bp, 1)
        API.Pause(0.75)
        if CountTypeInContainer(graphic, bp) >= 1:
            API.SysMsg(f"Crafter: Pulled 1 {label} into backpack for safekeeping.", 65)
            return True
    return False

def FindPlainIngots(container_serial):
    """Finds a stack of Plain Iron Ingots (0x1BF2, Hue 0x0000) inside container_serial."""
    if hasattr(API, "FindTypeAll"):
        items = API.FindTypeAll(ingotItemID, container_serial) or []
        for it in items:
            if GetItemHue(it) == ingotColor:
                return it
    else:
        item = API.FindType(ingotItemID, container_serial)
        if item and GetItemHue(item) == ingotColor:
            return item
    return None

def PullPlainIngotsToBackpack(bp, amount=50):
    """Opens the Crafting Resources Bag, locates plain iron ingots, and moves a stack to backpack."""
    API.UseObject(CRAFTING_RESOURCES_BAG)
    API.Pause(0.8)
    sourceIngots = FindPlainIngots(CRAFTING_RESOURCES_BAG)
    if not sourceIngots:
        return False
    pull_amt = min(amount, getattr(sourceIngots, "Amount", amount) or amount)
    API.MoveItem(sourceIngots.Serial, bp, pull_amt)
    API.Pause(0.8)
    return True

def Distance(x1, y1, x2, y2):
    return max(abs(x1 - x2), abs(y1 - y2))

def SetWarModeSafe(enable):
    if getattr(API.Player, "WarMode", False) == enable:
        return
    if hasattr(API, "SetWarMode"):
        API.SetWarMode(enable)
    elif hasattr(API, "WarMode"):
        try:
            API.WarMode(enable)
        except TypeError:
            API.WarMode()

def EquipItemSafe(serial):
    """Equips an item by serial using TazUO Legion API.EquipItem."""
    if hasattr(API, "EquipItem"):
        API.EquipItem(serial)
        return True
    if hasattr(API, "UseObject"):
        API.UseObject(serial)
        return True
    return False

def UnEquipItemSafe(serial):
    """Unequips an item by serial into the player's backpack."""
    for fn_name in ("UnEquipItem", "UnequipItem", "UnEquip", "Unequip"):
        if hasattr(API, fn_name):
            getattr(API, fn_name)(serial)
            return True
    bp = GetBackpack()
    if bp:
        API.MoveItem(serial, bp, 1)
        return True
    return False


# ==========================================
# Role & Waypoint Initialization
# ==========================================

def LoadFacetWaypoints():
    global allFacetAreas, activeWaypoints, activeAreaName, currentWaypointIndex
    map_val = API.GetMap()
    facet_name = FACETS.get(map_val, "unknown")
    
    if facet_name == "unknown":
        API.SysMsg("Rail Walker: Unknown facet detected. Rail walking standby.", 33)
        return

    filename = f"Rail_{facet_name}.txt"
    candidate_paths = [
        os.path.join("_Rail", filename),
        os.path.join("LegionScripts", "_Rail", filename),
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "_Rail", filename)
    ]

    resolved_path = next((p for p in candidate_paths if os.path.exists(p)), None)

    if resolved_path:
        try:
            new_areas = {}
            current_area = None
            with open(resolved_path, 'r') as f:
                for line in f:
                    line = line.strip()
                    if not line: continue
                    if line.startswith('[') and line.endswith(']'):
                        current_area = line[1:-1]
                        new_areas[current_area] = []
                    elif current_area:
                        num_str = line
                        if len(num_str) >= 6:
                            x = int(num_str[:5])
                            y = int(num_str[5:])
                            new_areas[current_area].append({'X': x, 'Y': y})
            
            if new_areas:
                allFacetAreas = new_areas
                activeWaypoints = []
                activeAreaName = ""
                currentWaypointIndex = -1
                area_names = ", ".join(list(allFacetAreas.keys()))
                API.SysMsg(f"Rail Walker: Loaded {len(allFacetAreas)} area sets [{area_names}] from {resolved_path}.", 65)
        except Exception as e:
            API.SysMsg(f"Rail Walker Error loading {resolved_path}: {str(e)}", 33)
    else:
        API.SysMsg(f"Rail Walker: File {filename} not found. Rail walking standby.", 33)

def IsKnight():
    has_melee_weapon_skill = any(
        GetSkill(skill) >= 40.0 for skill in ('Swordsmanship', 'Mace Fighting', 'Fencing')
    )
    knight_core_skills = (
        'Parrying',
        'Tactics',
        'Bushido',
        'Resisting Spells',
        'Chivalry',
    )
    return has_melee_weapon_skill and all(GetSkill(skill) >= 40.0 for skill in knight_core_skills)

def IsArcherTamer():
    return (
        GetSkill('Animal Taming') >= 105.0
        and GetSkill('Animal Lore') >= 105.0
        and GetSkill('Veterinary') >= 25.0
        and all(
            GetSkill(skill) >= 40.0
            for skill in ('Archery', 'Tactics', 'Chivalry', 'Resisting Spells')
        )
    )

def IsDiscordMage():
    has_bard_debuff = (
        GetSkill('Discordance') >= 100.0
        or GetSkill('Peacemaking') >= 100.0
    )
    return (
        GetSkill('Magery') >= 80.0
        and GetEvalIntelSkill() >= 80.0
        and GetSkill('Spirit Speak') >= 80.0
        and GetSkill('Musicianship') >= 80.0
        and has_bard_debuff
    )

def IsMage():
    return (
        GetSkill('Magery') >= 80.0
        and GetEvalIntelSkill() >= 80.0
        and GetSkill('Necromancy') >= 80.0
        and GetSkill('Spirit Speak') >= 80.0
        and GetSkill('Meditation') >= 80.0
        and GetSkill('Resisting Spells') >= 80.0
    )

def DetermineRole():
    has_smith = GetBlacksmithSkill() >= 40.0
    has_tailor = GetTailoringSkill() >= 40.0

    if (
        GetSkill('Mining') >= 40.0
        and GetSkill('Magery') >= 100.0
        and GetSkill('Meditation') >= 100.0
        and GetSkill('Animal Taming') >= 100.0
        and GetSkill('Animal Lore') >= 100.0
    ):
        return "Miner"
    elif has_smith and has_tailor:
        return "Crafter"
    elif has_smith:
        return "Blacksmith"
    elif has_tailor:
        return "Tailor"
    elif IsKnight():
        return "Knight"
    elif IsArcherTamer():
        return "Archer Tamer"
    elif IsDiscordMage():
        return "Discord Mage"
    elif IsMage():
        return "Mage"
    elif HasWeaponSkillAbove30():
        return "Combat (Default)"
    return "Unknown"


# ==========================================
# Movement & Rail Walking
# ==========================================

def RunToTile(x, y, z=None):
    global stuckPosCounter, lastStepPos, lastPathfindDest
    currentPos = (API.Player.X, API.Player.Y)

    # Prefer TazUO's built-in client pathfinder to eliminate step-by-step rubberbanding/lag
    if hasattr(API, "Pathfind"):
        is_pathfinding = getattr(API, "Pathfinding", None)
        already_active = is_pathfinding() if callable(is_pathfinding) else bool(is_pathfinding)

        if not already_active or lastPathfindDest != (x, y) or CheckTimer('pathfindTimer'):
            if currentPos == lastStepPos:
                stuckPosCounter += 1
            else:
                stuckPosCounter = 0
            lastStepPos = currentPos
            lastPathfindDest = (x, y)
            if z is not None:
                try:
                    API.Pathfind(x, y, z)
                except TypeError:
                    API.Pathfind(x, y)
            else:
                API.Pathfind(x, y)
            SetTimer('pathfindTimer', 0.85)
        return

    # Fallback directional run if Pathfind is unavailable
    if currentPos == lastStepPos:
        stuckPosCounter += 1
    else:
        stuckPosCounter = 0
    lastStepPos = currentPos

    dx = x - API.Player.X
    dy = y - API.Player.Y

    if dx > 0 and dy > 0: baseDir = "Southeast"
    elif dx > 0 and dy < 0: baseDir = "Northeast"
    elif dx < 0 and dy > 0: baseDir = "Southwest"
    elif dx < 0 and dy < 0: baseDir = "Northwest"
    elif dx > 0: baseDir = "East"
    elif dx < 0: baseDir = "West"
    elif dy > 0: baseDir = "South"
    else: baseDir = "North"

    if stuckPosCounter >= 2:
        altDirs = {
            "North": "Northeast", "South": "Southwest", "East": "Southeast", "West": "Northwest",
            "Northeast": "East", "Northwest": "North", "Southeast": "South", "Southwest": "West"
        }
        moveDir = altDirs.get(baseDir, baseDir)
        if hasattr(API, "Walk"):
            API.Walk(moveDir)
    else:
        if hasattr(API, "Run"):
            API.Run(baseDir)
        elif hasattr(API, "Walk"):
            API.Walk(baseDir)

def KiteFromEnemies(mobs, min_safe_dist=MAGE_MIN_SAFE_DIST, max_cast_dist=MAGE_MAX_CAST_DIST):
    """
    Kites away when any aggressive mob gets within <= min_safe_dist tiles.
    Picks an escape destination 5 tiles away that maximizes distance from all nearby enemies
    while keeping the primary target within casting range. Returns True if moving/retreating.
    """
    close_threats = [m for m in mobs if m.Distance <= min_safe_dist]
    if not close_threats:
        return False

    px, py = int(API.Player.X), int(API.Player.Y)

    # Calculate weighted repulsion vector away from all nearby threats
    repel_x = 0.0
    repel_y = 0.0
    for t in close_threats:
        dx = px - int(t.X)
        dy = py - int(t.Y)
        if dx == 0 and dy == 0:
            dx = 1
        weight = float((min_safe_dist + 2) - min(t.Distance, min_safe_dist))
        repel_x += dx * weight
        repel_y += dy * weight

    # Evaluate 8 candidate retreat directions (5 tiles out) and pick the safest tile
    directions = [
        (1, 0), (-1, 0), (0, 1), (0, -1),
        (1, 1), (1, -1), (-1, 1), (-1, -1)
    ]
    best_dest = None
    best_score = -999999.0
    step_out = 5

    for dir_x, dir_y in directions:
        cand_x = px + (dir_x * step_out)
        cand_y = py + (dir_y * step_out)

        # Minimum distance to any nearby threat from candidate tile
        min_threat_dist = min(Distance(cand_x, cand_y, int(t.X), int(t.Y)) for t in close_threats)
        # Alignment with repulsion vector
        align_score = (dir_x * repel_x) + (dir_y * repel_y)
        # Penalize if stuck in the exact same position
        stuck_penalty = -25.0 if stuckPosCounter >= 2 and (dir_x * repel_x > 0 and dir_y * repel_y > 0) else 0.0

        score = (min_threat_dist * 10.0) + align_score + stuck_penalty
        if score > best_score:
            best_score = score
            best_dest = (cand_x, cand_y)

    if best_dest:
        RunToTile(best_dest[0], best_dest[1])
        return True

    return False

def StepOneTileToward(target_x, target_y):
    """Takes a single directional step onto (target_x, target_y) when 1 tile away."""
    dx = target_x - API.Player.X
    dy = target_y - API.Player.Y
    if dx == 0 and dy == 0:
        return

    if dx > 0 and dy > 0: stepDir = "Southeast"
    elif dx > 0 and dy < 0: stepDir = "Northeast"
    elif dx < 0 and dy > 0: stepDir = "Southwest"
    elif dx < 0 and dy < 0: stepDir = "Northwest"
    elif dx > 0: stepDir = "East"
    elif dx < 0: stepDir = "West"
    elif dy > 0: stepDir = "South"
    else: stepDir = "North"

    if hasattr(API, "Walk"):
        API.Walk(stepDir)
    elif hasattr(API, "Run"):
        API.Run(stepDir)

def PathfindToHomeCoord(target_x, target_y, target_z, timeout_sec=25.0):
    """Directly pathfinds onto the exact home coordinate (X, Y, Z)."""
    global stuckPosCounter
    stuckPosCounter = 0
    API.SysMsg(f"Pathfinding to exact home coordinate ({target_x}, {target_y}, {target_z})...", 65)

    start_time = time.time()
    while not API.StopRequested and botActive and not API.Player.IsDead:
        if API.Player.X == target_x and API.Player.Y == target_y:
            API.SysMsg(f"Arrived at exact home coordinate ({API.Player.X}, {API.Player.Y}, {API.Player.Z}).", 65)
            return True
        if time.time() - start_time > timeout_sec:
            API.SysMsg(f"Timed out pathfinding to ({target_x}, {target_y}, {target_z}).", 33)
            return False

        if Distance(API.Player.X, API.Player.Y, target_x, target_y) == 1:
            StepOneTileToward(target_x, target_y)
            API.Pause(0.35)
        else:
            RunToTile(target_x, target_y, target_z)
            API.Pause(0.2)

    return False

def WalkToMobile(mobile, max_dist=2, timeout_sec=8.0):
    """Moves within `max_dist` tiles of a mobile NPC."""
    if not mobile:
        return False
    start = time.time()
    while not API.StopRequested and botActive and not API.Player.IsDead:
        refreshed = FindObjectSafe(mobile.Serial) or mobile
        if getattr(refreshed, "Distance", 99) <= max_dist:
            return True
        if time.time() - start > timeout_sec:
            return False
        RunToTile(int(refreshed.X), int(refreshed.Y))
        API.Pause(0.3)
    return False

def FindNearbyAreaAndWaypoint(max_range=WAYPOINT_DETECT_RANGE, preferred_keyword=None):
    best_area = None
    best_list = None
    best_idx = -1
    best_dist = max_range + 1

    for area_name, wp_list in allFacetAreas.items():
        if not wp_list:
            continue
        if preferred_keyword and preferred_keyword.lower() not in area_name.lower():
            continue
        for idx, wp in enumerate(wp_list):
            dist = Distance(API.Player.X, API.Player.Y, wp['X'], wp['Y'])
            if dist <= max_range and dist < best_dist:
                best_dist = dist
                best_area = area_name
                best_list = wp_list
                best_idx = idx

    return best_area, best_list, best_idx

def IsHomeArea(areaName):
    return "bleu" in areaName.lower()

def HasArrivedAtWaypoint(targetX, targetY, isLastWaypoint, isHomeRoute):
    distX = abs(API.Player.X - targetX)
    distY = abs(API.Player.Y - targetY)

    if distX == 0 and distY == 0:
        return True

    if isHomeRoute and not isLastWaypoint and distX <= 1 and distY <= 1:
        return True

    map_val = API.GetMap()
    if map_val == 0 and distX <= 1 and distY <= 1:
        if stuckPosCounter >= 2:
            API.SysMsg("Rail Walker (Felucca): Waypoint tile occupied! Proceeding from 3x3 position.", 48)
            return True

    return False

def HandleRailWalking():
    global currentWaypointIndex, activeWaypoints, activeAreaName, allFacetAreas
    if not allFacetAreas:
        return False

    if currentWaypointIndex == -1 or not activeWaypoints:
        matchedArea, matchedList, matchedIdx = FindNearbyAreaAndWaypoint(max_range=WAYPOINT_DETECT_RANGE)
        if matchedIdx != -1:
            activeAreaName = matchedArea
            activeWaypoints = matchedList
            currentWaypointIndex = matchedIdx
            API.SysMsg(f"Rail Walker: Triggered '{activeAreaName}' at WP #{currentWaypointIndex + 1}/{len(activeWaypoints)}!", 65)
        else:
            return False

    if currentWaypointIndex >= len(activeWaypoints):
        activeWaypoints = []
        activeAreaName = ""
        currentWaypointIndex = -1
        return False

    targetWp = activeWaypoints[currentWaypointIndex]
    isLast = (currentWaypointIndex == len(activeWaypoints) - 1)
    isHome = IsHomeArea(activeAreaName)

    if HasArrivedAtWaypoint(targetWp['X'], targetWp['Y'], isLastWaypoint=isLast, isHomeRoute=isHome):
        currentWaypointIndex += 1
        if currentWaypointIndex >= len(activeWaypoints):
            activeWaypoints = []
            activeAreaName = ""
            currentWaypointIndex = -1
            return False
        return True

    RunToTile(targetWp['X'], targetWp['Y'])
    return True


# ==========================================
# Combat & Utility Functions
# ==========================================

def HasWeaponSkillAbove30():
    for skill in ['Archery', 'Swordsmanship', 'Mace Fighting', 'Fencing']:
        if GetSkill(skill) >= 30.0: return True
    return False

def GetEquippedWeapon():
    rightHand = FindLayerItem("RightHand")
    if rightHand and rightHand.Graphic not in shieldIDs: return rightHand
    leftHand = FindLayerItem("LeftHand")
    if leftHand and leftHand.Graphic not in shieldIDs: return leftHand
    return None

def GetEquippedShield():
    leftHand = FindLayerItem("LeftHand")
    if leftHand and leftHand.Graphic in shieldIDs: return leftHand
    return None

def ManageShieldUsage():
    shield = GetEquippedShield()
    bushidoVal = GetSkill('Bushido')
    parryVal = GetSkill('Parry')
    if bushidoVal >= 50.0 and parryVal >= 50.0:
        if shield:
            UnEquipItemSafe(shield.Serial)
            API.Pause(0.5)
    elif parryVal > 30.0 and bushidoVal < 50.0:
        if not shield:
            bp = GetBackpack()
            for item in GetAllContainerItems(bp):
                if item.Graphic in shieldIDs:
                    EquipItemSafe(item.Serial)
                    API.Pause(0.6)
                    return

def GetHighestMeleeSkill():
    skills = {
        'Swordsmanship': GetSkill('Swordsmanship'),
        'Fencing': GetSkill('Fencing'),
        'Mace Fighting': GetSkill('Mace Fighting')
    }
    highestSkill = max(skills, key=skills.get)
    return highestSkill, skills[highestSkill]

def IsBossPresent():
    mobs = API.GetAllMobiles() or []
    bossKeywords = ['champion', 'lord', 'dread', 'paragon', 'baracoon', 'rikktor', 'mephitis', 'neira', 'semidar', 'silkani']
    for m in mobs:
        if m.Serial == API.Player.Serial or m.Distance > 12: continue
        if any(keyword in (getattr(m, "Name", "") or "").lower() for keyword in bossKeywords): return True
    return False

def FindBestMeleeWeapon(skillName, useTwoHanded, isBoss):
    bp = GetBackpack()
    db = WEAPON_DB.get(skillName, WEAPON_DB['Swordsmanship'])
    primaryCategory = '2H_Single' if (useTwoHanded and isBoss) else '2H_Whirlwind' if useTwoHanded else '1H_Single' if isBoss else '1H_Whirlwind'
    secondaryCategory = '2H_Single' if useTwoHanded else '1H_Single'
    
    primaryIDs = db.get(primaryCategory, [])
    secondaryIDs = db.get(secondaryCategory, [])
    
    items = GetAllContainerItems(bp)
    
    for item in items:
        if item.Graphic in primaryIDs: return item
    for item in items:
        if item.Graphic in secondaryIDs: return item
    for item in items:
        allSkillIDs = []
        for catList in db.values(): allSkillIDs.extend(catList)
        if item.Graphic in allSkillIDs: return item
    return None

def CheckAndSwitchWeapons():
    if not CheckTimer('weaponSwapTimer'): return
    equippedWeapon = GetEquippedWeapon()
    bp = GetBackpack()
    arrows = CountTypeInContainer(arrowItemID, bp)
    bolts = CountTypeInContainer(boltItemID, bp)
    archerySkill = GetSkill('Archery')

    if archerySkill >= 30.0 and (not equippedWeapon or equippedWeapon.Graphic in bowIDs or equippedWeapon.Graphic in crossbowIDs):
        if not equippedWeapon:
            items = GetAllContainerItems(bp)
            for item in items:
                if item.Graphic in bowIDs and arrows > 0:
                    SetTimer('weaponSwapTimer', 3.0)
                    EquipItemSafe(item.Serial)
                    API.Pause(0.6)
                    return
                elif item.Graphic in crossbowIDs and bolts > 0:
                    SetTimer('weaponSwapTimer', 3.0)
                    EquipItemSafe(item.Serial)
                    API.Pause(0.6)
                    return

    highestSkillName, highestSkillVal = GetHighestMeleeSkill()
    if equippedWeapon and highestSkillVal >= 30.0:
        ManageShieldUsage()
        return

    if not equippedWeapon and highestSkillVal >= 30.0:
        targetWeapon = FindBestMeleeWeapon(highestSkillName, False, IsBossPresent())
        if targetWeapon:
            SetTimer('weaponSwapTimer', 3.5)
            SetWarModeSafe(False)
            API.Pause(0.15)
            EquipItemSafe(targetWeapon.Serial)
            API.Pause(0.6)
            ManageShieldUsage()

def GetNormalizedNotoriety(mobile):
    """Normalizes TazUO API.Notoriety enum/int/string values (e.g. 'Notoriety.Murderer' -> 'murderer')."""
    raw = getattr(mobile, "Notoriety", None)
    if raw is None:
        return ""
    noto_enum = getattr(API, "Notoriety", None)
    if noto_enum is not None:
        if raw == getattr(noto_enum, "Innocent", -999): return "innocent"
        if raw == getattr(noto_enum, "Ally", -999): return "ally"
        if raw == getattr(noto_enum, "Attackable", -999) or raw == getattr(noto_enum, "Gray", -999): return "gray"
        if raw == getattr(noto_enum, "Criminal", -999): return "criminal"
        if raw == getattr(noto_enum, "Enemy", -999): return "enemy"
        if raw == getattr(noto_enum, "Murderer", -999): return "murderer"
        if raw == getattr(noto_enum, "Invulnerable", -999): return "invulnerable"

    s = str(raw).lower().strip()
    if "." in s:
        s = s.split(".")[-1].strip()
    return s

def GetAggressiveMobs():
    passiveAnimalBodyIDs = {
        0x00D9, 0x00C9, 0x00C8, 0x00E2, 0x00E4, 0x00CC, 0x00DC, 0x00D6, 0x00E1, 0x00D3,
        0x0006, 0x00D0, 0x00D1, 0x00D8, 0x00DF, 0x00EA, 0x00ED, 0x00CB, 0x00CD, 0x00CF,
        0x00D4, 0x00D7, 0x00DD, 0x00E7, 0x00E8, 0x00E9, 0x00EE, 0x0122, 0x0123, 0x0124
    }
    passiveAnimalNames = (
        'dog', 'cat', 'horse', 'pack horse', 'pack llama', 'llama', 'ostard', 'beetle',
        'bird', 'chicken', 'eagle', 'crane', 'turkey', 'penguin', 'parrot', 'crow', 'raven',
        'rabbit', 'jack rabbit', 'hind', 'great hart', 'deer', 'cow', 'bull', 'sheep',
        'goat', 'mountain goat', 'pig', 'boar', 'walrus', 'rat', 'sewer rat', 'mongbat',
        'gorilla', 'panther', 'cougar', 'black bear', 'brown bear', 'grizzly bear', 'timber wolf', 'grey wolf'
    )
    townNpcKeywords = (
        'healer', 'wandering healer', 'banker', 'minter', 'escort', 'town crier',
        'guard', 'provisioner', 'stablemaster', 'innkeeper', 'barkeep'
    )
    hostileNotorieties = ("4", "5", "6", "criminal", "enemy", "murderer", "red", "orange")
    grayNotorieties = ("3", "attackable", "gray", "grey")
    safeNotorieties = ("1", "2", "7", "innocent", "ally", "invulnerable", "blue", "green", "yellow")

    rawMobiles = API.GetAllMobiles() or []
    now = time.time()
    playerSerial = API.Player.Serial
    validMobiles = []

    for m in rawMobiles:
        if not m or m.Serial == playerSerial or m.Distance > 18 or m.IsDead:
            continue
        if m.Serial in tempIgnore and now < tempIgnore[m.Serial]:
            continue

        mobNameLower = (getattr(m, "Name", "") or "").lower().strip()
        mobTitleLower = (getattr(m, "Title", "") or "").lower().strip()
        fullIdentity = f"{mobNameLower} {mobTitleLower}".strip()

        if mobNameLower.startswith("tamed") or "a pet" in mobNameLower or "(tamed)" in mobNameLower:
            continue

        notorietyStr = GetNormalizedNotoriety(m)

        # Only ignore town NPCs if they are blue/green/yellow (never ignore hostile/gray monsters like "orcish mage")
        if notorietyStr in safeNotorieties and any(npc in fullIdentity for npc in townNpcKeywords):
            continue

        combatantSerial = getattr(m, "Combatant", 0) or getattr(m, "Target", 0) or 0
        isAttackingPlayer = (combatantSerial == playerSerial)
        isAggressiveState = isAttackingPlayer or bool(getattr(m, "InWarMode", False) or getattr(m, "WarMode", False))

        if isAttackingPlayer or notorietyStr in hostileNotorieties:
            validMobiles.append(m)
        elif notorietyStr in grayNotorieties:
            isPassiveAnimal = (
                getattr(m, "Graphic", -1) in passiveAnimalBodyIDs or
                mobNameLower in passiveAnimalNames or
                any(mobNameLower == f"a {a}" or mobNameLower == f"an {a}" for a in passiveAnimalNames)
            )
            if isPassiveAnimal and not isAttackingPlayer:
                continue
            if isAggressiveState or not isPassiveAnimal:
                validMobiles.append(m)

    validMobiles.sort(key=lambda m: m.Distance)
    return validMobiles

def IsTargetFullHealth(target):
    if not target:
        return False
    hits = getattr(target, "Hits", None)
    hits_max = getattr(target, "HitsMax", None)
    if hits is not None and hits_max is not None and hits_max > 0:
        return hits >= hits_max
    return False

def TryHonorFullHealthTarget(target):
    """Honors the target via Legion API.Virtue('Honor') before attacking if the target is at full health."""
    if not target or getattr(target, "IsDead", False):
        return False
    if target.Distance > 12:
        return False

    now = time.time()
    if target.Serial in honoredTargets and now < honoredTargets[target.Serial]:
        return False

    if not IsTargetFullHealth(target):
        return False

    if not CheckTimer('honorVirtueTimer'):
        return False

    API.CancelTarget()
    API.Virtue("Honor")

    if API.WaitForTarget(timeout=1.5):
        API.Target(target.Serial)
        honoredTargets[target.Serial] = now + 60.0
        SetTimer('honorVirtueTimer', 5.0)
        API.Pause(0.2)
        return True

    # Prevent rapid re-attempts on targets that cannot be honored
    honoredTargets[target.Serial] = now + 15.0
    SetTimer('honorVirtueTimer', 2.0)
    return False

def HandleChivalryHealing():
    if GetSkill('Chivalry') < 30.0 or not CheckTimer('chivHealTimer'):
        return False

    if API.Player.IsPoisoned and API.Player.Mana >= 10:
        API.CancelTarget()
        API.CastSpell('Cleanse by Fire')
        if API.WaitForTarget(timeout=2.0):
            API.TargetSelf()
            SetTimer('chivHealTimer', chivHealCooldownSec)
            API.Pause(0.35)
            return True

    healingSkill = GetSkill('Healing')
    hits_max = getattr(API.Player, "HitsMax", 100)
    # Use Close Wounds at <= 70% HP if using bandages, or <= 85% HP if relying purely on Chivalry
    healThreshold = (hits_max * 0.70) if healingSkill >= 30.0 else (hits_max * 0.85)

    if API.Player.Hits < healThreshold and API.Player.Mana >= 10:
        API.CancelTarget()
        API.CastSpell('Close Wounds')
        if API.WaitForTarget(timeout=2.0):
            API.TargetSelf()
            SetTimer('chivHealTimer', chivHealCooldownSec)
            API.Pause(0.35)
            return True

    return False

def HandleHealing():
    if GetSkill('Healing') < 30.0:
        return False

    hits_max = getattr(API.Player, "HitsMax", 100)
    if API.Player.Hits < hits_max and CheckTimer('bandageTimer'):
        if hasattr(API, "BandageSelf"):
            API.BandageSelf()
            SetTimer('bandageTimer', bandageCooldownSec)
            return True

        bp = API.Backpack if getattr(API, "Backpack", None) else GetBackpack()
        bandage = API.FindType(bandageItemID, bp)
        if bandage:
            bandage_serial = bandage.Serial if hasattr(bandage, "Serial") else bandage
            API.CancelTarget()
            API.UseObject(bandage_serial)
            if API.WaitForTarget(timeout=1.5):
                API.TargetSelf()
                SetTimer('bandageTimer', bandageCooldownSec)
                return True
    return False

def HandleSpellsAndAbilities(target):
    chivalrySkillValue = GetSkill('Chivalry')
    bushidoSkillObj = API.GetSkill('Bushido')
    bushidoSkill = bushidoSkillObj.Value if bushidoSkillObj else 0.0
    bushidoNeedsGain = (
        bushidoSkillObj is not None and
        str(getattr(bushidoSkillObj, "Lock", "up")).lower() in ("up", "0") and
        bushidoSkill < getattr(bushidoSkillObj, "Cap", 100.0)
    )

    if chivalrySkillValue >= 30.0:
        if 30.0 <= chivalrySkillValue <= 60.0:
            if CheckTimer('chivConsecrateTimer') and API.Player.Mana >= 15:
                API.CastSpell('Consecrate Weapon')
                SetTimer('chivConsecrateTimer', 9.0)
                API.Pause(0.15)
        elif 60.0 < chivalrySkillValue < 75.0:
            if CheckTimer('chivEnemyOfOneTimer') and API.Player.Mana >= 20:
                API.CastSpell('Enemy of One')
                SetTimer('chivEnemyOfOneTimer', 120.0)
                API.Pause(0.15)

    if bushidoSkill >= 30.0:
        if target.Distance <= 1:
            hits_max = getattr(API.Player, "HitsMax", 100)
            if API.Player.Hits < (hits_max * 0.70) and API.Player.Mana >= 10 and CheckTimer('bushidoSpellTimer'):
                API.CastSpell('Confidence')
                SetTimer('bushidoSpellTimer', bushidoSpellCooldownSec)
                API.Pause(0.15)
            elif bushidoNeedsGain and bushidoSkill >= 85.0 and API.Player.Mana >= 10:
                nearbyCount = sum(1 for m in GetAggressiveMobs() if m.Distance <= 2)
                if nearbyCount >= 2 and CheckTimer('bushidoMSTimer'):
                    API.CastSpell('Momentum Strike')
                    SetTimer('bushidoMSTimer', 2.5)
                elif CheckTimer('bushidoEvasionTimer'):
                    API.CastSpell('Evasion')
                    SetTimer('bushidoEvasionTimer', 21.0)
                    API.Pause(0.15)
                elif CheckTimer('bushidoLSTimer'):
                    API.CastSpell('Lightning Strike')
                    SetTimer('bushidoLSTimer', 2.5)
            elif bushidoSkill >= 50.0 and API.Player.Mana >= 10 and CheckTimer('bushidoLSTimer'):
                API.CastSpell('Lightning Strike')
                SetTimer('bushidoLSTimer', 2.5)
            elif API.Player.Mana >= 5 and CheckTimer('bushidoSpellTimer'):
                API.CastSpell('Counter Attack')
                SetTimer('bushidoSpellTimer', bushidoSpellCooldownSec)
                API.Pause(0.15)

def IsWaitingForLoot(mobs):
    """Detects if our previous target just died and holds near the corpse for autoloot."""
    global lastTargetSerial, lastTargetPos

    if lastTargetSerial != 0:
        prevMob = FindObjectSafe(lastTargetSerial) or next((m for m in (API.GetAllMobiles() or []) if m.Serial == lastTargetSerial), None)
        if prevMob is None or getattr(prevMob, "IsDead", False):
            SetTimer('lootWaitTimer', lootDelaySec)
            lastTargetSerial = 0
        else:
            lastTargetPos = (prevMob.X, prevMob.Y)

    if not CheckTimer('lootWaitTimer'):
        adjacentAttacker = next((m for m in mobs if m.Distance <= 1), None)
        if not adjacentAttacker:
            if lastTargetPos and Distance(API.Player.X, API.Player.Y, lastTargetPos[0], lastTargetPos[1]) > 2:
                RunToTile(lastTargetPos[0], lastTargetPos[1])
            return True

    return False

def HandleWeaponCombat():
    global lastTargetSerial, lastTargetPos, chaseStartTime, tempIgnore
    CheckAndSwitchWeapons()

    mobs = GetAggressiveMobs()
    if IsWaitingForLoot(mobs):
        return

    if not mobs:
        return

    hits_max = getattr(API.Player, "HitsMax", 100)
    if API.Player.Hits < (hits_max * 0.80):
        HandleChivalryHealing()
        HandleHealing()

    closeMobs = [m for m in mobs if m.Distance <= 2]
    targetToAttack = min(closeMobs, key=lambda m: getattr(m, "Hits", 100)) if closeMobs else min(mobs, key=lambda m: m.Distance)

    equippedWeapon = GetEquippedWeapon()
    hasBowEquipped = equippedWeapon and (equippedWeapon.Graphic in bowIDs or equippedWeapon.Graphic in crossbowIDs)
    isArchery = GetSkill('Archery') >= 30.0 and hasBowEquipped

    if lastTargetSerial != targetToAttack.Serial:
        lastTargetSerial = targetToAttack.Serial
        lastTargetPos = (targetToAttack.X, targetToAttack.Y)
        chaseStartTime = time.time()
    else:
        lastTargetPos = (targetToAttack.X, targetToAttack.Y)
        if not isArchery and targetToAttack.Distance > 1:
            if time.time() - chaseStartTime > 10.0:
                tempIgnore[targetToAttack.Serial] = time.time() + 15.0
                lastTargetSerial = 0
                return
        else:
            chaseStartTime = time.time()

    TryHonorFullHealthTarget(targetToAttack)
    SetWarModeSafe(True)
    API.Attack(targetToAttack.Serial)
    HandleSpellsAndAbilities(targetToAttack)
    
    if not isArchery and targetToAttack.Distance > 1:
        RunToTile(targetToAttack.X, targetToAttack.Y)

def HandleMinerDefense():
    """
    Defends the Miner:
    - If Followers >= 2 (bonded pet bodyguard active): ensures 'all guard', honors full-health target,
      engages API.Attack(target) so the guarding pet attacks it (never 'all kill'), and stands by
      casting Cure and Greater Heal when needed.
    - If Followers < 2 (solo miner): uses Magery (Mind Blast since EI is 0, plus Cure & Greater Heal).
    """
    global lastTargetSerial, lastTargetPos

    mobs = GetAggressiveMobs()
    if IsWaitingForLoot(mobs):
        return

    if not mobs:
        return

    magery = GetSkill('Magery')
    mana = getattr(API.Player, "Mana", 100)
    hits = getattr(API.Player, "Hits", 100)
    hits_max = getattr(API.Player, "HitsMax", 100)
    has_pet_bodyguard = MinerHasPetBodyguard()

    # 1. Cure poison / Greater Heal self when needed
    if CheckTimer('mageHealTimer'):
        if getattr(API.Player, "IsPoisoned", False) and magery >= 40.0 and mana >= 10:
            API.CancelTarget()
            API.CastSpell('Cure')
            if API.WaitForTarget(timeout=2.0):
                API.TargetSelf()
            SetTimer('mageHealTimer', 2.0)
            return

        heal_threshold = 0.80 if has_pet_bodyguard else 0.75
        if hits < (hits_max * heal_threshold) and magery >= 50.0 and mana >= 11:
            API.CancelTarget()
            API.CastSpell('Greater Heal')
            if API.WaitForTarget(timeout=2.2):
                API.TargetSelf()
            SetTimer('mageHealTimer', 2.2)
            return

    # 2. Select closest attacker
    targetToAttack = min(mobs, key=lambda m: m.Distance)
    lastTargetSerial = targetToAttack.Serial
    lastTargetPos = (targetToAttack.X, targetToAttack.Y)

    # 3. Pet Bodyguard Mode (Followers >= 2): guard mode + attack target (no 'all kill'), then wait & heal/cure
    if has_pet_bodyguard:
        if CheckTimer('petGuardCmdTimer'):
            if hasattr(API, "Msg"):
                API.Msg("all guard")
            elif hasattr(API, "Say"):
                API.Say("all guard")
            SetTimer('petGuardCmdTimer', 12.0)

        TryHonorFullHealthTarget(targetToAttack)
        SetWarModeSafe(True)
        API.Attack(targetToAttack.Serial)
        return

    # 4. Solo Miner Mode (Followers < 2): Honor at full health, engage war mode, and cast Mind Blast
    TryHonorFullHealthTarget(targetToAttack)
    SetWarModeSafe(True)
    API.Attack(targetToAttack.Serial)

    if targetToAttack.Distance > 10:
        RunToTile(targetToAttack.X, targetToAttack.Y)
        return

    if not CheckTimer('minerCastTimer'):
        return

    if magery >= 50.0 and mana >= 14:
        API.CancelTarget()
        API.CastSpell('Mind Blast')
        if API.WaitForTarget(timeout=2.4):
            API.Target(targetToAttack.Serial)
        SetTimer('minerCastTimer', 2.1)
    elif magery >= 40.0 and mana >= 11:
        API.CancelTarget()
        API.CastSpell('Lightning')
        if API.WaitForTarget(timeout=2.0):
            API.Target(targetToAttack.Serial)
        SetTimer('minerCastTimer', 1.8)
    elif magery >= 30.0 and mana >= 9:
        API.CancelTarget()
        API.CastSpell('Fireball')
        if API.WaitForTarget(timeout=1.8):
            API.Target(targetToAttack.Serial)
        SetTimer('minerCastTimer', 1.6)

def HandleMageHealing():
    """Handles self-cure and self-healing for Mage / Discord Mage roles."""
    if not CheckTimer('mageHealTimer'):
        return False

    magery = GetSkill('Magery')
    spirit_speak = GetSkill('Spirit Speak')
    spellweaving = GetSkill('Spellweaving')
    hits = getattr(API.Player, "Hits", 100)
    hits_max = getattr(API.Player, "HitsMax", 100)
    mana = getattr(API.Player, "Mana", 100)

    if getattr(API.Player, "IsPoisoned", False) and magery >= 40.0 and mana >= 10:
        API.CancelTarget()
        API.CastSpell('Cure')
        if API.WaitForTarget(timeout=2.0):
            API.TargetSelf()
        SetTimer('mageHealTimer', 2.0)
        return True

    if hits < (hits_max * 0.70):
        if magery >= 50.0 and mana >= 11:
            API.CancelTarget()
            API.CastSpell('Greater Heal')
            if API.WaitForTarget(timeout=2.2):
                API.TargetSelf()
            SetTimer('mageHealTimer', 2.2)
            return True
        elif spirit_speak >= 50.0 and mana >= 10:
            API.CancelTarget()
            API.CastSpell('Spirit Speak')
            SetTimer('mageHealTimer', 2.5)
            return True

    if spellweaving >= 50.0 and hits < (hits_max * 0.90) and mana >= 24 and CheckTimer('giftOfRenewalTimer'):
        API.CancelTarget()
        API.CastSpell('Gift of Renewal')
        if API.WaitForTarget(timeout=2.0):
            API.TargetSelf()
        SetTimer('giftOfRenewalTimer', 30.0)
        SetTimer('mageHealTimer', 1.8)
        return True

    return False

def TryBardDebuffTarget(target):
    """Applies Discordance or Peacemaking for Discord Mage before/during combat."""
    if not target or target.Distance > 10:
        return False

    now = time.time()
    if target.Serial in discordedTargets and now < discordedTargets[target.Serial]:
        return False
    if not CheckTimer('bardDebuffTimer'):
        return False

    disc_skill = GetSkill('Discordance')
    peace_skill = GetSkill('Peacemaking')
    if disc_skill < 50.0 and peace_skill < 50.0:
        return False

    bp = GetBackpack()
    instrument = None
    for inst_id in instruments:
        found = API.FindType(inst_id, bp)
        if found:
            instrument = found
            break

    if not instrument:
        return False

    skill_to_use = 'Discordance' if disc_skill >= peace_skill else 'Peacemaking'
    if hasattr(API, "UseSkill"):
        API.CancelTarget()
        API.UseSkill(skill_to_use)
        if API.WaitForTarget(timeout=1.5):
            if API.InJournal("What instrument shall you play"):
                API.ClearJournal()
                API.Target(instrument.Serial)
                if API.WaitForTarget(timeout=1.5):
                    API.Target(target.Serial)
            else:
                API.Target(target.Serial)
        discordedTargets[target.Serial] = now + 20.0
        SetTimer('bardDebuffTimer', 6.0)
        API.Pause(0.25)
        return True
    return False

def HandleMageCombat():
    """
    Ranged Mage / Discord Mage combat:
    - Never uses WarMode / API.Attack() so the client never rushes into melee range.
    - Backs off (kites) whenever any aggressive enemy gets within <= 5 tiles.
    - Holds at 6-8 tiles to cast Honor, debuffs, and offensive spells safely from range.
    """
    global lastTargetSerial, lastTargetPos, chaseStartTime, tempIgnore

    mobs = GetAggressiveMobs()
    if IsWaitingForLoot(mobs):
        return

    if not mobs:
        return

    # 1. Back off immediately if any aggressive mob gets too close (<= 5 tiles)
    is_retreating = KiteFromEnemies(mobs, min_safe_dist=MAGE_MIN_SAFE_DIST, max_cast_dist=MAGE_MAX_CAST_DIST)

    # 2. Heal / cure self (can be cast while retreating or at safe distance)
    if HandleMageHealing():
        return

    # If currently retreating from a melee mob right on top of us (<= 3 tiles), finish creating distance first
    if is_retreating and any(m.Distance <= 3 for m in mobs):
        return

    inRangeMobs = [m for m in mobs if m.Distance <= 10]
    targetToAttack = min(inRangeMobs, key=lambda m: getattr(m, "Hits", 100)) if inRangeMobs else mobs[0]

    if lastTargetSerial != targetToAttack.Serial:
        lastTargetSerial = targetToAttack.Serial
        lastTargetPos = (targetToAttack.X, targetToAttack.Y)
        chaseStartTime = time.time()
    else:
        lastTargetPos = (targetToAttack.X, targetToAttack.Y)
        if targetToAttack.Distance > 10:
            if time.time() - chaseStartTime > 10.0:
                tempIgnore[targetToAttack.Serial] = time.time() + 15.0
                lastTargetSerial = 0
                return
        else:
            chaseStartTime = time.time()

    # 3. Always Honor the target first if it is at full health
    TryHonorFullHealthTarget(targetToAttack)

    # 4. Move closer ONLY if target is beyond max casting range (> 8 tiles)
    if targetToAttack.Distance > MAGE_MAX_CAST_DIST:
        RunToTile(targetToAttack.X, targetToAttack.Y)
        return

    # 5. Discordance / Peacemaking debuff if Discord Mage
    if characterRole == "Discord Mage":
        TryBardDebuffTarget(targetToAttack)

    # 6. Defensive / utility buffs (Attune Weapon)
    spellweaving = GetSkill('Spellweaving')
    mana = getattr(API.Player, "Mana", 100)
    if spellweaving >= 50.0 and mana >= 24 and CheckTimer('attuneWeaponTimer'):
        API.CancelTarget()
        API.CastSpell('Attune Weapon')
        SetTimer('attuneWeaponTimer', 60.0)
        SetTimer('mageCastTimer', 1.5)
        return

    # 7. Offensive spell rotation from safe ranged distance
    if not CheckTimer('mageCastTimer'):
        return

    magery = GetSkill('Magery')
    eval_intel = GetEvalIntelSkill()
    necro = GetSkill('Necromancy')
    nearbyCount = sum(1 for m in mobs if m.Distance <= 2)

    if necro >= 60.0 and nearbyCount >= 2 and mana >= 23:
        API.CancelTarget()
        API.CastSpell('Wither')
        SetTimer('mageCastTimer', 2.2)
    elif eval_intel < 50.0 and magery >= 50.0 and mana >= 14:
        API.CancelTarget()
        API.CastSpell('Mind Blast')
        if API.WaitForTarget(timeout=2.4):
            API.Target(targetToAttack.Serial)
        SetTimer('mageCastTimer', 2.1)
    elif magery >= 70.0 and mana >= 40 and getattr(targetToAttack, "Hits", 0) > 60:
        API.CancelTarget()
        API.CastSpell('Flamestrike')
        if API.WaitForTarget(timeout=2.8):
            API.Target(targetToAttack.Serial)
        SetTimer('mageCastTimer', 2.4)
    elif magery >= 60.0 and mana >= 20:
        API.CancelTarget()
        API.CastSpell('Energy Bolt')
        if API.WaitForTarget(timeout=2.5):
            API.Target(targetToAttack.Serial)
        SetTimer('mageCastTimer', 2.1)
    elif magery >= 40.0 and mana >= 11:
        API.CancelTarget()
        API.CastSpell('Lightning')
        if API.WaitForTarget(timeout=2.0):
            API.Target(targetToAttack.Serial)
        SetTimer('mageCastTimer', 1.8)
    elif magery >= 30.0 and mana >= 9:
        API.CancelTarget()
        API.CastSpell('Fireball')
        if API.WaitForTarget(timeout=1.8):
            API.Target(targetToAttack.Serial)
        SetTimer('mageCastTimer', 1.6)


# ==========================================
# Mining, Smelting & Crafting Functions
# ==========================================

def FindNearbyForge():
    """Finds the configured forgeSerial or locates the closest forge within 3 tiles using UInt32-safe calls."""
    if forgeSerial:
        forge = FindObjectSafe(forgeSerial)
        if forge:
            return forge

    if hasattr(API, "GetItemsOnGround"):
        try:
            for item in (API.GetItemsOnGround(3) or []):
                if getattr(item, "Graphic", 0) in forgeGraphicIDs:
                    return item
        except Exception:
            pass

    if hasattr(API, "FindTypeAll"):
        for g in forgeGraphicIDs:
            for world_container in (0, 0xFFFFFFFF):
                try:
                    for item in (API.FindTypeAll(g, world_container) or []):
                        if getattr(item, "Distance", 99) <= 3:
                            return item
                except Exception:
                    pass

    return None

def CombineOreStacksInContainer(container_serial):
    """Combines separate ore stacks of identical (Graphic, Hue) inside container_serial so 1-unit piles merge."""
    for oreId in oreItemIDs:
        if hasattr(API, "FindTypeAll"):
            ores = API.FindTypeAll(oreId, container_serial) or []
        else:
            ores = []
        if len(ores) <= 1:
            continue

        by_hue = {}
        for o in ores:
            by_hue.setdefault(GetItemHue(o), []).append(o)

        for hue, group in by_hue.items():
            if len(group) <= 1:
                continue
            target_stack = group[0]
            for extra_stack in group[1:]:
                if API.StopRequested or not botActive:
                    return
                API.MoveItem(extra_stack.Serial, target_stack.Serial, 0)
                API.Pause(0.85)

def FindSmeltableOreInContainer(container_serial):
    """Returns the first ore stack in container_serial with enough units to smelt (1 for 0x19B9, 2+ for others)."""
    for oreId in oreItemIDs:
        min_needed = 1 if oreId == 0x19B9 else 2
        if hasattr(API, "FindTypeAll"):
            ores = API.FindTypeAll(oreId, container_serial) or []
            for o in ores:
                if (getattr(o, "Amount", 1) or 1) >= min_needed:
                    return o
        else:
            ore = API.FindType(oreId, container_serial)
            if ore and (getattr(ore, "Amount", 1) or 1) >= min_needed:
                return ore
    return None

def DepositIngotsIfNeeded(bp, force=False):
    """Deposits ingots from backpack into CRAFTING_RESOURCES_BAG if forced or backpack weight exceeds 75%."""
    if CountTypeInContainer(ingotItemID, bp) <= 0:
        return True
    curWeight = getattr(API.Player, "Weight", 0) or 0
    maxWeight = getattr(API.Player, "WeightMax", getattr(API.Player, "MaxWeight", 400)) or 400
    if not force and curWeight < (maxWeight * 0.75):
        return True
    API.UseObject(CRAFTING_RESOURCES_BAG)
    API.Pause(0.6)
    return MoveAllTypeFromBackpackToContainer(ingotItemID, bp, CRAFTING_RESOURCES_BAG, "Ingot")

def SplitOreChunkInsideBag(ore_stack, chunk_amount, container_serial):
    """
    Splits `chunk_amount` units off `ore_stack` and places the split stack back inside `container_serial`
    (without moving any ore into the player's backpack). Returns the newly separated ore item object.
    """
    graphic = getattr(ore_stack, "Graphic", 0x19B9)
    hue = GetItemHue(ore_stack)
    before_serials = set()
    if hasattr(API, "FindTypeAll"):
        for o in (API.FindTypeAll(graphic, container_serial) or []):
            before_serials.add(o.Serial)

    API.MoveItem(ore_stack.Serial, container_serial, chunk_amount)
    API.Pause(0.95)

    if hasattr(API, "FindTypeAll"):
        for o in (API.FindTypeAll(graphic, container_serial) or []):
            if o.Serial not in before_serials and GetItemHue(o) == hue:
                return o
        for o in (API.FindTypeAll(graphic, container_serial) or []):
            if GetItemHue(o) == hue and (getattr(o, "Amount", 0) or 0) == chunk_amount:
                return o
    return None

def SmeltOreFromOreBag():
    """
    Smelts ore directly inside oreBagSerial without moving ore into the backpack.
    If an ore pile is too large for the resulting ingots (0.1 stones each) to fit safely in the
    Blacksmith's backpack, separates a large ingot-safe chunk inside oreBagSerial and smelts that chunk.
    """
    bp = GetBackpack()
    API.UseObject(oreBagSerial)
    API.Pause(0.8)

    CombineOreStacksInContainer(oreBagSerial)

    if not FindSmeltableOreInContainer(oreBagSerial):
        return

    forge = FindNearbyForge()
    if not forge:
        API.SysMsg("Blacksmith ERROR: No forge found within 3 tiles to smelt ore!", 33)
        return

    API.UseObject(CRAFTING_RESOURCES_BAG)
    API.Pause(0.8)
    API.SysMsg("Blacksmith: Smelting ore directly from ore bag...", 65)

    smelt_guard = 0
    while not API.StopRequested and botActive and not API.Player.IsDead and smelt_guard < 150:
        API.UseObject(oreBagSerial)
        API.Pause(0.5)

        oreStack = FindSmeltableOreInContainer(oreBagSerial)
        if not oreStack:
            break

        if not DepositIngotsIfNeeded(bp, force=False):
            break

        oreGraphic = getattr(oreStack, "Graphic", 0x19B9)
        minUnitsRequired = 1 if oreGraphic == 0x19B9 else 2
        stackAmount = getattr(oreStack, "Amount", 1) or 1
        ingotsPerUnit = ORE_INGOT_YIELD.get(oreGraphic, 2.0)
        ingotWeightPerOreUnit = ingotsPerUnit * 0.1

        curWeight = getattr(API.Player, "Weight", 0) or 0
        maxWeight = getattr(API.Player, "WeightMax", getattr(API.Player, "MaxWeight", 400)) or 400
        safeAvailableWeight = max(0.0, (maxWeight - 10) - curWeight)
        expectedIngotWeight = stackAmount * ingotWeightPerOreUnit

        targetOreToSmelt = oreStack

        if expectedIngotWeight > safeAvailableWeight:
            if not DepositIngotsIfNeeded(bp, force=True):
                break
            curWeight = getattr(API.Player, "Weight", 0) or 0
            safeAvailableWeight = max(0.0, (maxWeight - 10) - curWeight)

            if (stackAmount * ingotWeightPerOreUnit) > safeAvailableWeight:
                maxSafeUnits = int(safeAvailableWeight // ingotWeightPerOreUnit)
                if maxSafeUnits < minUnitsRequired:
                    API.SysMsg("Blacksmith WARNING: Backpack too full to hold resulting ingots safely!", 33)
                    break

                if stackAmount - maxSafeUnits == 1 and (maxSafeUnits - 1) >= minUnitsRequired:
                    maxSafeUnits -= 1

                splitChunk = SplitOreChunkInsideBag(oreStack, maxSafeUnits, oreBagSerial)
                if not splitChunk:
                    API.SysMsg("Blacksmith WARNING: Failed to split ore chunk inside ore bag.", 33)
                    break
                targetOreToSmelt = splitChunk

        smelt_guard += 1
        API.ClearJournal()
        API.CancelTarget()
        API.UseObject(targetOreToSmelt.Serial)
        if API.WaitForTarget(timeout=2.0):
            API.Target(forge.Serial)
        API.Pause(1.1)

        if API.InJournal("not enough of metal-bearing ore"):
            API.ClearJournal()
            CombineOreStacksInContainer(oreBagSerial)
            if not FindSmeltableOreInContainer(oreBagSerial):
                break

        DepositIngotsIfNeeded(bp, force=False)

    CombineOreStacksInContainer(oreBagSerial)
    DepositIngotsIfNeeded(bp, force=True)
    API.SysMsg("Blacksmith: Finished smelting ore batch.", 65)

def EnsureTinkerToolStock():
    if GetSkill('Tinkering') < 30.0:
        return
    bp = GetBackpack()
    API.UseObject(tinkerToolBagSerial)
    API.Pause(0.8)

    currentToolCount = CountTypeInContainer(tinkerToolItemID, tinkerToolBagSerial)
    if currentToolCount >= 10: 
        return

    API.SysMsg(f"Tinker: Auto-crafting Tinker Tools ({currentToolCount}/10)...", 65)

    while not API.StopRequested and currentToolCount < 10 and botActive and not API.Player.IsDead:
        backpackTools = CountTypeInContainer(tinkerToolItemID, bp)
        if backpackTools < 1:
            if API.HasGump(tinkeringGumpID):
                API.CloseGump(tinkeringGumpID)
                API.Pause(0.3)
                
            spareTool = API.FindType(tinkerToolItemID, tinkerToolBagSerial)
            if spareTool:
                API.MoveItem(spareTool.Serial, bp, 1)
                API.Pause(0.8)
            else:
                API.SysMsg("Tinker ERROR: Out of Tinker Tools entirely!", 33)
                break

        backpackIngots = CountTypeInContainer(ingotItemID, bp, ingotColor)
        if backpackIngots < 4:
            if API.HasGump(tinkeringGumpID):
                API.CloseGump(tinkeringGumpID)
                API.Pause(0.3)
            if not PullPlainIngotsToBackpack(bp, 50):
                API.SysMsg("Tinker ERROR: Out of Plain Iron Ingots (0x0000) in Crafting Resources Bag!", 33)
                break

        if not API.HasGump(tinkeringGumpID):
            tinkerTool = API.FindType(tinkerToolItemID, bp)
            if tinkerTool:
                API.CancelTarget()
                API.UseObject(tinkerTool.Serial)
                API.WaitForGump(tinkeringGumpID, 3.0)

        if API.HasGump(tinkeringGumpID):
            API.ReplyGump(tinkerToolGumpButton, tinkeringGumpID)
            API.Pause(2.2)

        if hasattr(API, "FindTypeAll"):
            tools = API.FindTypeAll(tinkerToolItemID, bp) or []
            for idx in range(1, len(tools)):
                API.MoveItem(tools[idx].Serial, tinkerToolBagSerial, 1)
                API.Pause(0.6)

        currentToolCount = CountTypeInContainer(tinkerToolItemID, tinkerToolBagSerial)
        API.SysMsg(f"Tinker: Tool bag stock: {currentToolCount}/10", 65)

    if API.HasGump(tinkeringGumpID): API.CloseGump(tinkeringGumpID)

def EnsureTinkeredItemStock(item_id, target_bag_serial, gump_button, target_count, ingots_per_craft, label, retain_in_backpack=0):
    """Generic Tinker restocker that crafts `item_id` via Tinkering until `target_bag_serial` holds `target_count`, while keeping `retain_in_backpack` in the backpack."""
    bp = GetBackpack()
    if GetSkill('Tinkering') < 30.0:
        if retain_in_backpack > 0:
            EnsureToolRetainedInBackpack(item_id, bp, target_bag_serial, label)
        return

    EnsureTinkerToolStock()

    API.UseObject(target_bag_serial)
    API.Pause(0.8)

    if CountTypeInContainer(item_id, bp) > retain_in_backpack:
        if not MoveAllTypeFromBackpackToContainer(item_id, bp, target_bag_serial, label, keep_count=retain_in_backpack):
            return

    currentCount = CountTypeInContainer(item_id, target_bag_serial)
    if currentCount >= target_count:
        if retain_in_backpack > 0:
            EnsureToolRetainedInBackpack(item_id, bp, target_bag_serial, label)
        return

    API.SysMsg(f"Blacksmith/Tinker: Auto-crafting {label}s ({currentCount}/{target_count})...", 65)

    while not API.StopRequested and currentCount < target_count and botActive and not API.Player.IsDead:
        backpackIngots = CountTypeInContainer(ingotItemID, bp, ingotColor)
        if backpackIngots < ingots_per_craft:
            if API.HasGump(tinkeringGumpID):
                API.CloseGump(tinkeringGumpID)
                API.Pause(0.3)
            if not PullPlainIngotsToBackpack(bp, 50):
                API.SysMsg(f"Tinker ERROR: Out of Plain Iron Ingots (0x0000) in Crafting Resources Bag while crafting {label}s!", 33)
                break

        backpackTools = CountTypeInContainer(tinkerToolItemID, bp)
        if backpackTools < 1:
            spareTool = API.FindType(tinkerToolItemID, tinkerToolBagSerial)
            if spareTool:
                API.MoveItem(spareTool.Serial, bp, 1)
                API.Pause(0.8)
            else:
                API.SysMsg(f"Tinker ERROR: Out of Tinker Tools to craft {label}s!", 33)
                break

        if not API.HasGump(tinkeringGumpID):
            tinkerTool = API.FindType(tinkerToolItemID, bp)
            if tinkerTool:
                API.CancelTarget()
                API.UseObject(tinkerTool.Serial)
                API.WaitForGump(tinkeringGumpID, 3.0)

        if API.HasGump(tinkeringGumpID):
            API.ReplyGump(gump_button, tinkeringGumpID)
            API.Pause(1.5)
            wait_tries = 0
            while not API.StopRequested and not API.HasGump(tinkeringGumpID) and wait_tries < 20:
                API.Pause(0.1)
                wait_tries += 1

        if CountTypeInContainer(item_id, bp) > retain_in_backpack:
            if not MoveAllTypeFromBackpackToContainer(item_id, bp, target_bag_serial, label, keep_count=retain_in_backpack):
                break

        currentCount = CountTypeInContainer(item_id, target_bag_serial)
        API.SysMsg(f"Tinker: {label} bag stock: {currentCount}/{target_count}", 65)

    if CountTypeInContainer(item_id, bp) > retain_in_backpack:
        MoveAllTypeFromBackpackToContainer(item_id, bp, target_bag_serial, label, keep_count=retain_in_backpack)

    if retain_in_backpack > 0:
        EnsureToolRetainedInBackpack(item_id, bp, target_bag_serial, label)

    if API.HasGump(tinkeringGumpID):
        API.CloseGump(tinkeringGumpID)

def EnsurePickaxeStock():
    EnsureTinkeredItemStock(
        pickaxeItemID,
        pickaxeSupplyBagSerial,
        pickaxeGumpButton,
        PICKAXE_STOCK_TARGET,
        4,
        "Pickaxe"
    )

def EnsurePenStock():
    EnsureTinkeredItemStock(
        penItemID,
        penSupplyBagSerial,
        scribePenGumpButton,
        PEN_STOCK_TARGET,
        2,
        "Scribe's Pen"
    )

def EnsureTongsStock():
    EnsureTinkeredItemStock(
        tongsItemID,
        smithHammerBagSerial,
        tongsGumpButton,
        TONGS_STOCK_TARGET,
        1,
        "Tongs",
        retain_in_backpack=1
    )

def EnsureSewingKitStock():
    EnsureTinkeredItemStock(
        sewingKitItemID,
        sewingKitBagSerial,
        sewingKitGumpButton,
        SEWING_KIT_STOCK_TARGET,
        2,
        "Sewing Kit",
        retain_in_backpack=1
    )

def EnsureFletchingToolStock():
    EnsureTinkeredItemStock(
        fletchingToolItemID,
        fletchingToolBagSerial,
        fletchingToolGumpButton,
        FLETCHING_TOOL_STOCK_TARGET,
        3,
        "Fletcher's Tool"
    )

def EnsureDrawKnifeStock():
    EnsureTinkeredItemStock(
        drawKnifeItemID,
        carpentryToolBagSerial,
        drawKnifeGumpButton,
        DRAW_KNIFE_STOCK_TARGET,
        2,
        "Draw Knife"
    )


# ==========================================
# Bulk Order Deed (BOD) Automation (Blacksmith & Tailor)
# ==========================================

def FindBodVendor(profession):
    """
    Returns the configured Blacksmith or Tailor vendor mobile, or auto-detects the nearest
    matching NPC vendor within 12 tiles if the configured serial is 0x00000000.
    """
    configured_serial = blacksmithVendorSerial if profession == "blacksmith" else tailorVendorSerial
    if configured_serial:
        vendor = FindObjectSafe(configured_serial)
        if vendor:
            return vendor

    keywords = (
        ("blacksmith", "weaponsmith", "armorer", "armourer")
        if profession == "blacksmith"
        else ("tailor", "weaver")
    )

    mobs = API.GetAllMobiles() or []
    best_vendor = None
    best_dist = 999

    for m in mobs:
        if not m or m.Serial == API.Player.Serial or getattr(m, "IsDead", False):
            continue
        dist = getattr(m, "Distance", 99)
        if dist > 12:
            continue
        name_lower = (getattr(m, "Name", "") or "").lower()
        title_lower = (getattr(m, "Title", "") or "").lower()
        full_id = f"{name_lower} {title_lower}"
        if any(kw in full_id for kw in keywords) and dist < best_dist:
            best_dist = dist
            best_vendor = m

    return best_vendor

def FindNearbyTrashBarrel():
    """Finds the configured trashBarrelSerial or auto-detects a nearby Trash Barrel (0x0E77) within 3 tiles."""
    if trashBarrelSerial:
        barrel = FindObjectSafe(trashBarrelSerial)
        if barrel:
            return barrel

    if hasattr(API, "GetItemsOnGround"):
        try:
            for item in (API.GetItemsOnGround(3) or []):
                if getattr(item, "Graphic", 0) == trashBarrelGraphicID:
                    return item
        except Exception:
            pass

    if hasattr(API, "FindTypeAll"):
        for world_container in (0, 0xFFFFFFFF):
            try:
                for item in (API.FindTypeAll(trashBarrelGraphicID, world_container) or []):
                    if getattr(item, "Distance", 99) <= 3:
                        return item
            except Exception:
                pass

    return None

def CloseCraftingGump():
    if API.HasGump(craftingGumpID):
        API.CloseGump(craftingGumpID)
        API.Pause(0.3)

def CloseAllBodGumps():
    for gid in SMALL_BOD_GUMP_IDS + LARGE_BOD_GUMP_IDS + BOD_OFFER_GUMP_IDS:
        if API.HasGump(gid):
            API.CloseGump(gid)
            API.Pause(0.25)

def RequestBodFromVendor(profession):
    """Walks to the Blacksmith or Tailor vendor, requests a BOD offer via context menu, and accepts it."""
    vendor = FindBodVendor(profession)
    if not vendor:
        API.SysMsg(f"BOD: No {profession.capitalize()} vendor found nearby (set serial or stand within 12 tiles).", 48)
        return False

    if getattr(vendor, "Distance", 99) > 2:
        if not WalkToMobile(vendor, max_dist=2, timeout_sec=8.0):
            API.SysMsg(f"BOD: Could not reach {profession.capitalize()} vendor.", 33)
            return False

    # Try primary configured context menu index first, then standard adjacent indices if needed
    candidate_indices = [BOD_VENDOR_CONTEXT_INDEX]
    for fallback_idx in (1, 0, 2):
        if fallback_idx not in candidate_indices:
            candidate_indices.append(fallback_idx)

    for ctx_idx in candidate_indices:
        if API.StopRequested or not botActive or API.Player.IsDead:
            return False

        API.ClearJournal()
        API.CancelTarget()
        API.ContextMenu(vendor.Serial, ctx_idx)
        API.Pause(1.0)

        # Check Small BOD Offer Gump
        for gid in SMALL_BOD_GUMP_IDS:
            if API.HasGump(gid):
                API.ReplyGump(1, gid)
                API.Pause(0.8)
                API.SysMsg(f"BOD: Accepted new Small {profession.capitalize()} BOD!", 65)
                return True

        # Check Large BOD Offer Gump
        for gid in LARGE_BOD_GUMP_IDS:
            if API.HasGump(gid):
                if ACCEPT_LARGE_BODS:
                    API.ReplyGump(1, gid)
                    API.Pause(0.8)
                    API.SysMsg(f"BOD: Accepted new Large {profession.capitalize()} BOD!", 65)
                else:
                    API.CloseGump(gid)
                return True

        if API.InJournal("offer may be available") or API.InJournal("not ready") or API.InJournal("try again"):
            API.SysMsg(f"BOD: {profession.capitalize()} vendor offer not ready yet.", 48)
            return False

    return False

def ParseBodDeed(bod_item):
    """
    Parses a BOD item (0x2258) from its tooltip properties.
    Returns a dict with:
      serial, isLarge, profession ("blacksmith" / "tailor" / None),
      exceptional (bool), material (str), amount (int),
      items (list of {"name": str, "current": int, "spec": dict or None})
    """
    raw_text = GetItemFullText(bod_item, preserve_newlines=True)
    if not raw_text:
        return None

    lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
    lower_all = raw_text.lower()

    is_large = "large bulk order" in lower_all
    exceptional = "must be exceptional" in lower_all

    # Parse required amount ("Amount to make: 15")
    amount_match = re.search(r'amount to make:\s*(\d+)', lower_all)
    target_amount = int(amount_match.group(1)) if amount_match else 0

    # Parse material requirement ("All items must be made with dull copper ingots." / "spined leather.")
    material = None
    mat_match = re.search(r'must be made with\s+([a-z\s]+?)\s+(ingots|leather)\b', lower_all)
    if mat_match:
        material = mat_match.group(1).strip()

    # Parse item lines ("platemail tunic: 0" or "fancy dress: 10")
    parsed_items = []
    ignore_prefixes = (
        "a bulk order", "bulk order", "small bulk order", "large bulk order",
        "all items must", "amount to make", "weight:", "blessed", "insured"
    )
    for ln in lines:
        ln_low = ln.lower()
        if any(ln_low.startswith(pref) for pref in ignore_prefixes):
            continue
        m = re.match(r'^([a-z0-9\'\-\s]+?):\s*(\d+)$', ln_low)
        if m:
            item_name = m.group(1).strip()
            cur_count = int(m.group(2))
            spec = BLACKSMITH_BOD_ITEMS.get(item_name) or TAILOR_BOD_ITEMS.get(item_name)
            parsed_items.append({
                "name": item_name,
                "current": cur_count,
                "spec": spec,
            })

    # Determine profession ("blacksmith" or "tailor")
    profession = None
    if parsed_items:
        first_name = parsed_items[0]["name"]
        if first_name in BLACKSMITH_BOD_ITEMS:
            profession = "blacksmith"
        elif first_name in TAILOR_BOD_ITEMS:
            profession = "tailor"

    if not profession:
        if material in INGOT_MATERIALS and material != "iron":
            profession = "blacksmith"
        elif material in LEATHER_MATERIALS and material != "regular":
            profession = "tailor"
        elif GetItemHue(bod_item) == 0x044E:
            profession = "blacksmith"
        elif GetItemHue(bod_item) == 0x0483:
            profession = "tailor"

    # Normalize default material
    if not material:
        if profession == "blacksmith":
            material = "iron"
        elif parsed_items and parsed_items[0]["spec"] and parsed_items[0]["spec"]["res"] == "leather":
            material = "regular"
        else:
            material = "cloth"

    return {
        "serial": bod_item.Serial,
        "isLarge": is_large,
        "profession": profession,
        "exceptional": exceptional,
        "material": material,
        "amount": target_amount,
        "items": parsed_items,
    }

def IsBodCompleted(bod_info):
    if not bod_info or bod_info["amount"] <= 0 or not bod_info["items"]:
        return False
    return all(entry["current"] >= bod_info["amount"] for entry in bod_info["items"])

def EnsureCutTailoringStockInBag(res_type, hue):
    """
    If CRAFTING_RESOURCES_BAG only has uncut bolts of cloth or uncut hides of the needed hue,
    pulls a stack to backpack and cuts them with scissors (0x0F9E) so cut cloth/leather is available.
    """
    bp = GetBackpack()
    scissors = API.FindType(scissorsItemID, bp) or API.FindType(scissorsItemID, CRAFTING_RESOURCES_BAG)
    if not scissors:
        return False

    if scissors.Container != bp:
        API.MoveItem(scissors.Serial, bp, 1)
        API.Pause(0.75)

    raw_ids = boltOfClothItemIDs if res_type == "cloth" else hideItemIDs
    for raw_id in raw_ids:
        if hasattr(API, "FindTypeAll"):
            stacks = API.FindTypeAll(raw_id, CRAFTING_RESOURCES_BAG) or []
        else:
            single = API.FindType(raw_id, CRAFTING_RESOURCES_BAG)
            stacks = [single] if single else []

        for st in stacks:
            if GetItemHue(st) == hue:
                pull_amt = min(10, getattr(st, "Amount", 1) or 1)
                API.MoveItem(st.Serial, bp, pull_amt)
                API.Pause(0.8)
                bp_raw = API.FindType(raw_id, bp)
                if bp_raw:
                    API.CancelTarget()
                    API.UseObject(scissors.Serial)
                    if API.WaitForTarget(timeout=2.0):
                        API.Target(bp_raw.Serial)
                        API.Pause(0.8)
                    return True
    return False

def PullCraftingResourceForBod(res_type, material_name, min_needed):
    """
    Ensures at least `min_needed` units of the required ingot/cloth/leather (matching hue)
    are in the player's backpack, pulling from CRAFTING_RESOURCES_BAG.
    """
    bp = GetBackpack()
    if res_type == "ingot":
        mat_info = INGOT_MATERIALS.get(material_name, INGOT_MATERIALS["iron"])
        hue = mat_info["hue"]
        candidate_ids = [ingotItemID]
    elif res_type == "leather":
        mat_info = LEATHER_MATERIALS.get(material_name, LEATHER_MATERIALS["regular"])
        hue = mat_info["hue"]
        candidate_ids = leatherItemIDs
    else:  # "cloth"
        hue = 0x0000
        candidate_ids = clothItemIDs

    # Check if backpack already has enough
    current_in_bp = sum(CountTypeInContainer(gid, bp, hue) for gid in candidate_ids)
    if current_in_bp >= min_needed:
        return True

    CloseCraftingGump()
    API.UseObject(CRAFTING_RESOURCES_BAG)
    API.Pause(0.8)

    pull_target = max(min_needed * 3, 40)
    for gid in candidate_ids:
        if hasattr(API, "FindTypeAll"):
            stacks = API.FindTypeAll(gid, CRAFTING_RESOURCES_BAG) or []
        else:
            single = API.FindType(gid, CRAFTING_RESOURCES_BAG)
            stacks = [single] if single else []

        for st in stacks:
            if GetItemHue(st) == hue:
                avail = getattr(st, "Amount", 1) or 1
                to_move = min(pull_target - current_in_bp, avail)
                if to_move > 0:
                    API.MoveItem(st.Serial, bp, to_move)
                    API.Pause(0.85)
                    current_in_bp = sum(CountTypeInContainer(g, bp, hue) for g in candidate_ids)
                    if current_in_bp >= min_needed:
                        return True

    # If cloth/leather wasn't cut yet, try cutting bolts/hides from CRAFTING_RESOURCES_BAG
    if res_type in ("cloth", "leather"):
        if EnsureCutTailoringStockInBag(res_type, hue):
            current_in_bp = sum(CountTypeInContainer(g, bp, hue) for g in candidate_ids)
            if current_in_bp >= min_needed:
                return True

    return current_in_bp >= min_needed

def EnsureCraftToolInBackpack(profession):
    """Ensures at least 1 Tongs (for Blacksmithy) or Sewing Kit (for Tailoring) is in backpack."""
    bp = GetBackpack()
    if profession == "blacksmith":
        if CountTypeInContainer(tongsItemID, bp) < 1:
            EnsureTongsStock()
        return API.FindType(tongsItemID, bp)
    else:
        if CountTypeInContainer(sewingKitItemID, bp) < 1:
            EnsureSewingKitStock()
        return API.FindType(sewingKitItemID, bp)

def IsCraftedItemExceptional(item):
    text = GetItemFullText(item).lower()
    return "exceptional" in text

def DisposeNonExceptionalItem(item, profession):
    """Trashes a non-exceptional crafted item in the Trash Barrel (or dropChestSerial fallback)."""
    if not item:
        return
    CloseCraftingGump()

    # For cloth Tailor items, cutting with scissors recycles cloth immediately
    bp = GetBackpack()
    scissors = API.FindType(scissorsItemID, bp)
    if profession == "tailor" and scissors:
        API.CancelTarget()
        API.UseObject(scissors.Serial)
        if API.WaitForTarget(timeout=1.5):
            API.Target(item.Serial)
            API.Pause(0.65)
            if not FindObjectSafe(item.Serial):
                return

    barrel = FindNearbyTrashBarrel()
    dest_serial = barrel.Serial if barrel else dropChestSerial
    if dest_serial:
        API.MoveItem(item.Serial, dest_serial, 0)
        API.Pause(0.75)

def CombineItemIntoBod(bod_serial, item_serial):
    """Opens the Small BOD gump, clicks Combine (button 2), and targets `item_serial`."""
    CloseCraftingGump()
    CloseAllBodGumps()

    API.CancelTarget()
    API.UseObject(bod_serial)
    API.Pause(0.75)

    active_gid = None
    for gid in SMALL_BOD_GUMP_IDS:
        if API.HasGump(gid):
            active_gid = gid
            break

    if not active_gid:
        API.SysMsg("BOD WARNING: Small BOD gump did not open to combine item.", 33)
        return False

    API.ReplyGump(2, active_gid)
    if API.WaitForTarget(timeout=2.5):
        API.Target(item_serial)
        API.Pause(0.75)
        CloseAllBodGumps()
        return True

    CloseAllBodGumps()
    return False

def SelectCraftingMaterialIfNeeded(tool_serial, res_type, material_name):
    """Selects colored ingot or colored leather in the 0x38920ABD crafting gump."""
    if res_type == "cloth":
        return True
    if res_type == "ingot" and material_name == "iron":
        mat_btn = INGOT_MATERIALS["iron"]["btn"]
    elif res_type == "ingot":
        mat_btn = INGOT_MATERIALS.get(material_name, {}).get("btn")
    else:
        mat_btn = LEATHER_MATERIALS.get(material_name, {}).get("btn")

    if not mat_btn:
        return False

    if not API.HasGump(craftingGumpID):
        API.CancelTarget()
        API.UseObject(tool_serial)
        API.WaitForGump(craftingGumpID, 3.0)

    if API.HasGump(craftingGumpID):
        API.ReplyGump(CRAFT_MATERIAL_MENU_BUTTON, craftingGumpID)
        API.Pause(0.6)
        if API.HasGump(craftingGumpID):
            API.ReplyGump(mat_btn, craftingGumpID)
            API.Pause(0.6)
            return True
    return False

def TurnInCompletedBod(bod_serial, profession):
    """Walks to the Blacksmith or Tailor vendor and drops the completed BOD onto them."""
    vendor = FindBodVendor(profession)
    if not vendor:
        API.SysMsg(f"BOD: Cannot turn in completed {profession} BOD (vendor not found).", 33)
        return False

    if getattr(vendor, "Distance", 99) > 2:
        if not WalkToMobile(vendor, max_dist=2, timeout_sec=8.0):
            return False

    CloseCraftingGump()
    CloseAllBodGumps()
    API.CancelTarget()
    API.MoveItem(bod_serial, vendor.Serial, 0)
    API.Pause(1.0)

    # Close any reward/confirmation popup if the server displays one
    CloseAllBodGumps()
    API.SysMsg(f"BOD: Turned in completed {profession.capitalize()} BOD to vendor!", 65)
    return True

def CraftAndFillSingleBod(bod_item):
    """Crafts all missing items for a Small Blacksmith or Tailor BOD and combines them into the deed."""
    bod_info = ParseBodDeed(bod_item)
    if not bod_info:
        return False

    profession = bod_info["profession"]
    if not profession:
        return False

    # Check if this character has the required craft skill
    if profession == "blacksmith" and GetBlacksmithSkill() < 40.0:
        return False
    if profession == "tailor" and GetTailoringSkill() < 40.0:
        return False

    # Handle Large BODs: turn in if complete, otherwise store in BOD book if configured
    if bod_info["isLarge"]:
        if IsBodCompleted(bod_info):
            return TurnInCompletedBod(bod_info["serial"], profession)
        if bodBookSerial and FindObjectSafe(bodBookSerial):
            API.MoveItem(bod_info["serial"], bodBookSerial, 0)
            API.Pause(0.8)
        return False

    # Turn in immediately if already complete
    if IsBodCompleted(bod_info):
        return TurnInCompletedBod(bod_info["serial"], profession)

    if not bod_info["items"]:
        return False

    entry = bod_info["items"][0]
    spec = entry["spec"]
    if not spec:
        API.SysMsg(f"BOD WARNING: Unknown BOD item '{entry['name']}', skipping.", 48)
        skippedBodSerials[bod_info["serial"]] = time.time() + 600.0
        return False

    bp = GetBackpack()
    res_type = spec["res"]
    res_cost = spec["cost"]
    item_graphic = spec["itemID"]
    material_name = bod_info["material"]
    need_exceptional = bod_info["exceptional"]

    if res_type == "ingot":
        expected_hue = INGOT_MATERIALS.get(material_name, INGOT_MATERIALS["iron"])["hue"]
    elif res_type == "leather":
        expected_hue = LEATHER_MATERIALS.get(material_name, LEATHER_MATERIALS["regular"])["hue"]
    else:
        expected_hue = 0x0000

    API.SysMsg(
        f"BOD: Filling {profession.capitalize()} BOD -> {entry['name']} "
        f"({entry['current']}/{bod_info['amount']}, mat={material_name}, exc={need_exceptional})",
        65,
    )

    material_selected = False
    safety_attempts = 0
    max_attempts = (bod_info["amount"] - entry["current"]) * 8 + 10

    while not API.StopRequested and botActive and not API.Player.IsDead and safety_attempts < max_attempts:
        safety_attempts += 1

        # Refresh BOD progress from tooltip
        refreshed_item = FindObjectSafe(bod_info["serial"])
        if not refreshed_item:
            break
        bod_info = ParseBodDeed(refreshed_item)
        if not bod_info or IsBodCompleted(bod_info):
            break

        # First check if a matching valid item is already sitting loose in the backpack
        existing_items = API.FindTypeAll(item_graphic, bp) if hasattr(API, "FindTypeAll") else []
        combined_loose = False
        for loose in (existing_items or []):
            if GetItemHue(loose) == expected_hue:
                if not need_exceptional or IsCraftedItemExceptional(loose):
                    if CombineItemIntoBod(bod_info["serial"], loose.Serial):
                        combined_loose = True
                        material_selected = False
                        break
        if combined_loose:
            continue

        # Ensure crafting resources are in the backpack
        if not PullCraftingResourceForBod(res_type, material_name, res_cost):
            API.SysMsg(f"BOD WARNING: Out of {material_name} {res_type} for '{entry['name']}'!", 33)
            if SKIP_MISSING_COLORED_MATS:
                skippedBodSerials[bod_info["serial"]] = time.time() + 300.0
            CloseCraftingGump()
            return False

        # Ensure crafting tool (Tongs or Sewing Kit) is in the backpack
        tool = EnsureCraftToolInBackpack(profession)
        if not tool:
            API.SysMsg(f"BOD ERROR: No crafting tool available for {profession}!", 33)
            CloseCraftingGump()
            return False

        # Open crafting gump & select material (if colored ingot/leather)
        if not API.HasGump(craftingGumpID):
            API.CancelTarget()
            API.UseObject(tool.Serial)
            API.WaitForGump(craftingGumpID, 3.0)
            material_selected = False

        if not material_selected:
            SelectCraftingMaterialIfNeeded(tool.Serial, res_type, material_name)
            material_selected = True

        # Record existing item serials in backpack before crafting
        before_serials = {
            it.Serial for it in (API.FindTypeAll(item_graphic, bp) or [])
        } if hasattr(API, "FindTypeAll") else set()

        # Select category and craft item
        if API.HasGump(craftingGumpID):
            API.ReplyGump(spec["catBtn"], craftingGumpID)
            API.Pause(0.55)
        if API.HasGump(craftingGumpID):
            API.ReplyGump(spec["itemBtn"], craftingGumpID)
            API.Pause(1.8)

        # Locate the newly crafted item in backpack
        after_items = API.FindTypeAll(item_graphic, bp) if hasattr(API, "FindTypeAll") else []
        new_items = [it for it in (after_items or []) if it.Serial not in before_serials]
        if not new_items:
            continue

        crafted = new_items[0]
        if need_exceptional and not IsCraftedItemExceptional(crafted):
            API.SysMsg(f"BOD: Non-exceptional {entry['name']} -> disposing...", 48)
            DisposeNonExceptionalItem(crafted, profession)
            material_selected = False
            continue

        CombineItemIntoBod(bod_info["serial"], crafted.Serial)
        material_selected = False

    CloseCraftingGump()

    # Check if BOD is now finished and turn it in to the vendor
    final_item = FindObjectSafe(bod_info["serial"])
    if final_item:
        final_info = ParseBodDeed(final_item)
        if final_info and IsBodCompleted(final_info):
            return TurnInCompletedBod(final_info["serial"], profession)

    return False

def HandleBodAutomation():
    """
    Runs Blacksmith & Tailor BOD automation:
    1. Every 31 minutes, checks both Blacksmith and Tailor vendors for new BOD offers.
    2. Fills any Small Blacksmith / Tailor BODs in backpack and turns them in to the vendor.
    """
    has_smith = GetBlacksmithSkill() >= 40.0
    has_tailor = GetTailoringSkill() >= 40.0
    if not has_smith and not has_tailor:
        return

    # 1. Poll Blacksmith & Tailor vendors every 31 minutes
    if CheckTimer('bodVendorCheckTimer'):
        API.SysMsg("BOD: Checking Blacksmith & Tailor vendors for new BOD offers...", 65)
        if has_smith:
            RequestBodFromVendor("blacksmith")
            API.Pause(0.8)
        if has_tailor:
            RequestBodFromVendor("tailor")
            API.Pause(0.8)
        SetTimer('bodVendorCheckTimer', bodCheckIntervalSec)

    # 2. Scan backpack for any BODs to fill and return
    bp = GetBackpack()
    bods = API.FindTypeAll(bodItemID, bp) if hasattr(API, "FindTypeAll") else []
    if not bods:
        single = API.FindType(bodItemID, bp)
        bods = [single] if single else []

    now = time.time()
    for bod_item in bods:
        if API.StopRequested or not botActive or API.Player.IsDead:
            break
        if bod_item.Serial in skippedBodSerials and now < skippedBodSerials[bod_item.Serial]:
            continue
        CraftAndFillSingleBod(bod_item)


def FindAllRunebooksInBackpack():
    """Finds all runebooks (0x22C5) in the backpack (and 1 level of sub-bags)."""
    bp = GetBackpack()
    all_items = GetAllContainerItems(bp)
    found_books = []

    for it in all_items:
        g = getattr(it, "Graphic", getattr(it, "ItemID", 0))
        if g == runebookItemID:
            found_books.append(it)
        elif g in (0x0E75, 0x0E76, 0x0E79, 0x09B0):  # Backpack, Bag, Pouch
            sub_items = GetAllContainerItems(it.Serial)
            for sub in sub_items:
                if getattr(sub, "Graphic", getattr(sub, "ItemID", 0)) == runebookItemID:
                    found_books.append(sub)

    return found_books

def GetRunebookByName(namePrefix):
    for book in FindAllRunebooksInBackpack():
        if namePrefix.lower() in GetItemFullText(book).lower():
            return book
    return None

def GetMiningRunebooks(debug=False):
    raw_books = FindAllRunebooksInBackpack()
    books = []
    debug_descriptions = []

    for book in raw_books:
        full_text = GetItemFullText(book)
        debug_descriptions.append(f"0x{book.Serial:X}: '{full_text}'")
        match = re.search(r'mining\s*(\d+)', full_text, re.IGNORECASE)
        if match:
            book_num = int(match.group(1))
            books.append((book_num, full_text, book))

    if not books and debug:
        if debug_descriptions:
            API.SysMsg(f"Miner DEBUG: Found {len(raw_books)} runebooks -> " + " | ".join(debug_descriptions), 48)
        else:
            API.SysMsg(f"Miner DEBUG: 0 runebooks (0x22C5) detected in backpack 0x{GetBackpack() or 0:X}.", 48)

    # Sort numerically by book number (Mining 01 -> Mining 02 -> Mining 03 -> Mining 10)
    books.sort(key=lambda x: x[0])
    return [b[2] for b in books]

def GetHuntingRunebooks(debug=False):
    """Finds all runebooks named 'Hunting ...' in the backpack (inactive until ENABLE_HUNTING_RUNEBOOK_RECALL = True)."""
    raw_books = FindAllRunebooksInBackpack()
    books = []

    for book in raw_books:
        full_text = GetItemFullText(book)
        match = re.search(r'hunting\s*([a-z0-9_-]*)', full_text, re.IGNORECASE)
        if match:
            tag = match.group(1).strip()
            sort_key = int(tag) if tag.isdigit() else tag.lower()
            books.append((sort_key, full_text, book))

    books.sort(key=lambda x: str(x[0]))
    return [b[2] for b in books]

def RecallHomeUsingBook():
    """Recalls home using the 'Bleu Bases' runebook (Magery Recall preferred, Chivalry Sacred Journey fallback)."""
    homeBook = GetRunebookByName("Bleu Bases")
    if not homeBook:
        EnsureBackpackOpened()
        homeBook = GetRunebookByName("Bleu Bases")

    if not homeBook:
        API.SysMsg('ERROR: "Bleu Bases" runebook not found in backpack!', 33)
        return False

    useMagery = (GetSkill('Magery') >= 40.0)
    requiredMana = 11 if useMagery else 15
    if API.Player.Mana < requiredMana:
        API.SysMsg(f"Waiting for Mana ({API.Player.Mana}/{requiredMana}) to Recall home...", 48)
        while not API.StopRequested and API.Player.Mana < requiredMana and botActive and not API.Player.IsDead:
            if len(GetAggressiveMobs()) > 0:
                if characterRole == "Miner":
                    HandleMinerDefense()
                elif characterRole in ["Discord Mage", "Mage"]:
                    HandleMageCombat()
                else:
                    HandleWeaponCombat()
            API.Pause(0.5)

    API.CancelTarget()
    API.UseObject(homeBook.Serial)
    if API.WaitForGump(0x554B87F3, 5.0):
        API.ReplyGump(5 if useMagery else 7, 0x554B87F3)
    API.Pause(4.0)
    return True

def RecallToHuntingSpot(globalIndex, requiredMana=11):
    """Recalls to a rune in 'Hunting ...' runebooks when ENABLE_HUNTING_RUNEBOOK_RECALL is enabled."""
    global currentHuntingSpotLabel
    if not ENABLE_HUNTING_RUNEBOOK_RECALL:
        return False

    huntingBooks = GetHuntingRunebooks(debug=False)
    if not huntingBooks:
        EnsureBackpackOpened()
        huntingBooks = GetHuntingRunebooks(debug=True)

    if not huntingBooks:
        API.SysMsg('Combat: No "Hunting ..." runebooks found in backpack.', 48)
        return False

    bookIndex = (globalIndex - 1) // 16
    runeIndexInBook = ((globalIndex - 1) % 16) + 1
    if bookIndex >= len(huntingBooks):
        bookIndex = 0

    targetBook = huntingBooks[bookIndex]
    bookText = GetItemFullText(targetBook)
    bookMatch = re.search(r'(hunting\s*[a-z0-9_-]*)', bookText, re.IGNORECASE)
    bookName = bookMatch.group(1).strip() if bookMatch else f"Hunting Book #{bookIndex + 1}"
    currentHuntingSpotLabel = f"{bookName} - Rune #{runeIndexInBook} (Spot #{globalIndex})"

    useMagery = (GetSkill('Magery') >= 40.0)
    minMana = requiredMana if useMagery else 15
    if API.Player.Mana < minMana:
        API.SysMsg(f"Combat: Low Mana ({API.Player.Mana}/{minMana})! Waiting to recall...", 48)
        while not API.StopRequested and API.Player.Mana < minMana and botActive and not API.Player.IsDead:
            API.Pause(1.0)

    buttonID = (5 + ((runeIndexInBook - 1) * 6)) if useMagery else (7 + ((runeIndexInBook - 1) * 6))
    API.CancelTarget()
    API.UseObject(targetBook.Serial)
    if API.WaitForGump(0x554B87F3, 5.0):
        API.ReplyGump(buttonID, 0x554B87F3)
    API.Pause(4.0)
    return True

def HandleCombatOverweightRecall():
    """When a combat character reaches >= 90% max weight, recalls home and unloads gold into goldBagSerial."""
    global currentWaypointIndex, activeWaypoints, activeAreaName, wasInCombat
    global currentHuntingRuneIndex, combatWaitingAtHome

    if not IsOverweightThreshold(0.90):
        return False

    bp = GetBackpack()
    cur_w = getattr(API.Player, "Weight", 0) or 0
    max_w = getattr(API.Player, "WeightMax", getattr(API.Player, "MaxWeight", 400)) or 400
    API.SysMsg(f"Combat ({characterRole}): Reached 90% max weight ({cur_w}/{max_w})! Recalling home to unload gold...", 48)

    SetWarModeSafe(False)
    activeWaypoints = []
    activeAreaName = ""
    currentWaypointIndex = -1
    wasInCombat = False

    if RecallHomeUsingBook():
        PathfindToHomeCoord(HOME_DEST_X, HOME_DEST_Y, HOME_DEST_Z, timeout_sec=25.0)
        UnloadGoldFromBackpack(bp, goldBagSerial, max_passes=4)

        if ENABLE_HUNTING_RUNEBOOK_RECALL:
            huntingBooks = GetHuntingRunebooks()
            if huntingBooks:
                maxRunes = len(huntingBooks) * 16
                currentHuntingRuneIndex = (currentHuntingRuneIndex % maxRunes) + 1
                API.SysMsg(f"Combat: Recalling to {currentHuntingSpotLabel}...", 65)
                RecallToHuntingSpot(currentHuntingRuneIndex, requiredMana=20)
                combatWaitingAtHome = False
                return True

        combatWaitingAtHome = True
        API.SysMsg("Combat: Gold unloaded at home. Standing by (Hunting runebook recall not yet enabled).", 65)
    return True

def RecallToSpot(globalIndex, requiredMana=11):
    global savedMiningSpot, currentMiningSpotLabel
    savedMiningSpot = None  

    miningBooks = GetMiningRunebooks(debug=False)
    if not miningBooks:
        EnsureBackpackOpened()
        miningBooks = GetMiningRunebooks(debug=True)

    if not miningBooks:
        API.SysMsg('Miner ERROR: No "Mining xx" runebooks found in backpack!', 33)
        API.Pause(3.0)
        return

    bookIndex = (globalIndex - 1) // 16
    runeIndexInBook = ((globalIndex - 1) % 16) + 1

    if bookIndex >= len(miningBooks): bookIndex = 0

    targetBook = miningBooks[bookIndex]
    bookText = GetItemFullText(targetBook)
    bookMatch = re.search(r'(mining\s*\d+)', bookText, re.IGNORECASE)
    bookName = bookMatch.group(1) if bookMatch else f"Book #{bookIndex + 1}"
    currentMiningSpotLabel = f"{bookName} - Rune #{runeIndexInBook} (Spot #{globalIndex})"

    if API.Player.Mana < requiredMana:
        API.SysMsg(f"Miner: Low Mana ({API.Player.Mana}/{requiredMana})! Waiting...", 48)
        while not API.StopRequested and API.Player.Mana < requiredMana and botActive and not API.Player.IsDead:
            if len(GetAggressiveMobs()) > 0:
                HandleMinerDefense()
                return
            API.Pause(1.0)

    # Prefer Magery Recall (Button 5 base); fallback to Chivalry Sacred Journey (Button 7 base) only if Magery < 40
    useMagery = (GetSkill('Magery') >= 40.0)
    buttonID = (5 + ((runeIndexInBook - 1) * 6)) if useMagery else (7 + ((runeIndexInBook - 1) * 6))
    
    API.CancelTarget()
    API.UseObject(targetBook.Serial)
    if API.WaitForGump(0x554B87F3, 5.0):
        API.ReplyGump(buttonID, 0x554B87F3)
    API.Pause(4.0)
    savedMiningSpot = (int(API.Player.X), int(API.Player.Y))
    ResetMiningTileCaches()

def IsMinerReadyToLeave():
    bp = GetBackpack()
    if GetTotalOreCountInBackpack(bp) > 0:
        return False

    if GetTotalRareGemCountInBackpack(bp) > 0:
        return False

    if GetTotalGoldCountInBackpack(bp) > 0:
        return False

    if CountTypeInContainer(pickaxeItemID, bp) < 2:
        return False

    hits_max = getattr(API.Player, "HitsMax", 100)
    mana_max = getattr(API.Player, "ManaMax", 100)
    stam, stam_max = GetPlayerStamina()
    if API.Player.Hits < hits_max or API.Player.Mana < mana_max or stam < stam_max:
        return False
    return True

def PerformHomeUnloadAndRestock():
    global currentMiningRuneIndex, miningState, savedMiningSpot
    
    savedMiningSpot = None  
    bp = GetBackpack()
    
    # 1. Recall Home using Magery Recall (Button 5)
    if RecallHomeUsingBook():
        ResetMiningTileCaches()

    # 2. Directly pathfind onto exact home coordinate X=765, Y=1160, Z=25 after recalling home
    PathfindToHomeCoord(HOME_DEST_X, HOME_DEST_Y, HOME_DEST_Z, timeout_sec=25.0)

    # 3. Unload ores into dropChestSerial, rare mining gems into CRAFTING_RESOURCES_BAG, and gold into goldBagSerial
    UnloadOresFromBackpack(bp, dropChestSerial, max_passes=4)
    UnloadGemsFromBackpack(bp, CRAFTING_RESOURCES_BAG, max_passes=3)
    UnloadGoldFromBackpack(bp, goldBagSerial, max_passes=3)

    # 4. Restock
    neededPickaxes = 2 - CountTypeInContainer(pickaxeItemID, bp)
    if neededPickaxes > 0:
        API.UseObject(pickaxeSupplyBagSerial)
        API.Pause(1.0)
        if hasattr(API, "FindTypeAll"):
            bagPickaxes = API.FindTypeAll(pickaxeItemID, pickaxeSupplyBagSerial) or []
            for p in bagPickaxes[:neededPickaxes]:
                API.MoveItem(p.Serial, bp, 1)
                API.Pause(0.95)

    # 5. Wait safely at home AND actively retry unloading/restocking if anything remained
    if not IsMinerReadyToLeave():
        API.SysMsg('Miner: Resting at base until HP, Mana & Stamina reach 100% and backpack is clear...', 65)
        while not API.StopRequested and not IsMinerReadyToLeave() and botActive and not API.Player.IsDead:
            if len(GetAggressiveMobs()) > 0:
                HandleMinerDefense()
                continue

            if GetTotalOreCountInBackpack(bp) > 0:
                UnloadOresFromBackpack(bp, dropChestSerial, max_passes=2)

            if GetTotalRareGemCountInBackpack(bp) > 0:
                UnloadGemsFromBackpack(bp, CRAFTING_RESOURCES_BAG, max_passes=2)

            if GetTotalGoldCountInBackpack(bp) > 0:
                UnloadGoldFromBackpack(bp, goldBagSerial, max_passes=2)

            if CountTypeInContainer(pickaxeItemID, bp) < 2:
                neededPickaxes = 2 - CountTypeInContainer(pickaxeItemID, bp)
                API.UseObject(pickaxeSupplyBagSerial)
                API.Pause(1.0)
                if hasattr(API, "FindTypeAll"):
                    bagPickaxes = API.FindTypeAll(pickaxeItemID, pickaxeSupplyBagSerial) or []
                    for p in bagPickaxes[:neededPickaxes]:
                        API.MoveItem(p.Serial, bp, 1)
                        API.Pause(0.95)

            API.Pause(1.0)

    # 6. Advance Index
    miningBooks = GetMiningRunebooks()
    maxRunes = len(miningBooks) * 16 if miningBooks else 16
    currentMiningRuneIndex = (currentMiningRuneIndex % maxRunes) + 1
    
    API.SysMsg(f"Miner: Fully rested! Recalling to Mining Spot #{currentMiningRuneIndex} of {maxRunes}...", 65)
    RecallToSpot(currentMiningRuneIndex, requiredMana=20)
    miningState = "STATE_MINING"

def GetBackpackPickaxeWithLeastUses():
    bp = GetBackpack()
    if hasattr(API, "FindTypeAll"):
        pickaxes = API.FindTypeAll(pickaxeItemID, bp) or []
        if not pickaxes: return None
        return pickaxes[0]
    return API.FindType(pickaxeItemID, bp)

def MineSurroundingTilesAtSpot():
    global miningState, savedMiningSpot
    bp = GetBackpack()
    if IsOverweightThreshold(0.90):
        PerformHomeUnloadAndRestock()
        return

    if getattr(API.Player, "Mount", None) is not None:
        API.UseObject(API.Player.Serial)
        API.Pause(0.8)

    if savedMiningSpot is None:
        savedMiningSpot = (int(API.Player.X), int(API.Player.Y))
        ResetMiningTileCaches()

    ResetMiningCachesIfMoved()

    originX, originY = savedMiningSpot
    originZ = int(API.Player.Z)
    startingOreCount = GetTotalOreCountInBackpack(bp)

    # Prioritized 3x3 offsets (center -> cardinal -> diagonal)
    offsets = [
        (0, 0),
        (0, -1), (0, 1), (-1, 0), (1, 0),
        (-1, -1), (-1, 1), (1, -1), (1, 1),
    ]

    for dx, dy in offsets:
        targetX = originX + dx
        targetY = originY + dy
        tile_key = (targetX, targetY)

        if len(GetAggressiveMobs()) > 0 or IsOverweightThreshold(0.90) or API.Player.IsDead or API.StopRequested:
            return

        if tile_key in NO_ORE_TILE_CACHE or tile_key in NON_MINEABLE_TILE_CACHE:
            continue

        _, tile_graphic, tile_z, is_mineable, is_land = GetMineableTileInfo(targetX, targetY)
        if not is_mineable:
            NON_MINEABLE_TILE_CACHE.add(tile_key)
            continue

        API.ClearJournal()
        
        while not API.StopRequested:
            if IsOverweightThreshold(0.90) or len(GetAggressiveMobs()) > 0:
                return

            pickaxe = GetBackpackPickaxeWithLeastUses()
            if not pickaxe:
                PerformHomeUnloadAndRestock()
                return

            use_failover = tile_key in TARGET_FAILOVER_CACHE
            API.CancelTarget()
            API.UseObject(pickaxe.Serial)
            if API.WaitForTarget(timeout=2.0):
                TargetMineTileSafe(
                    targetX,
                    targetY,
                    tile_z if tile_z is not None else originZ,
                    graphic=tile_graphic,
                    is_land=is_land,
                    use_failover=use_failover,
                )
            else:
                TARGET_FAILOVER_CACHE.add(tile_key)
                break

            if use_failover:
                TARGET_FAILOVER_CACHE.discard(tile_key)

            API.Pause(0.8)

            if any(API.InJournal(msg) for msg in NO_ORE_JOURNAL_TEXTS):
                NO_ORE_TILE_CACHE.add(tile_key)
                TARGET_FAILOVER_CACHE.discard(tile_key)
                API.ClearJournal()
                break

            if any(API.InJournal(msg) for msg in INVALID_TILE_JOURNAL_TEXTS):
                NON_MINEABLE_TILE_CACHE.add(tile_key)
                TARGET_FAILOVER_CACHE.discard(tile_key)
                API.ClearJournal()
                break

            if any(API.InJournal(msg) for msg in SIGHT_FAILOVER_JOURNAL_TEXTS):
                API.ClearJournal()
                if not use_failover:
                    TARGET_FAILOVER_CACHE.add(tile_key)
                    continue
                NO_ORE_TILE_CACHE.add(tile_key)
                TARGET_FAILOVER_CACHE.discard(tile_key)
                break

            if not any(API.InJournal(msg) for msg in DIG_PROGRESS_JOURNAL_TEXTS) and not use_failover:
                TARGET_FAILOVER_CACHE.add(tile_key)

            API.ClearJournal()
            if len(GetAggressiveMobs()) > 0:
                return
            API.Pause(0.4)

    if len(GetAggressiveMobs()) == 0:
        endingOreCount = GetTotalOreCountInBackpack(bp)
        if endingOreCount <= startingOreCount:
            SendGuildMessage(f"Mining alert: {currentMiningSpotLabel} at ({originX}, {originY}) yielded 0 ore (too close to previous spot).")
        PerformHomeUnloadAndRestock()

def HandleMiningCycle():
    global miningState, savedMiningSpot
    if len(GetAggressiveMobs()) > 0: return

    if savedMiningSpot is not None:
        spotX, spotY = savedMiningSpot
        if API.Player.X != spotX or API.Player.Y != spotY:
            API.SysMsg(f"Miner: Returning to active mining spot ({spotX}, {spotY})...", 65)
            RunToTile(spotX, spotY)
            return

    if miningState == "STATE_IDLE":
        RecallToSpot(currentMiningRuneIndex, requiredMana=20)
        miningState = "STATE_MINING"
    elif miningState == "STATE_MINING":
        MineSurroundingTilesAtSpot()
    elif miningState == "STATE_HOME_UNLOAD":
        PerformHomeUnloadAndRestock()


# ==========================================
# Main Bot Execution Loop
# ==========================================

def ToggleBot():
    global botActive, characterRole
    global currentWaypointIndex, wasInCombat, combatWaitingAtHome
    
    botActive = not botActive
    
    if not botActive:
        API.SysMsg('=== Auto Bot: OFF ===', 33)
        return

    combatWaitingAtHome = False
    LoadFacetWaypoints()
    characterRole = DetermineRole()
    API.SysMsg(f"=== Auto Bot: ON | Role Detected: {characterRole} ===", 65)
    EnsureBackpackOpened()

    while not API.StopRequested and botActive and not API.Player.IsDead:
        
        if characterRole == "Miner":
            HandleChivalryHealing()
            HandleHealing()
            if len(GetAggressiveMobs()) > 0 or not CheckTimer('lootWaitTimer'):
                HandleMinerDefense()
            else:
                HandleMiningCycle()

        elif characterRole in ["Discord Mage", "Mage"]:
            HandleChivalryHealing()
            HandleHealing()

            if HandleCombatOverweightRecall():
                API.Pause(0.5)
                continue

            mobs = GetAggressiveMobs()
            if len(mobs) > 0 or not CheckTimer('lootWaitTimer'):
                if not wasInCombat:
                    wasInCombat = True
                    if currentWaypointIndex > 0: currentWaypointIndex -= 1
                    API.SysMsg('Combat Engaged! Retrying current waypoint after fight.', 33)
                HandleMageCombat()
            else:
                if wasInCombat:
                    wasInCombat = False
                    API.Pause(2.0)
                if not combatWaitingAtHome:
                    HandleRailWalking()

        elif characterRole in ["Knight", "Archer Tamer", "Combat (Default)"]:
            HandleChivalryHealing()
            HandleHealing()

            if HandleCombatOverweightRecall():
                API.Pause(0.5)
                continue
            
            mobs = GetAggressiveMobs()
            if len(mobs) > 0 or not CheckTimer('lootWaitTimer'):
                if not wasInCombat:
                    wasInCombat = True
                    if currentWaypointIndex > 0: currentWaypointIndex -= 1
                    API.SysMsg('Combat Engaged! Retrying current waypoint after fight.', 33)
                HandleWeaponCombat()
            else:
                if wasInCombat:
                    wasInCombat = False
                    API.Pause(2.0)
                if not combatWaitingAtHome:
                    HandleRailWalking()

        elif characterRole in ["Blacksmith", "Tailor", "Crafter"]:
            # 1. Check Blacksmith & Tailor vendors every 31 mins, craft/fill BODs, and return completed BODs
            HandleBodAutomation()

            # 2. Every 5 mins, smelt raw ore and restock Tinker/Craft tool bags
            if CheckTimer('blacksmithStockTimer'):
                if GetBlacksmithSkill() >= 40.0:
                    SmeltOreFromOreBag()
                    EnsurePickaxeStock()
                    EnsurePenStock()
                    EnsureTongsStock()
                    EnsureSewingKitStock()
                    EnsureFletchingToolStock()
                    EnsureDrawKnifeStock()
                elif GetTailoringSkill() >= 40.0:
                    EnsureSewingKitStock()
                SetTimer('blacksmithStockTimer', blacksmithCheckIntervalSec)

        API.Pause(0.2)

# Start Bot
ToggleBot()