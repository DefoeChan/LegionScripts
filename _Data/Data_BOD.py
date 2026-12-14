# Blacksmithy BOD Items

BLACKSMITH_BOD_ITEMS = {
    # CATEGORY LAYOUT VERIFIED 2026-11-30 (user click-through of tongs menu)
    # and CONFIRMED 2026-12-14 by Dump_Blacksmithing_Gump.py root dump
    # (blacksmithing_gump_dump.txt): left-column category buttons are
    # 1=Ringmail 8=Chainmail 15=Platemail 22=Helmets 29=Shields
    # 36=Bladed 43=Axes 50=Polearms 57=Bashing 64=Dragon Scale Armor.
    # Item buttons step by 7 from 2 (Ringmail row 2/9/16/23 confirmed
    # by the dump's page-1 button list). 21=MAKE LAST (crafts), 28=MARK ITEM.

    # --- Ringmail (btn 1) ---
    "ringmail gloves":    {"itemID": 0x13EB, "catBtn": 1,  "itemBtn": 2,  "res": "ingot", "cost": 10},
    "ringmail leggings":  {"itemID": 0x13F0, "catBtn": 1,  "itemBtn": 9,  "res": "ingot", "cost": 16},
    "ringmail sleeves":   {"itemID": 0x13EE, "catBtn": 1,  "itemBtn": 16, "res": "ingot", "cost": 14},
    "ringmail tunic":     {"itemID": 0x13EC, "catBtn": 1,  "itemBtn": 23, "res": "ingot", "cost": 18},

    # --- Chainmail (btn 8) ---
    "chainmail coif":     {"itemID": 0x13BB, "catBtn": 8,  "itemBtn": 2,  "res": "ingot", "cost": 10},
    "chainmail leggings": {"itemID": 0x13BE, "catBtn": 8,  "itemBtn": 9,  "res": "ingot", "cost": 18},
    "chainmail tunic":    {"itemID": 0x13BF, "catBtn": 8,  "itemBtn": 16, "res": "ingot", "cost": 20},

    # --- Platemail (btn 15) ---
    "platemail arms":     {"itemID": 0x1410, "catBtn": 15,  "itemBtn": 2,  "res": "ingot", "cost": 18},
    "platemail gloves":   {"itemID": 0x1414, "catBtn": 15,  "itemBtn": 9,  "res": "ingot", "cost": 12},
    "platemail gorget":   {"itemID": 0x1413, "catBtn": 15,  "itemBtn": 16, "res": "ingot", "cost": 10},
    "platemail legs":     {"itemID": 0x1411, "catBtn": 15,  "itemBtn": 23, "res": "ingot", "cost": 20},
    "platemail tunic":    {"itemID": 0x1415, "catBtn": 15,  "itemBtn": 30, "res": "ingot", "cost": 25},
    "female plate":       {"itemID": 0x1C04, "catBtn": 15,  "itemBtn": 37, "res": "ingot", "cost": 20},
    "platemail (tunic)":    {"itemID": 0x1415, "catBtn": 15, "itemBtn": 30, "res": "ingot", "cost": 25},  # alias - deed/gump wording
    "platemail (female)":   {"itemID": 0x1C04, "catBtn": 15, "itemBtn": 37, "res": "ingot", "cost": 20},  # alias - deed/gump wording
    "dragon barding deed":  {"itemID": 0,      "catBtn": 15, "itemBtn": 44, "res": "ingot", "cost": 25},  # TODO itemID unknown (diff-craft), cost est.
    "platemail mempo":      {"itemID": 0,      "catBtn": 15, "itemBtn": 51, "res": "ingot", "cost": 15},  # TODO itemID unknown (diff-craft), cost est.
    "platemail do":         {"itemID": 0,      "catBtn": 15, "itemBtn": 58, "res": "ingot", "cost": 18},  # TODO itemID unknown (diff-craft), cost est.
    "platemail hiro sode":  {"itemID": 0,      "catBtn": 15, "itemBtn": 65, "res": "ingot", "cost": 14},  # TODO itemID unknown (diff-craft), cost est.
    "platemail suneate":    {"itemID": 0,      "catBtn": 15, "itemBtn": 72, "res": "ingot", "cost": 12},  # TODO itemID unknown (diff-craft), cost est.
    "platemail haidate":    {"itemID": 0,      "catBtn": 15, "itemBtn": 79, "res": "ingot", "cost": 12},  # TODO itemID unknown (diff-craft), cost est.

    # --- Helmets (btn 22) ---
    "bascinet":           {"itemID": 0x140C, "catBtn": 22,  "itemBtn": 2,  "res": "ingot", "cost": 15},
    "close helmet":       {"itemID": 0x1408, "catBtn": 22,  "itemBtn": 9,  "res": "ingot", "cost": 15},
    "helmet":             {"itemID": 0x140A, "catBtn": 22,  "itemBtn": 16, "res": "ingot", "cost": 15},
    "norse helm":         {"itemID": 0x140E, "catBtn": 22,  "itemBtn": 23, "res": "ingot", "cost": 15},
    "plate helm":         {"itemID": 0x1412, "catBtn": 22,  "itemBtn": 30, "res": "ingot", "cost": 15},
    "chainmail hatsuburi":  {"itemID": 0x2774, "catBtn": 22,  "itemBtn": 37, "res": "ingot", "cost": 15},
    "platemail hatsuburi":  {"itemID": 0x2775, "catBtn": 22,  "itemBtn": 44, "res": "ingot", "cost": 18},
    "heavy platemail jingasa": {"itemID": 0x2777, "catBtn": 22, "itemBtn": 51, "res": "ingot", "cost": 20},
    "light platemail jingasa": {"itemID": 0x2781, "catBtn": 22, "itemBtn": 58, "res": "ingot", "cost": 15},
    "small platemail jingasa": {"itemID": 0x277C, "catBtn": 22, "itemBtn": 65, "res": "ingot", "cost": 12},
    "decorative platemail kabuto": {"itemID": 0x2778, "catBtn": 22, "itemBtn": 72, "res": "ingot", "cost": 20},
    "platemail battle kabuto": {"itemID": 0x277B, "catBtn": 22, "itemBtn": 79, "res": "ingot", "cost": 25},
    "standard platemail kabuto": {"itemID": 0x2779, "catBtn": 22, "itemBtn": 86, "res": "ingot", "cost": 18},
    "circlet":             {"itemID": 0x2B6E, "catBtn": 22,  "itemBtn": 93, "res": "ingot", "cost": 8},
    "royal circlet":       {"itemID": 0x2B6F, "catBtn": 22,  "itemBtn": 100, "res": "ingot", "cost": 12},
    "gemmed circlet":      {"itemID": 0x2B70, "catBtn": 22,  "itemBtn": 107, "res": "ingot", "cost": 15},

    # --- Shields (btn 29) ---
    "buckler":            {"itemID": 0x1B73, "catBtn": 29, "itemBtn": 2,  "res": "ingot", "cost": 10},
    "bronze shield":      {"itemID": 0x1B72, "catBtn": 29, "itemBtn": 9,  "res": "ingot", "cost": 12},
    "heater shield":      {"itemID": 0x1B76, "catBtn": 29, "itemBtn": 16, "res": "ingot", "cost": 18},
    "metal shield":       {"itemID": 0x1B7B, "catBtn": 29, "itemBtn": 23, "res": "ingot", "cost": 14},
    "metal kite shield":  {"itemID": 0x1B74, "catBtn": 29, "itemBtn": 30, "res": "ingot", "cost": 16},
    "tear kite shield":   {"itemID": 0x1B79, "catBtn": 29, "itemBtn": 37, "res": "ingot", "cost": 8},
    "chaos shield":       {"itemID": 0x2476, "catBtn": 29, "itemBtn": 44, "res": "ingot", "cost": 8},
    "order shield":       {"itemID": 0x2477, "catBtn": 29, "itemBtn": 51, "res": "ingot", "cost": 8},

    # --- Bladed (btn 36) ---
    "bone harvester":         {"itemID": 0x1457, "catBtn": 36, "itemBtn": 2,   "res": "ingot", "cost": 8},
    "broadsword":             {"itemID": 0x0F5E, "catBtn": 36, "itemBtn": 9,   "res": "ingot", "cost": 10},
    "crescent blade":         {"itemID": 0x26F1, "catBtn": 36, "itemBtn": 16,  "res": "ingot", "cost": 10},
    "cutlass":                {"itemID": 0x1441, "catBtn": 36, "itemBtn": 23,  "res": "ingot", "cost": 8},
    "dagger":                 {"itemID": 0x0F51, "catBtn": 36, "itemBtn": 30,  "res": "ingot", "cost": 3},
    "katana":                 {"itemID": 0x13FF, "catBtn": 36, "itemBtn": 37,  "res": "ingot", "cost": 8},
    "kryss":                  {"itemID": 0x1401, "catBtn": 36, "itemBtn": 44,  "res": "ingot", "cost": 8},
    "longsword":              {"itemID": 0x0F61, "catBtn": 36, "itemBtn": 51,  "res": "ingot", "cost": 12},
    "scimitar":               {"itemID": 0x13B6, "catBtn": 36, "itemBtn": 58,  "res": "ingot", "cost": 10},
    "viking sword":           {"itemID": 0x13B9, "catBtn": 36, "itemBtn": 65,  "res": "ingot", "cost": 14},
    "no-dachi":               {"itemID": 0x1445, "catBtn": 36, "itemBtn": 72,  "res": "ingot", "cost": 20},
    "wakizashi":              {"itemID": 0x1446, "catBtn": 36, "itemBtn": 79,  "res": "ingot", "cost": 12},
    "lajatang":               {"itemID": 0x1447, "catBtn": 36, "itemBtn": 86,  "res": "ingot", "cost": 15},
    "daisho":                 {"itemID": 0x1448, "catBtn": 36, "itemBtn": 93,  "res": "ingot", "cost": 18},
    "tekagi":                 {"itemID": 0x1449, "catBtn": 36, "itemBtn": 100, "res": "ingot", "cost": 6},
    "shuriken":               {"itemID": 0x144A, "catBtn": 36, "itemBtn": 107, "res": "ingot", "cost": 3},
    "kama":                   {"itemID": 0x144B, "catBtn": 36, "itemBtn": 114, "res": "ingot", "cost": 8},
    "sai":                    {"itemID": 0x144C, "catBtn": 36, "itemBtn": 121, "res": "ingot", "cost": 6},
    "radiant scimitar":       {"itemID": 0x26F2, "catBtn": 36, "itemBtn": 128, "res": "ingot", "cost": 15},
    "war cleaver":            {"itemID": 0x26F3, "catBtn": 36, "itemBtn": 135, "res": "ingot", "cost": 15},
    "elven spellblade":       {"itemID": 0x26F4, "catBtn": 36, "itemBtn": 142, "res": "ingot", "cost": 12},
    "assassin spike":         {"itemID": 0x26F5, "catBtn": 36, "itemBtn": 149, "res": "ingot", "cost": 10},
    "leafblade":              {"itemID": 0x26F6, "catBtn": 36, "itemBtn": 156, "res": "ingot", "cost": 10},
    "rune blade":             {"itemID": 0x26F7, "catBtn": 36, "itemBtn": 163, "res": "ingot", "cost": 12},
    "elven machete":          {"itemID": 0x26F8, "catBtn": 36, "itemBtn": 170, "res": "ingot", "cost": 8},
    "rune carving knife":     {"itemID": 0x26F9, "catBtn": 36, "itemBtn": 177, "res": "ingot", "cost": 5},
    "cold forged blade":      {"itemID": 0x26FA, "catBtn": 36, "itemBtn": 184, "res": "ingot", "cost": 12},
    "overseer sundered blade":{"itemID": 0x26FB, "catBtn": 36, "itemBtn": 191, "res": "ingot", "cost": 14},
    "luminous rune blade":    {"itemID": 0x26F7, "catBtn": 36, "itemBtn": 198, "res": "ingot", "cost": 12},
    "true spellblade":        {"itemID": 0x26F4, "catBtn": 36, "itemBtn": 205, "res": "ingot", "cost": 12},
    "icy spellblade":         {"itemID": 0x26F4, "catBtn": 36, "itemBtn": 212, "res": "ingot", "cost": 12},
    "fiery spellblade":       {"itemID": 0x26F4, "catBtn": 36, "itemBtn": 219, "res": "ingot", "cost": 12},
    "spellblade of defense":  {"itemID": 0x26F4, "catBtn": 36, "itemBtn": 226, "res": "ingot", "cost": 12},
    "true assassin spike":    {"itemID": 0x26F5, "catBtn": 36, "itemBtn": 233, "res": "ingot", "cost": 10},
    "charged assassin spike": {"itemID": 0x26F5, "catBtn": 36, "itemBtn": 240, "res": "ingot", "cost": 10},
    "magekiller assassin spike":{"itemID": 0x26F5, "catBtn": 36, "itemBtn": 247, "res": "ingot", "cost": 10},  # dump-verified
    "wounding assassin spike":{"itemID": 0x26F5, "catBtn": 36, "itemBtn": 254, "res": "ingot", "cost": 10},
    "true leafblade":         {"itemID": 0x26F6, "catBtn": 36, "itemBtn": 261, "res": "ingot", "cost": 10},
    "luckblade":              {"itemID": 0x26F6, "catBtn": 36, "itemBtn": 268, "res": "ingot", "cost": 10},
    "magekiller leafblade":   {"itemID": 0x26F6, "catBtn": 36, "itemBtn": 275, "res": "ingot", "cost": 10},
    "leafblade of ease":      {"itemID": 0x26F6, "catBtn": 36, "itemBtn": 282, "res": "ingot", "cost": 10},
    "knight's war cleaver":   {"itemID": 0x26F3, "catBtn": 36, "itemBtn": 289, "res": "ingot", "cost": 15},
    "butcher's war cleaver":  {"itemID": 0x26F3, "catBtn": 36, "itemBtn": 296, "res": "ingot", "cost": 15},
    "serrated's war cleaver": {"itemID": 0x26F3, "catBtn": 36, "itemBtn": 303, "res": "ingot", "cost": 15},
    "serrated war cleaver": {"itemID": 0x26F3, "catBtn": 36, "itemBtn": 303, "res": "ingot", "cost": 15},  # alias - no apostrophe
    "true war cleaver":       {"itemID": 0x26F3, "catBtn": 36, "itemBtn": 310, "res": "ingot", "cost": 15},
    "adventurer's machete":   {"itemID": 0x26F8, "catBtn": 36, "itemBtn": 317, "res": "ingot", "cost": 8},
    "orcish machete":         {"itemID": 0x26F8, "catBtn": 36, "itemBtn": 324, "res": "ingot", "cost": 8},
    "machete of defense":     {"itemID": 0x26F8, "catBtn": 36, "itemBtn": 331, "res": "ingot", "cost": 8},
    "diseased machete":       {"itemID": 0x26F8, "catBtn": 36, "itemBtn": 338, "res": "ingot", "cost": 8},
    "runesabre":              {"itemID": 0x26FC, "catBtn": 36, "itemBtn": 345, "res": "ingot", "cost": 12},
    "mage's rune blade":      {"itemID": 0x26F7, "catBtn": 36, "itemBtn": 352, "res": "ingot", "cost": 12},
    "rune blade of knowledge":{"itemID": 0x26F7, "catBtn": 36, "itemBtn": 359, "res": "ingot", "cost": 12},
    "corrupted rune blade":   {"itemID": 0x26F7, "catBtn": 36, "itemBtn": 366, "res": "ingot", "cost": 12},
    "true radiant scimitar":  {"itemID": 0x26F2, "catBtn": 36, "itemBtn": 373, "res": "ingot", "cost": 15},
    "darkglow scimitar":      {"itemID": 0x26F2, "catBtn": 36, "itemBtn": 380, "res": "ingot", "cost": 15},
    "icy scimitar":           {"itemID": 0x26F2, "catBtn": 36, "itemBtn": 387, "res": "ingot", "cost": 15},
    "twinkling scimitar":     {"itemID": 0x26F2, "catBtn": 36, "itemBtn": 394, "res": "ingot", "cost": 15},
    "bone machete":           {"itemID": 0x26FD, "catBtn": 36, "itemBtn": 401, "res": "ingot", "cost": 8},

    # --- Axes (btn 43) ---
    "axe":                {"itemID": 0x0F49, "catBtn": 43, "itemBtn": 2,  "res": "ingot", "cost": 14},
    "battle axe":         {"itemID": 0x0F47, "catBtn": 43, "itemBtn": 9,  "res": "ingot", "cost": 14},
    "double axe":         {"itemID": 0x0F4B, "catBtn": 43, "itemBtn": 16, "res": "ingot", "cost": 12},
    "executioner's axe":  {"itemID": 0x0F45, "catBtn": 43, "itemBtn": 23, "res": "ingot", "cost": 14},
    "large battle axe":   {"itemID": 0x13FB, "catBtn": 43, "itemBtn": 30, "res": "ingot", "cost": 12},
    "two handed axe":     {"itemID": 0x1443, "catBtn": 43, "itemBtn": 37, "res": "ingot", "cost": 16},
    "war axe":            {"itemID": 0x13B0, "catBtn": 43, "itemBtn": 44, "res": "ingot", "cost": 16},
    "ornate axe":           {"itemID": 0,      "catBtn": 43, "itemBtn": 51, "res": "ingot", "cost": 18},  # TODO itemID unknown (diff-craft), cost est.
    "guardian axe":         {"itemID": 0,      "catBtn": 43, "itemBtn": 58, "res": "ingot", "cost": 18},  # TODO itemID unknown (diff-craft), cost est.
    "singing axe":          {"itemID": 0,      "catBtn": 43, "itemBtn": 65, "res": "ingot", "cost": 18},  # TODO itemID unknown (diff-craft), cost est.
    "thundering axe":       {"itemID": 0,      "catBtn": 43, "itemBtn": 72, "res": "ingot", "cost": 18},  # TODO itemID unknown (diff-craft), cost est.
    "heavy ornate axe":     {"itemID": 0,      "catBtn": 43, "itemBtn": 79, "res": "ingot", "cost": 18},  # TODO itemID unknown (diff-craft), cost est.

    # --- Polearms (btn 50) ---
    "bardiche":              {"itemID": 0x0F4D, "catBtn": 50, "itemBtn": 2, "res": "ingot", "cost": 18},
    "bladed staff":          {"itemID": 0x26BD, "catBtn": 50, "itemBtn": 9, "res": "ingot", "cost": 9},
    "double bladed staff":   {"itemID": 0x26BF, "catBtn": 50, "itemBtn": 16, "res": "ingot", "cost": 18},
    "halberd":               {"itemID": 0x143E, "catBtn": 50, "itemBtn": 23, "res": "ingot", "cost": 20},
    "lance":                 {"itemID": 0x26C0, "catBtn": 50, "itemBtn": 30, "res": "ingot", "cost": 12},
    "pike":                  {"itemID": 0x26BE, "catBtn": 50, "itemBtn": 37, "res": "ingot", "cost": 15},
    "short spear":           {"itemID": 0x1403, "catBtn": 50, "itemBtn": 44, "res": "ingot", "cost": 6},
    "scythe":                {"itemID": 0x26BA, "catBtn": 50, "itemBtn": 51, "res": "ingot", "cost": 9},
    "spear":                 {"itemID": 0x0F62, "catBtn": 50, "itemBtn": 58, "res": "ingot", "cost": 12},
    "war fork":              {"itemID": 0x1405, "catBtn": 50, "itemBtn": 65, "res": "ingot", "cost": 12},

    # --- Bashing (btn 57) --- VERIFIED via user recording 2026-11-30
    "hammer pick":          {"itemID": 0x143D, "catBtn": 57, "itemBtn": 2,  "res": "ingot", "cost": 16},
    "mace":                 {"itemID": 0x0F5C, "catBtn": 57, "itemBtn": 9,  "res": "ingot", "cost": 6},
    "maul":                 {"itemID": 0x143B, "catBtn": 57, "itemBtn": 16, "res": "ingot", "cost": 10},
    "scepter":              {"itemID": 0x26C5, "catBtn": 57, "itemBtn": 23, "res": "ingot", "cost": 8},
    "war mace":             {"itemID": 0x1407, "catBtn": 57, "itemBtn": 30, "res": "ingot", "cost": 14},
    "war hammer":           {"itemID": 0x1439, "catBtn": 57, "itemBtn": 37, "res": "ingot", "cost": 16},
    "tessen":               {"itemID": 0x2772, "catBtn": 57, "itemBtn": 44, "res": "ingot", "cost": 8},
    "diamond mace":         {"itemID": 0x26C6, "catBtn": 57, "itemBtn": 51, "res": "ingot", "cost": 12},
    "shard thrasher":       {"itemID": 0x26C7, "catBtn": 57, "itemBtn": 58, "res": "ingot", "cost": 14},
    "ruby mace":            {"itemID": 0x26C8, "catBtn": 57, "itemBtn": 65, "res": "ingot", "cost": 12},
    "emerald mace":         {"itemID": 0x26C9, "catBtn": 57, "itemBtn": 72, "res": "ingot", "cost": 12},
    "sapphire mace":        {"itemID": 0x26CA, "catBtn": 57, "itemBtn": 79, "res": "ingot", "cost": 12},
    "silver-etched mace":   {"itemID": 0x26CB, "catBtn": 57, "itemBtn": 86, "res": "ingot", "cost": 14},

    # --- Dragon Scale Armor (btn 64) ---
    "dragon gloves":      {"itemID": 0x140B, "catBtn": 64, "itemBtn": 2,  "res": "scale", "cost": 16},
    "dragon helm":        {"itemID": 0x140D, "catBtn": 64, "itemBtn": 9,  "res": "scale", "cost": 20},
    "dragon leggings":    {"itemID": 0x140F, "catBtn": 64, "itemBtn": 16, "res": "scale", "cost": 28},
    "dragon sleeves":     {"itemID": 0x1409, "catBtn": 64, "itemBtn": 23, "res": "scale", "cost": 24},
    "dragon breastplate": {"itemID": 0x140E, "catBtn": 64, "itemBtn": 30, "res": "scale", "cost": 36},
}

