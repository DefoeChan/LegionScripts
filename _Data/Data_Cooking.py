# Cooking crafting-gump button map
# SOURCE: cooking_gump_dump.txt (Dump_Cooking_Gump.py run 2026-12-14),
# labels resolved against C:\Games\The Crossroads\UO\Cliloc.enu.
# Gump 0x38920ABD (Data_Items.craftingGumpID) - same crafting gump as
# carpentry/blacksmithing/tailoring/fletching, opened via the Skillet
# (Data_Items.SKILLET_ID 0x097F). The gump ONLY opens when the
# character carries BOTH the skillet and some food.

# Title shown on the gump: "COOKING MENU"

# Root (page 0) buttons - constant across categories:
COOKING_ROOT_BUTTONS = {
    0:  'EXIT',
    21: 'MAKE LAST',          # cooks the last item - never click blindly
    42: 'REPAIR ITEM',        # (crafting-gump standard; verify on dump)
    49: 'MARK ITEM',
    63: 'ENHANCE ITEM',
}

# Category rail (left column, x=15, y step 20 from y=60):
COOKING_CATEGORIES = {
    28: 'LAST TEN',           # dynamic - recently cooked items, not dumped
    1:  'Ingredients',
    8:  'Preparations',
    15: 'Baking',
    22: 'Barbecue',           # NOTE: a CATEGORY here (Training.py's
                              # COOK_GUMP_SELECT_BTN=22 is the same id
                              # reused as rib-select inside the item view)
    29: 'Enchanted',
    36: 'Chocolatiering',
}

# Items per category: TO BE FILLED from the category-view dump
# (re-run of Dump_Cooking_Gump.py e2ef28a). Layout on the other craft
# gumps: item buttons step by 7 from 2 per page, MARK button = item+1,
# NEXT/PREV PAGE are button 0 with a page arg - cooking expected to match.
COOKING_ITEMS = {
    # category_name: {button_id: item_name, ...}
}

COOKING_BY_NAME = {}  # filled below once COOKING_ITEMS is populated
for _cat, _items in COOKING_ITEMS.items():
    for _btn, _name in _items.items():
        COOKING_BY_NAME[_name.lower()] = {'category': _cat, 'button': _btn}
