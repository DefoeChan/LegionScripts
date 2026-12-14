# Fletching crafting-gump button map
# SOURCE: fletching_gump_dump.txt (Dump_Fletching_Gump.py run 2026-12-14),
# label text IDs resolved against C:\Games\The Crossroads\UO\Cliloc.enu
# (60,442 entries parsed; every label cross-validated against the
# GetGumpContents token stream in the dump).
# Gump 0x38920ABD (Data_Items.craftingGumpID) - same crafting gump as
# carpentry/blacksmithing/tailoring, opened via the Fletcher's Tool
# (Data_Items.fletchingToolItemID 0x1022).

# Title shown on the gump: "BOWCRAFT AND FLETCHING MENU"

# Root (page 0) buttons - constant across categories:
FLETCHING_ROOT_BUTTONS = {
    0:  'EXIT',
    21: 'MAKE LAST',          # crafts the last item - never click blindly
    49: 'MARK ITEM',
    42: 'REPAIR ITEM',
    63: 'ENHANCE ITEM',
    7:  'WOOD (n)',           # dynamic wood selector, label "WOOD (~1_AMT~)"
    28: 'LAST TEN',           # category: last 10 crafted items (dynamic)
}

# Category buttons (left column):
FLETCHING_CATEGORIES = {28: 'LAST TEN', 1: 'Materials', 8: 'Ammunition', 15: 'Weapons'}

# {category_btn: [(item_btn, "name"), ...]}
# Item buttons step by 7 from 2 within each category; the MARK ITEM
# button for an item is item_btn + 1 (never click blindly).
FLETCHING_ITEMS = {
    1: [  # Materials
        (2, 'kindling'),
        (9, 'shaft'),
    ],
    8: [  # Ammunition
        (2, 'arrow'),
        (9, 'crossbow bolt'),
        (16, 'fukiya dart'),
    ],
    15: [  # Weapons (pages 1-3)
        # page 1
        (2, 'bow'),
        (9, 'crossbow'),
        (16, 'heavy crossbow'),
        (23, 'composite bow'),
        (30, 'repeating crossbow'),
        (37, 'yumi'),
        (44, 'elven composite longbow'),
        (51, 'magical shortbow'),
        (58, 'Blight Gripped Longbow'),
        (65, 'Faerie Fire'),
        # page 2
        (72, "Silvani's Feywood Bow"),
        (79, 'Mischief Maker'),
        (86, 'The Night Reaper'),
        (93, 'barbed longbow'),
        (100, 'slayer longbow'),
        (107, 'frozen longbow'),
        (114, 'longbow of might'),
        (121, "ranger's shortbow"),
        (128, 'lightweight shortbow'),
        (135, 'mystical shortbow'),
        # page 3
        (142, "assassin's shortbow"),
    ],
}

# Page navigation buttons inside a category (Weapons, category 15):
#   NEXT PAGE = button 0 with page arg (e.g. "button 370 260 4005 4007 0 2 0")
#   PREV PAGE = button 0 with page arg
# Pages hold up to 10 item rows; rows step +7 (item), +1 (mark).

# {lowercase_name: {"catBtn": c, "itemBtn": b}} for quick lookups
FLETCHING_BY_NAME = {}
for _c, _items in FLETCHING_ITEMS.items():
    for _b, _n in _items:
        FLETCHING_BY_NAME[_n.lower()] = {"catBtn": _c, "itemBtn": _b}
