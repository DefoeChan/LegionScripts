# Item and Serial Data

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
scissorsItemIDs = [0x0F9E, 0x0F9F]   # all known scissors graphics (your pack has 0x0F9F)

dropChestSerial = 0x4039D1EA
goldBagSerial = 0x40DB91BB           # Dedicated bag for unloading gold coins (0x0EED) — Bleu Castle home
oreBagSerial = 0x4039D1EA            # Container/bag where Miner drops raw ore (update if separate from dropChestSerial)
forgeSerial = 0x00000000             # Set specific Forge serial, or leave 0x00000000 to auto-detect nearby forge
pickaxeSupplyBagSerial = 0x400DA706
penSupplyBagSerial = 0x40A9FA04      # Dedicated bag for crafted Scribe's Pens
smithHammerBagSerial = 0x40961EE5    # Dedicated bag for crafted Tongs / Blacksmithy tools
sewingKitBagSerial = 0x40961EE6      # Dedicated bag (graphic 0x0E76) that stores Sewing Kits
fletchingToolBagSerial = 0x409F795C  # Dedicated bag for crafted Fletcher's Tools
carpentryToolBagSerial = 0x409F7963  # Dedicated bag for crafted Draw Knives / Carpentry tools
tinkerToolBagSerial = 0x400F9444
CRAFTING_RESOURCES_BAG = 0x400DA707  # Crafting resources bag where ingots, cloth, leather, and rare mining gems are stored
LEATHER_BAG = 0x40DD88CF             # Dedicated Leather Bag (in backpack) - cut leather is offloaded here when home
CUT_LEATHER_ID = 0x1081              # The single "cut leather" graphic from cutting hides (all hues); only this goes to LEATHER_BAG
FRIDGE_BAG = 0x40B633E8
EARS_BAG = 0x400F9445              # Severed Human Ears (12592 / 12591) - AutoLoot unload
DRAGON_SCALES_BAG = 0x40DB91B9     # Dragon Scales (9908) - AutoLoot unload
TREASURE_MAP_BAG = 0x40DD88C3      # Treasure Maps (5356) + wildcard good gear - AutoLoot unload
GOOD_GEAR_BAG = 0x40DD88C3         # Wildcard regex gear (LRC/LMC/SDI/slayers/...) - AutoLoot unload
REPAIR_BAG_SERIAL = 0x40E09C76    # Worn equipment (durability < 10) is dropped here for repair
REFURBISHED_BAG_SERIAL = 0x40E09C6D  # Repaired items land here; the owner re-equips from it              # Fridge (home) - meat & apples are offloaded here when home
SKILLET_BAG = 0x40B633EF             # Dedicated Skillet Bag - stocked by the Blacksmith via Tinkering
MEAT_ID = 0x09F1                     # Cut of Raw Ribs (pet food + cooking ingredient)
COOKED_RIBS_ID = 0x09F2              # Cooked Cut of Ribs (cooking result -> back to fridge)
SKILLET_ID = 0x097F                  # Skillet (holds the raw rib while cooking on the hearth)
APPLE_ID = 0x09D0                    # Apple (pet food)
REWARD_TOKEN_ID = 0x4BC6             # Reward token - announce "Reward token available" in guild channel when found in backpack
ingotBagSerial = CRAFTING_RESOURCES_BAG
ingotItemID = 0x1BF2
ingotColor = 0x0000
tinkerToolItemID = 0x1EB8

# Vendor and BOD Serials
blacksmithVendorSerial = 0x00000000
tailorVendorSerial = 0x00000000
trashBarrelSerial = 0x00000000
bodBookSerial = 0x00000000
BOD_VENDOR_CONTEXT_INDEX = 1

# Gump and Button IDs
craftingGumpID = 0x38920ABD
tinkeringGumpID = 0x38920ABD
tinkerToolGumpButton = 23
drawKnifeGumpButton = 37
sewingKitGumpButton = 44
tongsCategoryButton = 8        # "Tools" category on main Tinkering menu
tongsGumpButton = 86           # Tongs within Tools sub-menu
skilletGumpButton = 128        # Skillet within Tools sub-menu (verified via tinkering gump dump 2026-12-13)
pickaxeGumpButton = 114
fletchingToolGumpButton = 142
scribePenGumpButton = 156