# Tailoring BOD Items
# Category buttons VERIFIED live via Dump_Tailoring_Gump.py (2026-12-13):
#   btn 1 = Hats, btn 8 = Shirts (default view on open), btn 15 = Pants,
#   btn 22 = Miscellaneous, btn 29 = Footwear, btn 36 = Leather Armor,
#   btn 43 = Studded Armor, btn 50 = Female Armor, btn 57 = Bone Armor
# Item button layout per category page: page1 = 2,9,16,...,65 / page2 = 72,79,...,135 / page3 = 142,...
# itemID 0 = product graphic unknown; Training.py reclaims such products by
# diffing all backpack item serials before/after the craft (ItemsInContainer).
TAILOR_BOD_ITEMS = {
    # ---- Hats (btn 1) ----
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
    "kasa":                 {"itemID": 0,      "catBtn": 1,  "itemBtn": 100, "res": "cloth",  "cost": 10},  # wiki 65-72 tier
    # ---- Shirts (btn 8) ----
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
    "fur cape":             {"itemID": 0,      "catBtn": 8,  "itemBtn": 72, "res": "cloth",   "cost": 13},  # wiki 35-41.4 tier (shirts page 2, 1st)
    # ---- Pants (btn 15) ----
    "short pants":          {"itemID": 0x152E, "catBtn": 15, "itemBtn": 2,  "res": "cloth",   "cost": 6},
    "long pants":           {"itemID": 0x1539, "catBtn": 15, "itemBtn": 9,  "res": "cloth",   "cost": 8},
    "kilt":                 {"itemID": 0x1537, "catBtn": 15, "itemBtn": 16, "res": "cloth",   "cost": 8},
    "skirt":                {"itemID": 0x1516, "catBtn": 15, "itemBtn": 23, "res": "cloth",   "cost": 10},
    # ---- Miscellaneous (btn 22) ----
    "body sash":            {"itemID": 0x1541, "catBtn": 22, "itemBtn": 2,  "res": "cloth",   "cost": 4},
    "half apron":           {"itemID": 0x153B, "catBtn": 22, "itemBtn": 9,  "res": "cloth",   "cost": 6},
    "full apron":           {"itemID": 0x153D, "catBtn": 22, "itemBtn": 16, "res": "cloth",   "cost": 10},
    "oil cloth":            {"itemID": 0,      "catBtn": 22, "itemBtn": 72, "res": "cloth",   "cost": 1},   # wiki 78-99.6 tier (misc page 2, 1st)
    # ---- Footwear (btn 29) ---- page1: elven boots(2), fur boots(9), ninja tabi(16), waraji and tabi(23), sandals(30), shoes(37), boots(44), thigh boots(51)
    "fur boots":            {"itemID": 0,      "catBtn": 29, "itemBtn": 9,  "res": "cloth",   "cost": 12},  # wiki 50-54 tier
    "ninja tabi":           {"itemID": 0,      "catBtn": 29, "itemBtn": 16, "res": "cloth",   "cost": 10},  # wiki 72-78 tier
    "sandals":              {"itemID": 0x170D, "catBtn": 29, "itemBtn": 30, "res": "leather", "cost": 4},
    "shoes":                {"itemID": 0x170F, "catBtn": 29, "itemBtn": 37, "res": "leather", "cost": 6},
    "boots":                {"itemID": 0x170B, "catBtn": 29, "itemBtn": 44, "res": "leather", "cost": 8},
    "thigh boots":          {"itemID": 0x1711, "catBtn": 29, "itemBtn": 51, "res": "leather", "cost": 10},
    # ---- Leather Armor (btn 36) ---- page1 starts with 3 ritual items (Spell Woven Britches 2, Song Woven Mantle 9, Stitcher's Mittens 16)
    "leather gorget":       {"itemID": 0x13C7, "catBtn": 36, "itemBtn": 23, "res": "leather", "cost": 4},
    "leather cap":          {"itemID": 0x1DB9, "catBtn": 36, "itemBtn": 30, "res": "leather", "cost": 2},
    "leather gloves":       {"itemID": 0x13C6, "catBtn": 36, "itemBtn": 37, "res": "leather", "cost": 3},
    "leather sleeves":      {"itemID": 0x13CD, "catBtn": 36, "itemBtn": 44, "res": "leather", "cost": 8},
    "leather leggings":     {"itemID": 0x13CB, "catBtn": 36, "itemBtn": 51, "res": "leather", "cost": 10},
    "leather tunic":        {"itemID": 0x13CC, "catBtn": 36, "itemBtn": 58, "res": "leather", "cost": 12},
    # ---- Studded Armor (btn 43) ---- page1: gorget(2), gloves(9), sleeves(16), leggings(23), tunic(30), mempo(37), do(44), hiro sode(51), suneate(58), haidate(65)
    "studded gorget":       {"itemID": 0x13D6, "catBtn": 43, "itemBtn": 2,  "res": "leather", "cost": 6},
    "studded gloves":       {"itemID": 0x13D5, "catBtn": 43, "itemBtn": 9,  "res": "leather", "cost": 8},
    "studded sleeves":      {"itemID": 0x13DC, "catBtn": 43, "itemBtn": 16, "res": "leather", "cost": 10},
    "studded leggings":     {"itemID": 0x13DA, "catBtn": 43, "itemBtn": 23, "res": "leather", "cost": 12},
    "studded do":           {"itemID": 0,      "catBtn": 43, "itemBtn": 44, "res": "leather", "cost": 14},  # wiki 110-120 tier
    "studded hiro sode":    {"itemID": 0,      "catBtn": 43, "itemBtn": 51, "res": "leather", "cost": 8},   # wiki 99.6-106 tier
}
