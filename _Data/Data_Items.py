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