# Blacksmithy menu (0x38920ABD) action buttons - verified by user recording 2026-11-30.
# The gump is a grid stepping by 7: column A (id % 7 == 0) = actions, column B (id % 7 == 1) = categories.
CRAFT_GUMP_EXIT_BUTTON = 0            # Exit
CRAFT_MATERIAL_MENU_BUTTON = 7        # Choose material (metal)
CRAFT_SMELT_ITEM_BUTTON = 14          # Smelt Item (tongs -> target ore stack; no forge required)
CRAFT_MAKE_LAST_BUTTON = 21           # Make Last
CRAFT_REPAIR_ITEM_BUTTON = 42         # Repair Item
CRAFT_SCALE_MATERIAL_MENU_BUTTON = 56 # Choose material (scale)
CRAFT_ENHANCE_ITEM_BUTTON = 63        # Enhance Item
# Category buttons (id % 7 == 1): 1=Ringmail 8=Chainmail 15=Platemail 22=Helmets 29=Shields
# 36=Bladed 43=Axes 50=Polearms 57=Bashing 64=Dragon Scale Armor (see Data_BOD.py)

# BOD Graphic & Gump IDs
bodItemID = 0x2258
bodBookItemID = 0x2259
trashBarrelGraphicID = 0x0E77
SMALL_BOD_GUMP_IDS = (0x54F555DF, 0x9BADE6EA, 0x5AFBD742)  # + 0x5AFBD742 observed on a small blacksmith BOD deed (recording 2026-11-30)
LARGE_BOD_GUMP_IDS = (0x29591502, 0xBE0DAD1E, 0xA125B54A)  # + 0xA125B54A observed on a large BOD deed (recording 2026-11-30)
BOD_OFFER_GUMP_IDS = (0x9BADE6EA, 0xBE0DAD1E)

# Tailoring/Crafting Item IDs
clothItemIDs = [0x1766, 0x1767, 0x1765, 0x1768]
boltOfClothItemIDs = [0x0F95, 0x0F96, 0x0F97, 0x0F98, 0x0F99, 0x0F9A, 0x0F9B, 0x0F9C]
leatherItemIDs = [0x1081, 0x1067]
hideItemIDs = [0x1078, 0x1079]

# Facets
FACETS = {
    0: "Felucca",
    1: "Trammel",
    2: "Ilshenar",
    3: "Malas",
    4: "Tokuno",
    5: "TerMur"
}

# === Combat / Weapon Data (Knight, Archer Tamer) ===
arrowItemID = 0x0F3F
boltItemID = 0x1BFB
bowIDs = [0x13B2, 0x26C2]
crossbowIDs = [0x0F4F, 0x13FD, 0x26C3]
shieldIDs = [0x1B72, 0x1B73, 0x1B74, 0x1B76, 0x1B7B, 0x1B7A, 0x1B78, 0x1B79, 0x1B71, 0x1B75]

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


# === LUMBERJACKING (WOOD CUTTING) ===
# A stack of wood ("A piece of wood") -- the item lumberjacking produces.
woodItemID = 0x14F7

# Axe used for chopping. Default is a Battle Axe; if your character carries a
# different axe graphic, change this (the role logs what it finds on start).
axeItemID = 0x0F95

# Home supply bag that holds spare axes (restocked when the backpack runs low).
# Set to your bag's serial, or 0x00000000 to disable axe restocking.
axeSupplyBagSerial = 0x00000000

# Static tree graphics that can be chopped for wood. Extend this set as you meet
# other choppable trees -- the role logs any vegetation graphic it sees but does
# not recognise so you can add the missing ones here.
TREE_GRAPHICS = {
    0x00DC,   # Oak Tree
    0x00DD,   # Pine Tree
    0x01DE,   # Palm Tree
}
