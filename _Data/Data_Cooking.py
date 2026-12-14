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

# Items per category - resolved from the 01:44 dump (all 54 labels
# resolved against Cliloc.enu). Item buttons step by 7 from 2 per page;
# MARK button sits at x=480 (item_btn + 1); NEXT/PREV PAGE are button 0
# with a page arg. Multi-page categories: page 2 buttons = page 1 + 70.
COOKING_ITEMS = {
    'Ingredients': {          # category btn 1 - single page
        2:  'sack of flour',
        9:  'dough',
        16: 'sweet dough',
        23: 'cake mix',
        30: 'cookie mix',
        37: 'cocoa butter',
        44: 'cocoa liquor',
    },
    'Preparations': {         # category btn 8 - 2 pages (16 items)
        2:  'unbaked quiche',
        9:  'unbaked meat pie',
        16: 'uncooked sausage pizza',
        23: 'uncooked cheese pizza',
        30: 'unbaked fruit pie',
        37: 'unbaked peach cobbler',
        44: 'unbaked apple pie',
        51: 'unbaked pumpkin pie',
        58: 'Green Tea',
        65: 'wasabi clumps',
        # page 2:
        72: 'sushi rolls',
        79: 'sushi platter',
        86: 'savage kin paint',
        93: 'egg bomb',
        100: 'parrot wafer',
        107: 'wood pulp',
    },
    'Baking': {               # category btn 15 - 2 pages (18 items)
        2:  'bread loaf',
        9:  'pan of cookies',
        16: 'cake',
        23: 'muffins',
        30: 'baked quiche',
        37: 'baked meat pie',
        44: 'sausage pizza',
        51: 'cheese pizza',
        58: 'baked fruit pie',
        65: 'baked peach cobbler',
        # page 2:
        72: 'baked apple pie',
        79: 'baked pumpkin pie',
        86: 'miso soup',
        93: 'white miso soup',
        100: 'red miso soup',
        107: 'awase miso soup',
        114: 'gingerbread cookie',
        121: 'three tiered cake',
    },
    'Barbecue': {             # category btn 22 - single page
        2:  'cooked bird',
        9:  'chicken leg',
        16: 'fish steak',
        23: 'fried eggs',
        30: 'leg of lamb',
        37: 'cut of ribs',
    },
    'Enchanted': {            # category btn 29 - single page
        2:  'food decoration tool',
        9:  'enchanted apple',
        16: 'grapes of wrath',
        23: 'fruit bowl',
    },
    'Chocolatiering': {       # category btn 36 - single page
        2:  'dark chocolate',
        9:  'milk chocolate',
        16: 'white chocolate',
    },
    # 'LAST TEN' (btn 28): dynamic recent-items list, no static buttons.
}

# Pages per category (1 = single page; >1 means NEXT PAGE button 0 is
# needed to reach buttons 70+). NEXT PAGE: button 0 at (370,260),
# PREV PAGE: button 0 at (220,260), both carry the target page in the
# button's page-arg field.
COOKING_PAGES = {
    'Ingredients':   1,
    'Preparations':  2,
    'Baking':        2,
    'Barbecue':      1,
    'Enchanted':     1,
    'Chocolatiering': 1,
}

# cliloc label IDs for verification/debugging (item label = cliloc at
# button x+35, y+3):
COOKING_LABEL_CLILOC = {
    'Ingredients':   {2: 1024153, 9: 1024157, 16: 1041340, 23: 1041002,
                      30: 1024159, 37: 1079998, 44: 1079999},
    'Preparations':  {2: 1041339, 9: 1041338, 16: 1041337, 23: 1041341,
                      30: 1041334, 37: 1041335, 44: 1041336, 51: 1041342,
                      58: 1030316, 65: 1029451, 72: 1030303, 79: 1030305,
                      86: 1040000, 93: 1030249, 100: 1032246, 107: 1113136},
    'Baking':        {2: 1024156, 9: 1025643, 16: 1022537, 23: 1022539,
                      30: 1041345, 37: 1041347, 44: 1044517, 51: 1044516,
                      58: 1041346, 65: 1041344, 72: 1041343, 79: 1041348,
                      86: 1030317, 93: 1030318, 100: 1030319, 107: 1030320,
                      114: 1077414, 121: 1154465},
    'Barbecue':      {2: 1022487, 9: 1025640, 16: 1022427, 23: 1022486,
                      30: 1025642, 37: 1022546},
    'Enchanted':     {2: 1072951, 9: 1072952, 16: 1072953, 23: 1072950},
    'Chocolatiering': {2: 1079994, 9: 1079995, 16: 1079996},
}

COOKING_BY_NAME = {}  # filled below once COOKING_ITEMS is populated
for _cat, _items in COOKING_ITEMS.items():
    for _btn, _name in _items.items():
        COOKING_BY_NAME[_name.lower()] = {'category': _cat, 'button': _btn}
