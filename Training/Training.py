import os
import sys

# This script lives in LegionScripts/Training/ but its imports (API, _Data.*)
# live in the LegionScripts root. Make sure the root is importable no matter
# where the client launches the script from.
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

import API
import time

from _Data.Data_BOD import TAILOR_BOD_ITEMS
from _Data.Data_Items import SewingKitBag, FridgeBag, CUT_LEATHER_ID, bandageItemID
from _Data.Data_Materials import LEATHER_ITEMS

# ==========================================
# Configuration
# ==========================================

# Stage 1 (Resist Locked/Down): Pure fast Magery tiers
NORMAL_MAGERY_TIERS = [
    (34.3,  "Cure",         6),
    (62.8,  "Greater Heal", 11),
    (91.5,  "Invisibility", 20),
    (120.0, "Mana Vampire", 40)
]

# Stage 1 (Resist Up): Mixes in Clumsy/Curse early, keeps Invisibility for fast Magery 62.8-91.5
MIXED_MAGERY_TIERS = [
    (34.3,  "Clumsy",       4),
    (62.8,  "Curse",        11),
    (91.5,  "Invisibility", 20),
    (120.0, "Mana Vampire", 40)
]

# Stage 3: Necromancy tiers: (MaxSkill, SpellName, ManaCost, NeedsTarget)
NECRO_SPELL_TIERS = [
    (50.0,  "Pain Spike",       5,  True),
    (70.0,  "Horrific Beast",   11, False),
    (90.0,  "Wither",           23, False),
    (100.0, "Lich Form",        23, False),
    (120.0, "Vampiric Embrace", 23, False)
]

# Stage 5: Final Resisting Spells cleanup tiers (based on current Magery skill)
RESIST_CLEANUP_TIERS = [
    (34.3,  "Clumsy",       4),
    (62.8,  "Curse",        11),
    (80.0,  "Mana Drain",   11),
    (120.0, "Mana Vampire", 40)
]

# Standard & Variant UO Instrument Graphics (0x0E9D Tambourine first)
INSTRUMENT_GRAPHICS = [
    0x0E9D,  # Tambourine
    0x0E9E,  # Tambourine (tassel)
    0x0E9F,  # Tambourine (alt)
    0x0E9C,  # Drum
    0x0EB1,  # Standing Harp
    0x0EB2,  # Lap Harp
    0x0EB3,  # Lute
    0x0EB4,  # Lute (alt)
    0x0EB5,  # Koto
    0x2805,  # Bamboo Flute
]

# Hardcoded Inscription Container Serials
InscriptionResourcesBag = 0x400DA707  # Bag with Blank Scrolls + Reagents
InscriptionPenBag = 0x400F9449        # Bag with Scribe's Pens
InscriptionFinishedBag = 0x400F9445   # Bag for crafted Recall & Gate Travel scrolls

# Inscription Item Graphics & ModernUO Gump Button IDs
SCRIBE_PEN_GRAPHIC = 0x0FBF
BLANK_SCROLL_GRAPHIC = 0x0EF3
RECALL_SCROLL_GRAPHIC = 0x1F4C
GATE_SCROLL_GRAPHIC = 0x1F60

REAG_BLACK_PEARL = 0x0F7A
REAG_BLOODMOSS = 0x0F7B
REAG_MANDRAKE_ROOT = 0x0F86
REAG_SULFUROUS_ASH = 0x0F8C

INSCRIPTION_GUMP_ID = 0x38920ABD  # Standard RunUO/ModernUO CraftGump ID (falls back to any open gump)
# Standard RunUO/ModernUO CraftGump button IDs:
# Category 4 (Fourth Circle) = 22, Recall (index 7) = 51
# Category 7 (Seventh Circle) = 43, Gate Travel (index 3) = 23
RECALL_GUMP_BUTTONS = (22, 51)
GATE_GUMP_BUTTONS = (43, 23)
INSCRIPTION_GATE_SWITCH_SKILL = 67.0

INSCRIPTION_BATCH_SIZE = 10    # Number of scrolls/reagents to pull per restock cycle
INSCRIPTION_CRAFT_DELAY = 1.6  # Seconds to wait for scroll craft animation

MANA_RESUME_PERCENT = 0.90        # Resume training casts at 90% mana
HEAL_THRESHOLD_PERCENT = 0.70     # Heal self or guildmates below 70% HP
HEAL_RANGE = 10                   # Max tile range for guildmate healing & targeting
# Stage: Animal Lore (fast recorded loop - use skill, brief pause, target nearest animal)
ANIMAL_LORE_RANGE = 10                    # Max tile range to find an animal to lore
ANIMAL_LORE_TARGET_WAIT = 0.6             # Seconds between UseSkill and Target (recorded working value)
ANIMAL_LORE_BODY_IDS = {                  # Animal mobile graphics (rename-proof; incl. 0x00F3 Lesser Hiryu)
    0x00F3, 0x00D9, 0x00C9, 0x00C8, 0x00E2, 0x00E4, 0x00CC, 0x00DC, 0x00D6, 0x00E1, 0x00D3,
    0x0006, 0x00D0, 0x00D1, 0x00D8, 0x00DF, 0x00EA, 0x00ED, 0x00CB, 0x00CD, 0x00CF,
    0x00D4, 0x00D7, 0x00DD, 0x00E7, 0x00E8, 0x00E9, 0x00EE, 0x0122, 0x0123, 0x0124
}
ANIMAL_LORE_NAMES = (                     # Animal name keywords (substring match - catches renamed pets)
    'hiryu', 'dog', 'cat', 'horse', 'pack horse', 'pack llama', 'llama', 'ostard', 'beetle',
    'bird', 'chicken', 'eagle', 'crane', 'turkey', 'penguin', 'parrot', 'crow', 'raven',
    'rabbit', 'jack rabbit', 'hind', 'great hart', 'deer', 'cow', 'bull', 'sheep',
    'goat', 'mountain goat', 'pig', 'boar', 'walrus', 'rat', 'sewer rat', 'mongbat',
    'gorilla', 'panther', 'cougar', 'black bear', 'brown bear', 'grizzly bear', 'timber wolf', 'grey wolf'
)

# Stage 22: Veterinary (bandage ally pets)
# Recorded working sequence: API.UseObject(bandage_serial) -> Pause -> API.Target(pet_serial)
BANDAGE_GRAPHIC = bandageItemID          # 0x0E21
VET_DEAD_SKILL_THRESHOLD = 80.0          # >= this skill: bandage DEAD ally pets; below: hurt-but-alive pets
VET_BANDAGE_TARGET_WAIT = 0.6            # Seconds between using the bandage and clicking the pet (target cursor grace)
VET_BANDAGE_REAPPLY_DELAY = 1.4          # Delay after the result line: Vet timer is a fixed 2.0s, and the
                                         # 0.6s target wait is inside it, so 2.0 - 0.6 = 1.4s here
VET_STOP_POISON_SKILL = 80.0             # At this Vet skill, tell the guild to stop poisoning pets
VET_STOP_POISON_MSG = "Stop Poisoning Pet"   # Exact guild-chat text (Training/Poison Pet.py watches for it)
VET_BANDAGE_RESULT_KEYWORDS = [              # Journal lines meaning "bandage attempt done - reapply now"
    "You have failed to cure your target!",
    "You have cured the target of all poisons!",
    "You finish applying the bandages.",
    "You apply the bandages, but they barely help.",
    "You did not stay close enough to heal your patient!",
]
VET_BANDAGE_RESULT_TIMEOUT = 8.0             # Fallback: reapply anyway if no result line shows up
VET_BANDAGE_POLL_SEC = 0.25                  # Journal polling interval while waiting for a result

# Stage 0: Animal Taming (first stage - hunts tameable wild animals near home)
TAMING_RANGE = 18                    # Max tile range to find an animal to tame
TAMING_CHASE_TIMEOUT_SEC = 12.0      # Give up chasing if we can't get adjacent in this time
TAMING_ATTEMPT_TIMEOUT_SEC = 15.0    # Wait for the journal result after each taming attempt
TAMING_MAX_ATTEMPTS_PER_ANIMAL = 3   # Failed attempts on one animal before ignoring it
FOLLOWERS_TO_KEEP = 1                # Keep 1 follower slot (mount); release extra tames

# Tameable animals: (graphic, hue, min_taming_skill) - hue 0x0000 matches any color of that graphic.
# Color-specific entries are checked before any-color ones (hellcat vs cat share 0x00C9).
TAMEABLE_ANIMALS = [
    # Min skill 0.0 - 11.0
    (0x00D9, 0x0000, 0.0),    # dog
    (0x001D, 0x0000, 0.0),    # gorilla
    (0x033F, 0x0000, 0.0),    # parrot
    (0x00CD, 0x0000, 0.0),    # rabbit (brown)
    (0x00CD, 0x090E, 0.0),    # rabbit (black)
    (0x00CD, 0x01BB, 0.0),    # jack rabbit
    (0x012E, 0x0000, 0.0),    # skittering hopper
    (0x0027, 0x0000, 0.0),    # mongbat
    (0x0116, 0x0000, -21.3),   # squirrel

    # Min skill 10.0 - 20.0
    (0x0006, 0x0840, 0.0),   # chickadee
    (0x0006, 0x083A, 0.0),   # crossbill
    (0x0006, 0x0901, 0.0),   # crow / magpie / raven
    (0x0006, 0x0835, 0.0),   # finch / hawk
    (0x0006, 0x083F, 0.0),   # kingfisher
    (0x0006, 0x0837, 0.0),   # lapwing
    (0x0006, 0x0851, 0.0),   # nuthatch / woodpecker
    (0x0006, 0x0847, 0.0),   # plover / tern / towhee
    (0x0006, 0x083C, 0.0),   # skylark
    (0x0006, 0x083E, 0.0),   # starling
    (0x0006, 0x0845, 0.0),   # starling / swift
    (0x0006, 0x0850, 0.0),   # wren
    (0x00C9, 0x0000, 0.0),   # cat
    (0x00D0, 0x0000, 0.0),   # chicken
    (0x0058, 0x0000, 0.0),   # mountain goat
    (0x00EE, 0x0000, 0.0),   # rat

    # Min skill 20.0 - 30.0
    (0x00E7, 0x0000, 11.1),   # cow (brown)
    (0x00D8, 0x0000, 11.1),   # cow (black)
    (0x00D1, 0x0000, 11.1),   # goat
    (0x00CB, 0x0000, 11.1),   # pig
    (0x00CF, 0x0000, 11.1),   # sheep
    (0x0317, 0x0000, 29.1),   # giant beetle
    (0x0033, 0x0000, 23.1),   # slime

    # Min skill 30.0 - 40.0
    (0x0005, 0x0000, 17.1),   # eagle

    # Min skill 40.0 - 50.0
    (0x0122, 0x0000, 29.1),   # boar
    (0x0051, 0x0000, 23.1),   # bullfrog
    (0x0117, 0x0000, 21.3),   # ferret
    (0x00F2, 0x0000, 41.1),   # deathwatch beetle
    (0x00D7, 0x0000, 29.1),   # giant rat
    (0x00ED, 0x0000, 23.1),   # hind
    (0x00C8, 0x0000, 29.1),   # horse (brown)
    (0x00E2, 0x0000, 29.1),   # horse (white)
    (0x00CC, 0x0000, 29.1),   # horse (black)
    (0x00E4, 0x0000, 29.1),   # horse (tan)
    (0x0123, 0x0000, 29.1),   # pack horse
    (0x0124, 0x0000, 29.1),   # pack llama
    (0x00D2, 0x0000, 29.1),   # ostard
    (0x00DB, 0x88A0, 29.1),   # forest ostard (green)
    (0x00DB, 0x889D, 29.1),   # forest ostard (red)
    (0x00E1, 0x0000, 23.1),   # timber wolf
    (0x0115, 0x0000, 40.0),   # rideable wolf / cu sidhe

    # Min skill 50.0 - 60.0
    (0x00D3, 0x0000, 35.1),   # black bear
    (0x00D5, 0x0000, 35.1),   # polar / rideable polar bear
    (0x00DC, 0x0000, 35.1),   # llama
    (0x00DD, 0x0000, 35.1),   # walrus

    # Min skill 60.0 - 70.0
    (0x00CA, 0x0000, 47.1),   # alligator
    (0x00A7, 0x0000, 41.1),   # brown bear
    (0x003F, 0x0000, 41.1),   # cougar
    (0x0030, 0x0000, 47.1),   # scorpion
    (0x00F8, 0x0000, 68.7),   # gaman

    # Min skill 70.0 - 80.0
    (0x00D4, 0x0000, 59.1),   # grizzly bear
    (0x003C, 0x0000, 84.3),   # young dragon / drake (brown)
    (0x00EA, 0x0000, 59.1),   # great hart
    (0x0040, 0x0000, 53.1),   # snow leopard
    (0x0041, 0x0000, 53.1),   # snow leopard (alt)
    (0x00D6, 0x0000, 53.1),   # panther
    (0x0034, 0x0000, 59.1),   # snake
    (0x001C, 0x0000, 59.1),   # giant spider
    (0x0019, 0x0000, 53.1),   # grey wolf
    (0x001B, 0x0000, 53.1),   # grey wolf (alt)
    (0x00E8, 0x0000, 71.1),   # bull
    (0x00E8, 0x0901, 71.1),   # bull (hue variant)
    (0x00E9, 0x0000, 71.1),   # bull (alt)
    (0x00E9, 0x0901, 71.1),   # bull (alt hue variant)
    (0x00DA, 0x0000, 77.1),   # frenzied ostard
    (0x0014, 0x0000, 74.7),   # frost spider
    (0x0050, 0x0000, 77.1),   # giant toad

    # Min skill 80.0 - 90.0
    (0x00F6, 0x0000, 80.7),   # bake-kitsune
    (0x0022, 0x0000, 65.1),   # white wolf
    (0x0025, 0x0000, 65.1),   # white wolf (alt)
    (0x004A, 0x0000, 83.1),   # imp
    (0x00BB, 0x0000, 83.1),   # ridgeback
    (0x00BC, 0x0000, 83.1),   # savage ridgeback
    (0x0017, 0x0000, 83.1),   # dire wolf
    (0x003D, 0x0000, 84.3),   # drake (red)
    (0x0062, 0x0000, 85.5),   # hellhound
    (0x007F, 0x0000, 89.1),   # hellcat (large)
    (0x00CE, 0x0000, 80.7),   # lava lizard

    # Min skill 90.0 - 100.0
    (0x00C9, 0x0647, 71.1),   # hellcat (small) - color-specific, checked before cat
    (0x00F3, 0x0000, 98.7),   # lesser hiryu
    (0x003B, 0x0000, 93.9),   # dragon
    (0x0084, 0x0000, 95.1),   # ki-rin
    (0x00F4, 0x0000, 98.7),   # hiryu / rune beetle
    (0x006A, 0x0000, 99.9),   # shadow wyrm

    # Min skill 100.0 - 120.0
    (0x0114, 0x0000, 101.1),  # reptalon
    (0x000C, 0x0000, 104.7),  # greater / frost dragon
    (0x031F, 0x0000, 107.1),  # bane dragon
    (0x0072, 0x0000, 108.0),  # dread warhorse
    (0x000B, 0x0000, 96.0)   # dread spider
]

# Stage: Archery (shoot nearest criminal - NOT greys, since greys include dogs and other mobs)
ARCHERY_RANGE = 12                      # Max tile range to find a criminal (bow range)
ARCHERY_SHOT_COOLDOWN_SEC = 3.0         # Seconds between arrows (attack speed pacing)
TARGET_RETRY_WAIT_SEC = 10.0            # Wait when a stage's target is missing (skill still Up and below cap)
CAST_RECOVERY_SEC = 1.4           # Seconds to pause after spell completion
MEDITATION_RETRY_SEC = 10.5       # Seconds to wait after failed Meditation attempt
ACTIVE_SKILL_COOLDOWN_SEC = 10.5  # Cooldown for Evaluating Intelligence, Musicianship, Peacemaking

# Stage 8: Spellweaving tiers (ML-era spells; the classic Energy Bolt / Pain Spike
# circles were removed in ML and replaced by these). UOGuide home-training
# progression, self-cast only. Essence of Wind / Wildfire hit nearby enemies,
# so they are only reached at high skill after the other stages have finished.
SPELLWEAVING_TIERS = [
    (10.0, "Gift of Renewal", 14),
    (24.0, "Immolating Weapon", 19),   # needs a melee weapon equipped
    (52.0, "Reaper Form", 19),
    (66.0, "Essence of Wind", 24),
    (83.0, "Wildfire", 30),
    (120.0, "Word of Death", 30)
]

# Stage 9: Chivalry tiers: (MaxSkill, SpellName, ManaCost) - home-safe spells only
# UOGuide progression: Close Wounds -> Consecrate Weapon -> Divine Fury -> Enemy of One -> Holy Light -> Noble Sacrifice
# (Holy Light skipped: zaps nearby pets. Enemy of One is self-cast and home-safe - the damage
#  bonus only triggers on the next melee hit, which never happens at home; recasting while it's
#  active cancels it for free, so the loop alternates paid cast / free cancel.)
CHIVALRY_TIERS = [
    (15.0, "Close Wounds",      10),
    (45.0, "Consecrate Weapon", 10),   # needs a weapon in hand (script equips one)
    (60.0, "Divine Fury",       15),
    (90.0, "Enemy of One",      20),   # self-cast; no target needed at home
    (120.0, "Noble Sacrifice",  20)    # drops caster HP/Mana/Stam to 1 when it heals someone
]

# Stage 11: Bushido training by skill tier (all self-cast moves, no enemy needed).
# Ranges per UOGuide: 30-60 Confidence, 60-75 Counter Attack, 75-105 Evasion,
# 105-120 Momentum Strike. Below 30 only an NPC Samurai trainer works.
# (Light/Heavy Strike need an enemy; there is no "Shadow Strike".)
BUSHIDO_TIERS = [
    (30.0, 60.0, "Confidence", 11.0),
    (60.0, 75.0, "Counter Attack", 11.0),
    (75.0, 105.0, "Evasion", 31.0),        # Evasion has a long (~30s) cooldown
    (105.0, 999.0, "Momentum Strike", 11.0),
]
NINJITSU_SELF_MOVES = ["Evade", "Ghost Attack"]
MOVE_COOLDOWN_SEC = 11.0            # Wait between move uses (server cooldown is ~10s)

# Stage 16: Poisoning
POISON_VIAL_GRAPHIC = 0x0F40        # Poison Vial (reusable - not consumed on use)

# Stage 21: Meditation skill (time-boxed so it never blocks the other stages)
MEDITATION_STAGE_MINUTES = 30.0

# Stage 23: Spirit Speak (needs an undead mobile nearby - skeleton pet or corpse)
SPIRIT_SPEAK_MANA = 4

# Stage 25: Taste Identification (use on food/drink in the backpack, not consumed)
TASTE_ID_FOOD_GRAPHICS = [0x1875, 0x0F45, 0x19BB, 0x19B6, 0x19BD, 0x0F50]  # Bread, Water, Apple, Cheese, Cooked Chicken, Honey

# Stage 26: Arms Lore (examine a weapon/shield in the backpack - extend if yours differs)
ARMS_LORE_WEAPON_GRAPHICS = [0x0E74, 0x0F51, 0x0E7C, 0x0E82, 0x0E83, 0x0F46, 0x14F8, 0x0E87]  # Longsword, Sword, Dagger, Mace, Axe, Bow, Crossbow, Shield

# Stage 27: Lockpicking (pick a padlock from the backpack - reusable)
PADLOCK_GRAPHIC = 0x1BBF

# Stage 28: Remove Trap (place a snare on the ground, then remove it - reusable)
SNARE_GRAPHIC = 0x1EDB            # Snare (reusable - returns to pack when removed)
REMOVE_TRAP_SETTLE_SEC = 1.5      # Wait after placing before removing
REMOVE_TRAP_RETURN_WAIT_SEC = 2.0 # Wait for the snare to return to the backpack
REMOVE_TRAP_MAX_MISSING_CYCLES = 6

# Stage 29: Stealth (hide, then walk a small square while hidden - stealth checks train the skill)
STEALTH_LOOP_STEPS = 3            # Steps per side of the square walked while hidden
STEALTH_REHIDE_PAUSE_SEC = 5.0    # Pause after breaking stealth before re-hiding

# Stage: Tailoring (craft clothing at home from cut cloth with a Sewing Kit)
SEWING_KIT_GRAPHIC = 0x0F9D
SCISSORS_GRAPHICS = [0x0F9E, 0x0F9F]        # Scissors (cut bolts of cloth into cloth)
TailoringSalvageBag = 0                   # Serial of a Salvage Bag: crafted clothing moved here is reclaimed into materials (0 = cut items with scissors instead)
CRAFT_GUMP_ID = 0x38920ABD                 # Shared crafting gump opened by the Sewing Kit
CUT_CLOTH_GRAPHICS = [0x1766, 0x1767, 0x1765, 0x1768]
BOLT_OF_CLOTH_GRAPHICS = [0x0F95, 0x0F96, 0x0F97, 0x0F98, 0x0F99, 0x0F9A, 0x0F9B, 0x0F9C]
TAILORING_CLOTH_MIN = 12                   # Keep at least this many cut cloth in the backpack
TAILORING_RESOURCES_BAG = 0x40DB91B9      # Tailoring resource bag: bolts of cloth + leather are pulled from here into the backpack when low
TAILORING_LEATHER_MIN = 10                 # Trigger a leather restock below this many cut-leather units
TAILORING_LEATHER_PULL = 200              # Cut leather units pulled per restock (bulk pull, user preference)
BACKPACK_PULL_FREE_WEIGHT = 6              # Stop pulling resources when fewer stones of free weight remain (bolt of cloth = 5 stones)
TAILORING_PULL_MAX = 20                    # Hard cap: never move more than 20 resource items from the bag in one pull
TAILORING_KIT_MIN = 1                      # Keep at least this many sewing kits in the backpack
TAILORING_MAX_ZERO_GAIN_CRAFTS = 120       # Hard stop: this many crafts in a row with zero skill gain (oil cloth tier is slow by design)
# Crossroads wiki tailoring tiers: (min_skill, max_skill, [wiki item names]).
# Character starts at 20 Tailoring, so the 0-29 tier crafts the cheapest cloth
# items (wiki suggests buying skill from an NPC tailor below 29, but we craft).
# Items not yet in TAILOR_BOD_ITEMS need the one-time Dump_Tailoring_Gump.py run.
TAILOR_WIKI_TIERS = [
    (0.0,  29.0,  ["bandana", "skullcap", "body sash"]),
    (29.0, 35.0,  ["short pants"]),          # 6 cloth
    (35.0, 41.4,  ["fur cape"]),             # 13 cloth - pending gump data
    (41.4, 50.0,  ["cloak"]),                # 14 cloth
    (50.0, 54.0,  ["fur boots"]),            # 12 cloth - pending gump data
    (54.0, 65.0,  ["robe"]),                 # 16 cloth
    (65.0, 72.0,  ["kasa"]),                 # 10 cloth - pending gump data
    (72.0, 78.0,  ["ninja tabi"]),           # 10 cloth - pending gump data
    (78.0, 99.5,  ["oil cloth"]),            # 1 cloth - oil cloth gain caps at 99.6; switch at >= 99.5 so the float 99.5999... never sticks on it
    (99.5, 106.0, ["studded hiro sode"]),    # 8 leather - starts at 99.5 to close the gap with the oil cloth tier (pending gump data)
    (106.0, 110.0, ["studded leggings"]),    # 12 leather
    (110.0, 120.0, ["studded do"]),          # 14 leather - pending gump data
]


# ==========================================
# Guildmate & Healing Helpers
# ==========================================

def get_nearby_guildmates():
    """Returns a list of valid nearby guildmates (Notoriety.Ally) within HEAL_RANGE."""
    allies = []
    try:
        mobiles = API.GetAllMobiles()
    except Exception:
        return allies

    if not mobiles:
        return allies

    for mob in mobiles:
        try:
            if not mob or mob.Serial == API.Player.Serial or mob.IsDead:
                continue
            hits_max = getattr(mob, "HitsMax", 0)
            if not hits_max or hits_max <= 0:
                continue
            if mob.Distance > HEAL_RANGE:
                continue
            notoriety = str(mob.Notoriety).lower()
            if notoriety in ("ally", "2", "green"):
                allies.append(mob)
        except Exception:
            continue
    return allies


def find_nearest_guildmate():
    """Finds the nearest healthy nearby guildmate for training targets."""
    allies = get_nearby_guildmates()
    if not allies:
        return None
    allies.sort(key=lambda mob: mob.Distance)
    return allies[0]


def get_heal_spell(is_poisoned):
    """Selects Cure if poisoned, or Greater Heal (with Heal fallback at low Magery)."""
    if is_poisoned:
        return "Cure", 6
    magery_skill = API.GetSkill("Magery")
    if magery_skill and get_real_skill_value(magery_skill) >= 35.0:
        return "Greater Heal", 11
    return "Heal", 4


def find_injured_guildmate():
    """Finds the lowest-HP% nearby guildmate below 70% HP."""
    injured = []
    for ally in get_nearby_guildmates():
        hits_max = getattr(ally, "HitsMax", 0)
        if not hits_max or hits_max <= 0:
            continue
        hp_pct = float(ally.Hits) / float(hits_max)
        if hp_pct < HEAL_THRESHOLD_PERCENT:
            injured.append((hp_pct, ally))

    if not injured:
        return None

    injured.sort(key=lambda item: item[0])
    return injured[0][1]


def anyone_needs_heal():
    """Quick check used to interrupt meditation if self or a guildmate drops below 70% HP."""
    p = API.Player
    hits_max = getattr(p, "HitsMax", 0)
    if hits_max and hits_max > 0 and (float(p.Hits) / float(hits_max)) < HEAL_THRESHOLD_PERCENT:
        return True
    return find_injured_guildmate() is not None


def check_and_heal_allies():
    """Heals self first if < 70% HP, then any nearby guildmates < 70% HP. Returns True if a heal was cast."""
    p = API.Player
    if p.IsDead:
        return False

    # 1. Check Self HP < 70%
    hits_max = getattr(p, "HitsMax", 0)
    if hits_max and hits_max > 0 and (float(p.Hits) / float(hits_max)) < HEAL_THRESHOLD_PERCENT:
        spell_name, mana_cost = get_heal_spell(p.IsPoisoned)
        if p.Mana >= mana_cost:
            if API.HasTarget():
                API.CancelTarget()
            API.SysMsg(f"Self HP low ({p.Hits}/{hits_max}) - casting {spell_name}!", 33)
            API.CastSpell(spell_name)
            if API.WaitForTarget(timeout=4.0):
                API.TargetSelf()
            API.Pause(CAST_RECOVERY_SEC)
            return True

    # 2. Check Nearby Guildmates HP < 70%
    ally = find_injured_guildmate()
    if ally is not None:
        if ally.IsPoisoned:
            spell_name, mana_cost = get_heal_spell(True)   # Cure cleanses the poison
        elif get_skill_value("Magery") >= 40.0:
            spell_name, mana_cost = "Greater Heal", 11
        elif get_skill_value("Chivalry") >= 40.0:
            spell_name, mana_cost = "Close Wounds", 10     # needs Book of Chivalry in backpack
        else:
            spell_name, mana_cost = "Heal", 4              # last-resort mini heal
        if p.Mana >= mana_cost:
            if API.HasTarget():
                API.CancelTarget()
            API.SysMsg(f"Healing guildmate {ally.Name} ({ally.Hits}/{ally.HitsMax}) with {spell_name}!", 68)
            API.CastSpell(spell_name)
            if API.WaitForTarget(timeout=4.0):
                API.Target(ally.Serial)
            API.Pause(CAST_RECOVERY_SEC)
            return True

    return False


# ==========================================
# Skill Lock, Meditation & Backpack Helpers
# ==========================================

def get_real_skill_value(skill):
    """Returns the real (base) skill value, excluding item bonuses (e.g. a +9 Spirit Speak ring).

    TazUO's Skill class exposes Value = modified/displayed value (item bonuses included)
    and Base = real trained value. Falls back to Value on older clients without Base.
    """
    base = getattr(skill, "Base", None)
    return base if base is not None else skill.Value


def should_train_skill(skill_name):
    """Returns True if the skill arrow is set to Up and real value is below skill cap."""
    skill = API.GetSkill(skill_name)
    if not skill:
        return False
    lock_state = str(skill.Lock).lower()
    is_up = lock_state in ("up", "0")
    return is_up and get_real_skill_value(skill) < skill.Cap


def get_skill_value(skill_name):
    skill = API.GetSkill(skill_name)
    return get_real_skill_value(skill) if skill else 0.0


def get_skill_cap(skill_name):
    skill = API.GetSkill(skill_name)
    return skill.Cap if skill else 100.0


def meditate_if_needed(min_mana):
    """Meditates until mana reaches 90% of ManaMax, breaking early if someone needs emergency healing."""
    p = API.Player
    if p.Mana >= min_mana or p.IsDead:
        return

    mana_max = getattr(p, "ManaMax", 0)
    if not mana_max or mana_max <= 0:
        mana_max = max(min_mana, 100)

    target_mana = max(min_mana, int(mana_max * MANA_RESUME_PERCENT))
    API.SysMsg(f"Low mana ({p.Mana}/{mana_max}) - meditating to {target_mana} (90%)...", 68)

    API.Pause(CAST_RECOVERY_SEC)
    API.ClearJournal()
    API.UseSkill("Meditation")

    while API.Player.Mana < target_mana and not API.Player.IsDead:
        if anyone_needs_heal() and API.Player.Mana >= 6:
            check_and_heal_allies()
            API.ClearJournal()
            API.UseSkill("Meditation")
            continue

        if (API.InJournal("You cannot focus your concentration") or
                API.InJournal("You stop meditating")):
            API.ClearJournal()
            API.Pause(MEDITATION_RETRY_SEC)
            if API.Player.Mana >= target_mana or API.Player.IsDead:
                break
            API.UseSkill("Meditation")

        API.Pause(0.5)


def get_spell_from_tiers(skill_value, tiers):
    """Returns (SpellName, ManaCost) for a given skill value from a tier table."""
    for max_skill, spell_name, mana_cost in tiers:
        if skill_value < max_skill:
            return spell_name, mana_cost
    return tiers[-1][1], tiers[-1][2]


def get_backpack_serial():
    """Returns the player's backpack serial across TazUO API builds."""
    for candidate in (getattr(API, "Backpack", None), getattr(API.Player, "Backpack", None)):
        if candidate:
            serial = candidate.Serial if hasattr(candidate, "Serial") else candidate
            if serial and int(serial) > 0:
                return int(serial)
    return None


def find_instrument_serial():
    """Finds any musical instrument in the player's backpack (recursively -
    instruments may sit inside a bag inside the backpack)."""
    bp_serial = get_backpack_serial()

    if bp_serial:
        try:
            for item in API.ItemsInContainer(bp_serial, recursive=True):
                if int(getattr(item, "Graphic", 0) or 0) in INSTRUMENT_GRAPHICS:
                    return item.Serial if hasattr(item, "Serial") else item
        except Exception:
            pass

        for graphic in INSTRUMENT_GRAPHICS:
            item = API.FindType(graphic, bp_serial)
            if item:
                return item.Serial if hasattr(item, "Serial") else item

    for graphic in INSTRUMENT_GRAPHICS:
        item = API.FindType(graphic)
        if item:
            return item.Serial if hasattr(item, "Serial") else item

    # Instrument may have been equipped into a hand after being used.
    for layer in ("OneHanded", "TwoHanded"):
        try:
            item = API.FindLayer(layer)
        except Exception:
            item = None
        if item and int(getattr(item, "Graphic", 0) or 0) in INSTRUMENT_GRAPHICS:
            return item.Serial if hasattr(item, "Serial") else item

    return None


# ==========================================
# Stage 0: Animal Taming (hunts tameable wild animals near home)
# Ported from the old RazorEnhanced script: same animal database, skill-range
# targeting, ignore list, chase timeout and release logic.
# ==========================================

def get_taming_skill_bounds():
    """Skill window of animals worth taming at the current level:
    from 50 skill points below our taming up to 5 below it.
    (e.g. skill 50.7 -> 0.7-45.7, skill 80.0 -> 30.0-75.0)."""
    taming = get_skill_value("Animal Taming")
    lower = max(0.0, taming - 50.0)
    upper = taming - 5.0
    if upper < lower:          # very low skill (< 27.5): only the trivial mobs
        upper = lower
    return lower, upper


def _tameable_min_skill(graphic, hue):
    """Returns the min taming skill for a graphic+hue combo, or None if not tameable.
    Color-specific entries are checked first (e.g. hellcat vs cat share graphic 0x00C9)."""
    h = (hue or 0) & 0xFFFF
    for g, c, s in TAMEABLE_ANIMALS:
        if g == graphic and c != 0x0000 and c == h:
            return s
    for g, c, s in TAMEABLE_ANIMALS:
        if g == graphic and c == 0x0000:
            return s
    return None


def find_animal_to_tame():
    """Nearest gray (wild) animal within TAMING_RANGE whose min taming skill is in our window."""
    lower, upper = get_taming_skill_bounds()
    try:
        mobiles = API.GetAllMobiles(distance=TAMING_RANGE)
    except Exception:
        return None

    best = None
    for mob in mobiles:
        try:
            if not mob or mob.IsDead or mob.Serial == API.Player.Serial:
                continue
            if mob.Notoriety != API.Notoriety.Gray:   # wild animals only - skips pets, players, criminals
                continue
            if API.OnIgnoreList(mob.Serial):
                continue
            min_skill = _tameable_min_skill(mob.Graphic, mob.Hue)
            if min_skill is None or not (lower <= min_skill <= upper):
                continue
            if best is None or mob.Distance < best.Distance:
                best = mob
        except Exception:
            continue
    return best


def approach_animal(serial):
    """AutoFollows an animal until adjacent; returns True if we got within 1 tile."""
    API.AutoFollow(serial)
    start = time.time()
    try:
        while time.time() - start < TAMING_CHASE_TIMEOUT_SEC and not API.Player.IsDead:
            mob = API.FindMobile(serial)
            if mob is None:
                return False
            if mob.Distance <= 1:
                return True
            API.Pause(0.5)
    finally:
        API.CancelAutoFollow()
    return False


def attempt_tame(serial):
    """One taming attempt. Returns 'success', 'failed', 'no_chance' or 'too_far'."""
    if API.HasTarget():
        API.CancelTarget()
    API.ClearJournal()
    API.Pause(0.1)

    # Follow the animal for the whole attempt so it can't run out of taming range
    try:
        API.AutoFollow(serial)
    except Exception:
        pass
    try:
        API.UseSkill("Animal Taming")
        if not API.WaitForTarget(timeout=5.0):
            return "failed"
        API.Target(serial)

        start = time.time()
        while time.time() - start < TAMING_ATTEMPT_TIMEOUT_SEC and not API.Player.IsDead:
            if API.InJournalAny([
                "accepts you as a master",    # tamed (normal)
                "wasn't even challenging",    # tamed (easy)
                "seems to accept",            # tamed (journal variant)
            ], clearMatches=True):
                return "success"
            if API.InJournalAny([
                "You have no chance of taming this creature",
                "That creature cannot be tamed",
                "This animal has had too many owners",
                "That animal looks tame already",
                "not have a clear path to the animal",
            ], clearMatches=True):
                return "no_chance"
            if API.InJournal("too far away"):   # covers both too-far messages
                return "too_far"
            if API.InJournalAny([
                "You fail to tame the creature",
                "You must wait a few moments to use another skill",
            ], clearMatches=True):
                return "failed"
            API.Pause(0.5)
        return "failed"


    finally:
        try:
            API.CancelAutoFollow()
        except Exception:
            pass
def _pet_rename_index():
    """Cached Rename menu index (discovered by probing once), or None."""
    try:
        raw = API.GetPersistentVar("PetRenameMenuIndex", "", API.PersistentVar.Char)
        if raw:
            return int(raw)
    except Exception:
        pass
    return None


def _probe_rename_index(serial, new_name):
    """Walks the pet's context menu entries to find the one that opens the rename prompt.
    Success is verified by the pet's name actually changing; index 9 (Release) is never touched.
    Best guesses first: in TazUO Release sits at 9, so Rename is likely right next to it."""
    for idx in (10, 8, 11, 7, 12, 6, 13, 5, 14, 4, 15, 0, 1, 2, 3):
        try:
            API.ContextMenu(serial, idx)
            API.Pause(1.0)
            API.PromptResponse(new_name)   # no-op if no prompt is open
            API.Pause(1.5)
            mob = API.FindMobile(serial)
            nm = getattr(mob, "Name", None) if mob else None
            if nm == new_name:
                try:
                    API.SavePersistentVar("PetRenameMenuIndex", str(idx), API.PersistentVar.Char)
                except Exception:
                    pass
                return idx
        except Exception:
            continue
    return None


def _wait_gump(timeout=3.0):
    """Polls for any server gump at short intervals; True as soon as one appears."""
    start = time.time()
    while time.time() - start < timeout:
        try:
            if API.HasGump():
                return True
        except Exception:
            pass
        API.Pause(0.15)
    return False


def rename_and_release_pet(serial, name):
    """Renames a tamed pet (so the Animal Lore stage can still find it) and releases it
    if we are over the follower cap. Returns True on success."""
    try:
        API.Pause(0.3)   # let the client settle after the tame

        # ---- Rename: 1) documented API.Rename, 2) cached menu index, 3) text match, 4) probe ----
        renamed = False
        try:
            API.Rename(serial, name)          # dedicated pet-rename call (TazUO docs)
            API.Pause(0.4)
            mob = API.FindMobile(serial)
            renamed = (getattr(mob, "Name", None) if mob else None) == name
            if not renamed:
                # maybe it left the name prompt open - answer it directly
                API.PromptResponse(name)
                API.Pause(0.5)
                mob = API.FindMobile(serial)
                renamed = (getattr(mob, "Name", None) if mob else None) == name
        except Exception:
            renamed = False

        API.CloseContextMenus()   # never operate on a stale/ghost menu
        API.Pause(0.2)
        cached_idx = _pet_rename_index()
        if not renamed and cached_idx is not None:
            try:
                API.ContextMenu(serial, cached_idx)
                API.Pause(0.3)
                API.PromptResponse(name)
                API.Pause(0.4)
                mob = API.FindMobile(serial)
                renamed = (getattr(mob, "Name", None) if mob else None) == name
            except Exception:
                renamed = False
        if not renamed and API.ContextMenu(serial, "Rename"):
            API.Pause(0.3)
            API.PromptResponse(name)
            API.Pause(0.4)
            mob = API.FindMobile(serial)
            renamed = (getattr(mob, "Name", None) if mob else None) == name
        if not renamed:
            API.SysMsg("Pet rename: probing context menu entries for the Rename item...", 68)
            found_idx = _probe_rename_index(serial, name)
            if found_idx is not None:
                renamed = True
                API.SysMsg(f"Pet rename: found Rename at menu index {found_idx} (cached for next time).", 62)
        API.CloseContextMenus()

        # ---- Release: index 9 (verified in field) -> wait for the gump -> button 2 ----
        followers = getattr(API.Player, "Followers", None) or 0
        if followers <= FOLLOWERS_TO_KEEP:
            return True   # keep the pet (mount slot / first follower)

        API.CloseContextMenus()
        API.Pause(0.2)
        try:
            had_gump = bool(API.HasGump())
        except Exception:
            had_gump = False
        if had_gump:
            API.SysMsg("Pet release: a server gump was already open before release.", 68)

        API.ContextMenu(serial, 9)      # verified in field twice: brings up the release gump
        got_gump = _wait_gump(3.0)
        if not got_gump and API.ContextMenu(serial, "Release"):   # fallback: text-matched entry
            got_gump = _wait_gump(3.0)

        if got_gump:
            API.ReplyGump(2)            # button 2 per recorded script, on the current gump
            API.Pause(0.4)
        else:
            API.SysMsg("Pet release: no confirm gump appeared.", 33)

        followers_after = getattr(API.Player, "Followers", None) or 0
        if followers_after >= followers:
            API.SysMsg(f"Pet release: still {followers_after} follower(s) after release, pet may have been kept.", 33)
        return True
    except Exception as e:
        API.SysMsg(f"Pet rename/release failed: {e}", 33)
        return False


def train_animal_taming():
    if not should_train_skill("Animal Taming"):
        API.SysMsg("Skipping Animal Taming (not set to Up or already at cap).", 68)
        return

    lower, upper = get_taming_skill_bounds()
    API.SysMsg(f"[Animal Taming] Skill: {get_skill_value('Animal Taming'):.1f} / {get_skill_cap('Animal Taming'):.1f} - targeting animals needing {lower:.1f}-{upper:.1f}.", 66)

    player_name = (API.Player.Name or "Pet").strip()
    while should_train_skill("Animal Taming") and not API.Player.IsDead:
        animal = find_animal_to_tame()
        if animal is None:
            API.SysMsg("Animal Taming: no tameable animal in range, waiting...", 68)
            API.Pause(TARGET_RETRY_WAIT_SEC)
            continue

        serial = animal.Serial
        API.SysMsg(f"[Animal Taming] Approaching {animal.Name} (0x{serial:08X}).", 66)

        if not approach_animal(serial):
            API.SysMsg("Animal Taming: chase timed out, ignoring this animal.", 68)
            API.IgnoreObject(serial)
            continue

        # Tame with retries on the same animal
        tamed = False
        for attempt in range(1, TAMING_MAX_ATTEMPTS_PER_ANIMAL + 1):
            if not should_train_skill("Animal Taming") or API.Player.IsDead:
                break
            result = attempt_tame(serial)
            if result == "success":
                tamed = True
                break
            if result == "no_chance":
                API.SysMsg(f"[Animal Taming] {animal.Name} cannot be tamed at this level, ignoring it.", 68)
                API.IgnoreObject(serial)
                break
            if result == "too_far":
                approach_animal(serial)   # re-approach before the next attempt
                continue
            API.SysMsg(f"[Animal Taming] Attempt {attempt}/{TAMING_MAX_ATTEMPTS_PER_ANIMAL} failed.", 68)

        if tamed:
            # Rename to the character name (short - long names get truncated/fail), then release
            rename_and_release_pet(serial, player_name)
            API.IgnoreObject(serial)
            API.SysMsg(f"[Animal Taming] Tamed {animal.Name}! Skill: {get_skill_value('Animal Taming'):.1f}", 65)

    if not API.Player.IsDead:
        API.SysMsg(f"Animal Taming training finished! Current skill: {get_skill_value('Animal Taming'):.1f}", 65)


# ==========================================
# Stage 1: Magery Training (Mixed Resist)
# ==========================================

def get_magery_spell_for_skill(magery_skill):
    """Mixes in Resist spells when Resist is Up without sacrificing fast Magery tiers."""
    tiers = MIXED_MAGERY_TIERS if should_train_skill("Resisting Spells") else NORMAL_MAGERY_TIERS
    return get_spell_from_tiers(magery_skill, tiers)


def cast_magery_training_spell(spell_name, mana_cost):
    """Prioritizes healing, ensures mana, and casts Magery training spell."""
    while check_and_heal_allies():
        pass

    meditate_if_needed(mana_cost)

    if check_and_heal_allies():
        return

    if API.HasTarget():
        API.CancelTarget()

    use_guildmate = (spell_name == "Mana Vampire" and not should_train_skill("Resisting Spells"))
    guildmate = find_nearest_guildmate() if use_guildmate else None

    API.CastSpell(spell_name)
    if API.WaitForTarget(timeout=4.0):
        if guildmate is not None:
            API.Target(guildmate.Serial)
        else:
            API.TargetSelf()

    API.Pause(CAST_RECOVERY_SEC)


def train_magery():
    if not should_train_skill("Magery"):
        API.SysMsg("Skipping Magery (not set to Up or already at cap).", 68)
        return

    skill_cap = get_skill_cap("Magery")
    last_spell = None
    last_target_mode = None

    while should_train_skill("Magery") and not API.Player.IsDead:
        current_magery = get_skill_value("Magery")
        spell_name, mana_cost = get_magery_spell_for_skill(current_magery)

        use_guildmate = (spell_name == "Mana Vampire" and not should_train_skill("Resisting Spells"))
        guildmate = find_nearest_guildmate() if use_guildmate else None
        target_mode = f"Guildmate: {guildmate.Name}" if guildmate is not None else "Self"

        if spell_name != last_spell or target_mode != last_target_mode:
            mode_label = "Magery + Mixed Resist" if should_train_skill("Resisting Spells") else "Magery"
            API.SysMsg(f"[{mode_label}] Casting {spell_name} -> {target_mode} (Magery: {current_magery:.1f} / {skill_cap:.1f})", 66)
            last_spell = spell_name
            last_target_mode = target_mode

        cast_magery_training_spell(spell_name, mana_cost)

    if not API.Player.IsDead:
        API.SysMsg(f"Magery training finished! Current skill: {get_skill_value('Magery'):.1f}", 65)


# ==========================================
# Stage 2: Inscription Training (40.0+)
# ==========================================

def get_item_serial(item):
    if not item:
        return None
    return item.Serial if hasattr(item, "Serial") else int(item)


def get_item_amount(item):
    if not item:
        return 0
    return int(getattr(item, "Amount", 1) or 1)


def find_item_in_container(graphic, container_serial):
    """Finds an item of graphic inside container_serial, opening the container first if needed."""
    if hasattr(API, "FindTypeAll"):
        items = API.FindTypeAll(graphic, container_serial) or []
        if items:
            return items[0]
    else:
        item = API.FindType(graphic, container_serial)
        if item:
            return item

    # Open container to refresh its contents in client cache, then re-check
    API.UseObject(container_serial)
    API.Pause(0.8)

    if hasattr(API, "FindTypeAll"):
        items = API.FindTypeAll(graphic, container_serial) or []
        return items[0] if items else None
    return API.FindType(graphic, container_serial)


def count_type_in_container(graphic, container_serial):
    """Counts total stacked amount of a graphic inside a container."""
    total = 0
    if hasattr(API, "FindTypeAll"):
        items = API.FindTypeAll(graphic, container_serial) or []
        for it in items:
            total += get_item_amount(it)
    else:
        item = API.FindType(graphic, container_serial)
        if item:
            total = get_item_amount(item)
    return total


def move_item_stack(item_serial, dest_serial, amount=0):
    """Moves an item or partial stack to destination container."""
    if amount and amount > 0:
        API.MoveItem(item_serial, dest_serial, amount)
    else:
        API.MoveItem(item_serial, dest_serial)
    API.Pause(0.75)


def ensure_inscription_supplies(bp_serial, res_bag, pen_bag, fin_bag, needed_reagents):
    """Offloads finished scrolls and restocks pen, blank scrolls, and reagents. Returns False if out of stock."""
    # 1. Offload finished Recall / Gate Travel scrolls once >= 10 accumulate in backpack
    for scroll_gfx in (RECALL_SCROLL_GRAPHIC, GATE_SCROLL_GRAPHIC):
        if count_type_in_container(scroll_gfx, bp_serial) >= INSCRIPTION_BATCH_SIZE:
            crafted = API.FindType(scroll_gfx, bp_serial)
            if crafted:
                move_item_stack(get_item_serial(crafted), fin_bag)

    # 2. Ensure Scribe's Pen in backpack (pull from Pen Bag 0x400F9449)
    pen = API.FindType(SCRIBE_PEN_GRAPHIC, bp_serial)
    if not pen:
        bag_pen = find_item_in_container(SCRIBE_PEN_GRAPHIC, pen_bag)
        if not bag_pen:
            API.SysMsg(f"Out of Scribe's Pens in Pen Bag (0x{pen_bag:08X})! Stopping Inscription training.", 33)
            return False
        move_item_stack(get_item_serial(bag_pen), bp_serial, 1)

    # 3. Ensure Blank Scrolls in backpack (pull from Resources Bag 0x400DA707)
    if count_type_in_container(BLANK_SCROLL_GRAPHIC, bp_serial) < 1:
        bag_scrolls = find_item_in_container(BLANK_SCROLL_GRAPHIC, res_bag)
        if not bag_scrolls:
            API.SysMsg(f"Out of Blank Scrolls in Resources Bag (0x{res_bag:08X})! Stopping Inscription training.", 33)
            return False
        pull_amt = min(INSCRIPTION_BATCH_SIZE, get_item_amount(bag_scrolls))
        move_item_stack(get_item_serial(bag_scrolls), bp_serial, pull_amt)

    # 4. Ensure required Reagents in backpack (pull from Resources Bag 0x400DA707)
    for reag_gfx in needed_reagents:
        if count_type_in_container(reag_gfx, bp_serial) < 1:
            bag_reag = find_item_in_container(reag_gfx, res_bag)
            if not bag_reag:
                API.SysMsg(f"Out of reagent (0x{reag_gfx:04X}) in Resources Bag (0x{res_bag:08X})! Stopping Inscription training.", 33)
                return False
            pull_amt = min(INSCRIPTION_BATCH_SIZE, get_item_amount(bag_reag))
            move_item_stack(get_item_serial(bag_reag), bp_serial, pull_amt)

    return True


def open_inscription_gump(bp_serial):
    """Opens the Inscription crafting gump using a Scribe's Pen in backpack."""
    if API.HasGump(INSCRIPTION_GUMP_ID):
        return INSCRIPTION_GUMP_ID

    pen = API.FindType(SCRIBE_PEN_GRAPHIC, bp_serial)
    if not pen:
        return None

    API.UseObject(get_item_serial(pen))
    if API.WaitForGump(INSCRIPTION_GUMP_ID, 3.0):
        return INSCRIPTION_GUMP_ID

    # Fallback if shard uses a custom CraftGump ID
    if API.WaitForGump(0, 1.5):
        return 0
    return None


def train_inscription():
    if not should_train_skill("Inscription"):
        API.SysMsg("Skipping Inscription (not set to Up or already at cap).", 68)
        return

    current_insc = get_skill_value("Inscription")
    if current_insc < 40.0:
        API.SysMsg(f"Skipping Inscription (current skill {current_insc:.1f} is below 40.0).", 68)
        return

    bp_serial = get_backpack_serial()
    if not bp_serial:
        API.SysMsg("Could not locate player backpack for Inscription training.", 33)
        return

    res_bag = InscriptionResourcesBag
    pen_bag = InscriptionPenBag
    fin_bag = InscriptionFinishedBag

    # Open containers once so client caches their contents
    for bag in (bp_serial, res_bag, pen_bag, fin_bag):
        API.UseObject(bag)
        API.Pause(0.75)

    skill_cap = get_skill_cap("Inscription")
    last_scroll_name = None

    while should_train_skill("Inscription") and not API.Player.IsDead:
        while check_and_heal_allies():
            pass

        current_insc = get_skill_value("Inscription")
        if current_insc < INSCRIPTION_GATE_SWITCH_SKILL:
            scroll_name = "Recall"
            mana_cost = 11
            needed_reagents = (REAG_BLACK_PEARL, REAG_BLOODMOSS, REAG_MANDRAKE_ROOT)
            cat_btn, item_btn = RECALL_GUMP_BUTTONS
        else:
            scroll_name = "Gate Travel"
            mana_cost = 40
            needed_reagents = (REAG_BLACK_PEARL, REAG_BLOODMOSS, REAG_MANDRAKE_ROOT, REAG_SULFUROUS_ASH)
            cat_btn, item_btn = GATE_GUMP_BUTTONS

        if scroll_name != last_scroll_name:
            API.SysMsg(f"[Inscription] Crafting {scroll_name} scrolls (Inscription: {current_insc:.1f} / {skill_cap:.1f})", 66)
            last_scroll_name = scroll_name

        if not ensure_inscription_supplies(bp_serial, res_bag, pen_bag, fin_bag, needed_reagents):
            return

        meditate_if_needed(mana_cost)
        if check_and_heal_allies():
            continue

        gump_id = open_inscription_gump(bp_serial)
        if gump_id is None:
            API.SysMsg("Failed to open Inscription gump.", 33)
            API.Pause(1.5)
            continue

        if gump_id:
            API.ReplyGump(cat_btn, gump_id)
            if API.WaitForGump(gump_id, 2.0):
                API.ReplyGump(item_btn, gump_id)
        else:
            API.ReplyGump(cat_btn)
            if API.WaitForGump(0, 2.0):
                API.ReplyGump(item_btn)

        API.Pause(INSCRIPTION_CRAFT_DELAY)

    # Offload any remaining finished scrolls when done
    for scroll_gfx in (RECALL_SCROLL_GRAPHIC, GATE_SCROLL_GRAPHIC):
        leftover = API.FindType(scroll_gfx, bp_serial)
        if leftover:
            move_item_stack(get_item_serial(leftover), fin_bag)

    if not API.Player.IsDead:
        API.SysMsg(f"Inscription training finished! Current skill: {get_skill_value('Inscription'):.1f}", 65)


# ==========================================
# Stage 3: Necromancy Training
# ==========================================

def get_necro_spell_for_skill(necro_skill):
    """Selects the appropriate Necromancy spell, mana cost, and whether it requires a target."""
    for max_skill, spell_name, mana_cost, needs_target in NECRO_SPELL_TIERS:
        if necro_skill < max_skill:
            return spell_name, mana_cost, needs_target
    return NECRO_SPELL_TIERS[-1][1], NECRO_SPELL_TIERS[-1][2], NECRO_SPELL_TIERS[-1][3]


def cast_necro_training_spell(spell_name, mana_cost, needs_target):
    """Prioritizes healing, ensures mana, and casts Necromancy training spell (targeting guildmate if applicable)."""
    while check_and_heal_allies():
        pass

    meditate_if_needed(mana_cost)

    if check_and_heal_allies():
        return

    if API.HasTarget():
        API.CancelTarget()

    guildmate = find_nearest_guildmate() if needs_target else None

    API.CastSpell(spell_name)
    if needs_target and API.WaitForTarget(timeout=4.0):
        if guildmate is not None:
            API.Target(guildmate.Serial)
        else:
            API.TargetSelf()

    API.Pause(CAST_RECOVERY_SEC)


def train_necromancy():
    if not should_train_skill("Necromancy"):
        API.SysMsg("Skipping Necromancy (not set to Up or already at cap).", 68)
        return

    skill_cap = get_skill_cap("Necromancy")
    last_spell = None
    last_target_mode = None

    while should_train_skill("Necromancy") and not API.Player.IsDead:
        current_necro = get_skill_value("Necromancy")
        spell_name, mana_cost, needs_target = get_necro_spell_for_skill(current_necro)

        if needs_target:
            guildmate = find_nearest_guildmate()
            target_mode = f"Guildmate: {guildmate.Name}" if guildmate is not None else "Self"
        else:
            target_mode = "No Target / Self"

        if spell_name != last_spell or target_mode != last_target_mode:
            API.SysMsg(f"[Necromancy] Casting {spell_name} -> {target_mode} (Necro: {current_necro:.1f} / {skill_cap:.1f})", 66)
            last_spell = spell_name
            last_target_mode = target_mode

        cast_necro_training_spell(spell_name, mana_cost, needs_target)

    if not API.Player.IsDead:
        API.SysMsg(f"Necromancy training finished! Current skill: {get_skill_value('Necromancy'):.1f}", 65)


# ==========================================
# Stage 4: Evaluating Intelligence Training
# ==========================================

def train_evaluating_intelligence():
    if not should_train_skill("Evaluating Intelligence"):
        API.SysMsg("Skipping Evaluating Intelligence (not set to Up or already at cap).", 68)
        return

    skill_cap = get_skill_cap("Evaluating Intelligence")
    last_target_mode = None

    while should_train_skill("Evaluating Intelligence") and not API.Player.IsDead:
        while check_and_heal_allies():
            pass

        if API.HasTarget():
            API.CancelTarget()

        guildmate = find_nearest_guildmate()
        target_mode = f"Guildmate: {guildmate.Name}" if guildmate is not None else "Self"

        if target_mode != last_target_mode:
            current_ei = get_skill_value("Evaluating Intelligence")
            API.SysMsg(f"[Evaluating Intelligence] Targeting {target_mode} (EI: {current_ei:.1f} / {skill_cap:.1f})", 66)
            last_target_mode = target_mode

        API.UseSkill("Evaluating Intelligence")
        if API.WaitForTarget(timeout=4.0):
            if guildmate is not None:
                API.Target(guildmate.Serial)
            else:
                API.TargetSelf()

        API.Pause(ACTIVE_SKILL_COOLDOWN_SEC)

    if not API.Player.IsDead:
        API.SysMsg(f"Evaluating Intelligence training finished! Current skill: {get_skill_value('Evaluating Intelligence'):.1f}", 65)


# ==========================================
# Stage 5: Resisting Spells Cleanup
# ==========================================

def cast_resist_training_spell(spell_name, mana_cost):
    """Prioritizes healing, ensures mana, and casts a self-targeted spell to finish Resisting Spells."""
    while check_and_heal_allies():
        pass

    meditate_if_needed(mana_cost)

    if check_and_heal_allies():
        return

    if API.HasTarget():
        API.CancelTarget()

    API.CastSpell(spell_name)
    if API.WaitForTarget(timeout=4.0):
        API.TargetSelf()

    API.Pause(CAST_RECOVERY_SEC)


def train_resisting_spells():
    if not should_train_skill("Resisting Spells"):
        API.SysMsg("Skipping Resisting Spells cleanup (not set to Up or already at cap).", 68)
        return

    skill_cap = get_skill_cap("Resisting Spells")
    last_spell = None

    while should_train_skill("Resisting Spells") and not API.Player.IsDead:
        current_magery = get_skill_value("Magery")
        current_resist = get_skill_value("Resisting Spells")
        spell_name, mana_cost = get_spell_from_tiers(current_magery, RESIST_CLEANUP_TIERS)

        if spell_name != last_spell:
            API.SysMsg(f"[Resisting Spells Cleanup] Casting {spell_name} -> Self (Resist: {current_resist:.1f} / {skill_cap:.1f})", 66)
            last_spell = spell_name

        cast_resist_training_spell(spell_name, mana_cost)

    if not API.Player.IsDead:
        API.SysMsg(f"Resisting Spells training finished! Current skill: {get_skill_value('Resisting Spells'):.1f}", 65)


# ==========================================
# Stage 5: Provocation Training (before music - needs the instrument first)
# ==========================================

def train_provocation():
    if not should_train_skill("Provocation"):
        API.SysMsg("Skipping Provocation (not set to Up or already at cap).", 68)
        return

    skill_cap = get_skill_cap("Provocation")
    API.SysMsg(f"[Provocation] Starting training (Current: {get_skill_value('Provocation'):.1f} / {skill_cap:.1f})", 66)

    while should_train_skill("Provocation") and not API.Player.IsDead:
        while check_and_heal_allies():
            pass

        instrument_serial = find_instrument_serial()
        if not instrument_serial:
            API.SysMsg(f"No musical instrument found (Backpack: {get_backpack_serial()})! Stopping Provocation training.", 33)
            return

        # Provocation needs TWO different mobiles (self against self =
        # "You can't incite that!"). Wait for at least two in range.
        others = [m for m in API.GetAllMobiles(distance=10)
                  if int(getattr(m, "Serial", 0) or 0) != int(getattr(API.Player, "Serial", 0) or 0)
                  and str(getattr(m, "Notoriety", "")).lower() != "invulnerable"]
        if len(others) < 2:
            API.SysMsg(f"Provocation: need 2 mobiles in range (found {len(others)}), waiting...", 33)
            API.Pause(2.0)
            continue

        if API.HasTarget():
            API.CancelTarget()

        API.ClearJournal()
        API.UseSkill("Provocation")

        # Instrument prompt, then target first mob, then second mob.
        if API.WaitForTarget(timeout=2.0):
            if API.InJournal("What instrument shall you play?"):
                API.Target(instrument_serial)
                if not API.WaitForTarget(timeout=2.0):
                    API.Pause(ACTIVE_SKILL_COOLDOWN_SEC)
                    continue
            API.Target(others[0].Serial)
            if API.WaitForTarget(timeout=2.0):
                API.Target(others[1].Serial)

        API.Pause(ACTIVE_SKILL_COOLDOWN_SEC)

    if not API.Player.IsDead:
        API.SysMsg(f"Provocation training finished! Current skill: {get_skill_value('Provocation'):.1f}", 65)


# ==========================================
# Stage 6: Musicianship Training
# ==========================================

def train_musicianship():
    if not should_train_skill("Musicianship"):
        API.SysMsg("Skipping Musicianship (not set to Up or already at cap).", 68)
        return

    skill_cap = get_skill_cap("Musicianship")
    API.SysMsg(f"[Musicianship] Starting training (Current: {get_skill_value('Musicianship'):.1f} / {skill_cap:.1f})", 66)

    while should_train_skill("Musicianship") and not API.Player.IsDead:
        while check_and_heal_allies():
            pass

        instrument_serial = find_instrument_serial()
        API.SysMsg(f"[Musicianship] loop: skill={get_skill_value('Musicianship'):.1f} cap={get_skill_cap('Musicianship'):.1f} lock={str(getattr(API.GetSkill('Musicianship'), 'Lock', '?'))} instrument={instrument_serial}", 66)
        if not instrument_serial:
            API.SysMsg(f"No musical instrument found (Backpack: {get_backpack_serial()})! Stopping Musicianship training.", 33)
            return

        if API.HasTarget():
            API.CancelTarget()

        API.UseObject(instrument_serial)
        API.SysMsg(f"[Musicianship] Played instrument {instrument_serial} (skill {get_skill_value('Musicianship'):.1f})", 66)
        API.Pause(7.0)

    if not API.Player.IsDead:
        API.SysMsg(f"Musicianship training finished! Current skill: {get_skill_value('Musicianship'):.1f}", 65)


# ==========================================
# Stage 7: Peacemaking Training
# ==========================================

def train_peacemaking():
    if not should_train_skill("Peacemaking"):
        API.SysMsg("Skipping Peacemaking (not set to Up or already at cap).", 68)
        return

    skill_cap = get_skill_cap("Peacemaking")
    API.SysMsg(f"[Peacemaking] Starting area-peace training on Self (Current: {get_skill_value('Peacemaking'):.1f} / {skill_cap:.1f})", 66)

    while should_train_skill("Peacemaking") and not API.Player.IsDead:
        while check_and_heal_allies():
            pass

        instrument_serial = find_instrument_serial()
        if not instrument_serial:
            API.SysMsg(f"No musical instrument found (Backpack: {get_backpack_serial()})! Stopping Peacemaking training.", 33)
            return

        if API.HasTarget():
            API.CancelTarget()

        API.ClearJournal()
        API.UseSkill("Peacemaking")

        # Handle initial instrument prompt if the server hasn't bound an instrument yet
        if API.WaitForTarget(timeout=2.0):
            if API.InJournal("What instrument shall you play?"):
                API.Target(instrument_serial)
                if API.WaitForTarget(timeout=2.0):
                    API.TargetSelf()
            else:
                API.TargetSelf()

        API.Pause(ACTIVE_SKILL_COOLDOWN_SEC)

    if not API.Player.IsDead:
        API.SysMsg(f"Peacemaking training finished! Current skill: {get_skill_value('Peacemaking'):.1f}", 65)


# ==========================================
# Shared Helpers for the New Stages
# ==========================================

def _is_pet_name(name):
    """UO pet naming convention (same as Functions.RememberPet): default 'Tamed ...' /
    '(tamed)' / 'a pet', or the '<CharName> <Type>' rename convention (e.g. 'Defoe Hiryu').
    TazUO mobile objects expose no IsRenamable flag, so naming is the only reliable test."""
    n = str(name or "").strip().lower()
    if not n:
        return False
    if "tamed" in n or "a pet" in n:
        return True
    pname = str(getattr(API.Player, "Name", "")).strip().lower()
    if not pname:
        return False
    return n == pname or n.startswith(pname + " ")   # exact char name (taming-stage rename) OR '<CharName> <Type>'


def find_nearby_pet(max_range=HEAL_RANGE):
    """Finds the nearest nearby pet (identified by UO naming convention) for Animal Lore targets."""
    pets = []
    try:
        mobiles = API.GetAllMobiles()
    except Exception:
        return None
    if not mobiles:
        return None
    for mob in mobiles:
        try:
            if not mob or mob.Serial == API.Player.Serial or mob.IsDead:
                continue
            if not _is_pet_name(getattr(mob, "Name", "")):
                continue
            if mob.Distance > max_range:
                continue
            pets.append(mob)
        except Exception:
            continue
    if not pets:
        return None
    pets.sort(key=lambda m: m.Distance)
    return pets[0]


def find_ally_pet(dead=None, max_range=HEAL_RANGE):
    """Finds the nearest allied pet (own or a guildmate's pet) within range, for Veterinary training.

    dead=None : any pet (alive or dead)
    dead=False: hurt but ALIVE pets only (0 < Hits < HitsMax)
    dead=True : dead pets only

    Pet test: ally notoriety + (UO pet naming convention OR animal mobile graphic).
    Player characters have humanoid graphics that never match ANIMAL_LORE_BODY_IDS,
    so guildmates themselves are excluded.
    """
    try:
        mobiles = API.GetAllMobiles()
    except Exception:
        return None
    if not mobiles:
        return None

    matches = []
    for mob in mobiles:
        try:
            if not mob or mob.Serial == API.Player.Serial:
                continue
            if mob.Distance > max_range:
                continue
            notoriety = str(getattr(mob, "Notoriety", "")).lower()
            if notoriety not in ("ally", "2", "green"):
                continue
            is_pet = _is_pet_name(getattr(mob, "Name", "")) or (
                getattr(mob, "Graphic", None) in ANIMAL_LORE_BODY_IDS)
            if not is_pet:
                continue
            is_dead = bool(getattr(mob, "IsDead", False))
            if dead is True and not is_dead:
                continue
            if dead is False:
                if is_dead:
                    continue
                hits = getattr(mob, "Hits", None)
                hits_max = getattr(mob, "HitsMax", None) or 0
                if hits is None or hits_max <= 0 or hits >= hits_max:
                    continue        # alive but not hurt
            matches.append(mob)
        except Exception:
            continue
    if not matches:
        return None
    matches.sort(key=lambda m: m.Distance)
    return matches[0]


def find_bandage_serial():
    """Finds a Bandage in the backpack (falls back to anywhere nearby)."""
    bp_serial = get_backpack_serial()
    bandage = API.FindType(BANDAGE_GRAPHIC, bp_serial) if bp_serial else None
    if not bandage:
        bandage = API.FindType(BANDAGE_GRAPHIC)
    return get_item_serial(bandage)


def find_nearest_animal(max_range=ANIMAL_LORE_RANGE):
    """Finds the nearest animal - by mobile graphic first (rename-proof, so it works for
    renamed pets like 'Defoe Hiryu'), then by name keyword substring."""
    try:
        mobiles = API.GetAllMobiles()
    except Exception:
        return None
    if not mobiles:
        return None

    def _is_animal_in_range(mob):
        try:
            if not mob or mob.Serial == API.Player.Serial or mob.IsDead:
                return False
            if mob.Distance > max_range:
                return False
            graphic = getattr(mob, "Graphic", None)
            if graphic in ANIMAL_LORE_BODY_IDS:
                return True
            name = (getattr(mob, "Name", "") or "").lower()
            return any(a in name for a in ANIMAL_LORE_NAMES)
        except Exception:
            return False

    matches = [m for m in mobiles if _is_animal_in_range(m)]
    if not matches:
        return None
    matches.sort(key=lambda m: m.Distance)
    return matches[0]


def find_poison_vial_serial():
    """Finds a reusable Poison Vial in the backpack (vials are not consumed on use)."""
    bp_serial = get_backpack_serial()
    vial = API.FindType(POISON_VIAL_GRAPHIC, bp_serial) if bp_serial else None
    if not vial:
        vial = API.FindType(POISON_VIAL_GRAPHIC)
    return get_item_serial(vial)


def cast_named_spell(name, mana_cost=0, prefer_guildmate=False):
    """Casts a spell or Bushido/Ninjitsu move by name and handles the target prompt.
    Prefers the nearest guildmate when prefer_guildmate is set, otherwise targets self."""
    while check_and_heal_allies():
        pass

    if mana_cost:
        meditate_if_needed(mana_cost)
        if check_and_heal_allies():
            return False

    if API.HasTarget():
        API.CancelTarget()

    API.CastSpell(name)
    if API.WaitForTarget(timeout=4.0):
        serial = None
        if prefer_guildmate:
            guildmate = find_nearest_guildmate()
            serial = guildmate.Serial if guildmate is not None else None
        if serial:
            API.Target(serial)
        else:
            API.TargetSelf()

    return True


def use_targeted_skill(skill_name, target_mob=None, expects_target=True):
    """Uses an active skill (Anatomy / Animal Lore / Focus / Hiding ...) and targets
    the given mobile, a nearby guildmate/pet fallback, or self as last resort."""
    if API.HasTarget():
        API.CancelTarget()

    API.UseSkill(skill_name)
    if not expects_target:
        return

    if API.WaitForTarget(timeout=4.0):
        serial = None
        if target_mob is not None:
            serial = target_mob.Serial
        else:
            fallback = find_nearest_guildmate() or find_nearby_pet()
            serial = fallback.Serial if fallback is not None else None
        if serial:
            API.Target(serial)
        else:
            API.TargetSelf()


def find_item_serial_by_graphics(graphics, container_serial=None):
    """Returns the serial of the first item from the graphic list found in the backpack."""
    bp = container_serial or get_backpack_serial()
    for g in graphics:
        item = API.FindType(g, bp) if bp else None
        if not item and container_serial is None:
            item = API.FindType(g)
        serial = get_item_serial(item)
        if serial:
            return serial
    return None


def find_nearby_undead(max_range=HEAL_RANGE):
    """Finds the nearest undead mobile (skeleton pet or corpse) for Spirit Speak."""
    try:
        mobiles = API.GetAllMobiles()
    except Exception:
        return None
    if not mobiles:
        return None
    best = None
    for mob in mobiles:
        try:
            if not mob or mob.Serial == API.Player.Serial:
                continue
            if not getattr(mob, "IsUndead", False):
                continue
            if mob.Distance > max_range:
                continue
            if best is None or mob.Distance < best.Distance:
                best = mob
        except Exception:
            continue
    return best


# ==========================================
# Stage 8: Spellweaving Training (also trains Resisting Spells)
# ==========================================

def get_spellweaving_book_spells():
    """Finds the Book of Spellweaving (backpack first, then nearby ground) and
    returns the names of the spells scribed into it. Empty list = no book."""
    for container in (get_backpack_serial(), None):
        try:
            books = API.FindTypeAll(0x0F9C, container) if container else API.FindTypeAll(0x0F9C)
        except Exception:
            continue
        for book in books or []:
            try:
                if "Spellweaving" not in (book.Name or ""):
                    continue
                spells = API.GetSpellsInSpellbook(get_item_serial(book))
                if spells:
                    return list(spells)
            except Exception:
                continue
    return []


def train_spellweaving():
    if not should_train_skill("Spellweaving"):
        API.SysMsg("Skipping Spellweaving (not set to Up or already at cap).", 68)
        return

    # The Book of Spellweaving is only earned via the Arcanist quest, so skip
    # gracefully until it exists with training spells scribed in it.
    known = get_spellweaving_book_spells()
    if not known:
        API.SysMsg("[Spellweaving] No Book of Spellweaving found (Arcanist quest not done?). Skipping.", 68)
        return

    tiers = [(m, n, c) for m, n, c in SPELLWEAVING_TIERS if n in known]
    if not tiers:
        API.SysMsg(f"[Spellweaving] Book has no training spells scribed yet ({', '.join(known)}). Skipping.", 68)
        return

    skill_cap = get_skill_cap("Spellweaving")
    last_spell = None

    while should_train_skill("Spellweaving") and not API.Player.IsDead:
        current_sw = get_skill_value("Spellweaving")
        spell_name, mana_cost = get_spell_from_tiers(current_sw, tiers)

        if spell_name != last_spell:
            API.SysMsg(f"[Spellweaving] Casting {spell_name} -> Self (SW: {current_sw:.1f} / {skill_cap:.1f})", 66)
            last_spell = spell_name

        cast_named_spell(spell_name, mana_cost)
        API.Pause(CAST_RECOVERY_SEC)

    if not API.Player.IsDead:
        API.SysMsg(f"Spellweaving training finished! Current skill: {get_skill_value('Spellweaving'):.1f}", 65)


# ==========================================
# Stage 9: Chivalry Training
# ==========================================

def _chivalry_spell_for_skill(chiv_skill):
    """Picks the home-safe Chivalry spell for the current skill (first tier above it)."""
    for max_skill, name, mana in CHIVALRY_TIERS:
        if chiv_skill < max_skill:
            return name, mana
    return CHIVALRY_TIERS[-1][1], CHIVALRY_TIERS[-1][2]


def train_chivalry():
    if not should_train_skill("Chivalry"):
        API.SysMsg("Skipping Chivalry (not set to Up or already at cap).", 68)
        return

    skill_cap = get_skill_cap("Chivalry")
    API.SysMsg(f"[Chivalry] Casting home-safe spells (needs Book of Chivalry in backpack). Skill: {get_skill_value('Chivalry'):.1f} / {skill_cap:.1f}", 66)

    # Consecrate Weapon needs a weapon in hand - equip one from the backpack if found
    weapon_serial = find_item_serial_by_graphics(ARMS_LORE_WEAPON_GRAPHICS)
    if weapon_serial:
        API.UseObject(weapon_serial)
        API.Pause(1.0)

    warned_ns = False
    while should_train_skill("Chivalry") and not API.Player.IsDead:
        spell_name, mana_cost = _chivalry_spell_for_skill(get_skill_value("Chivalry"))
        if spell_name == "Noble Sacrifice" and not warned_ns:
            API.SysMsg("[Chivalry] Noble Sacrifice drops your HP/Mana/Stam to 1 when it heals someone nearby - keep a guildmate close or expect self-heals.", 68)
            warned_ns = True

        check_and_heal_allies()
        meditate_if_needed(mana_cost)
        cast_named_spell(spell_name, mana_cost)
        API.Pause(CAST_RECOVERY_SEC)

    if not API.Player.IsDead:
        API.SysMsg(f"Chivalry training finished! Current skill: {get_skill_value('Chivalry'):.1f}", 65)



# ==========================================
# Stage 10: Healing Training (Cure on Self/Guildmate)
# ==========================================

def train_healing():
    if not should_train_skill("Healing"):
        API.SysMsg("Skipping Healing (not set to Up or already at cap).", 68)
        return

    skill_cap = get_skill_cap("Healing")
    last_target_mode = None

    while should_train_skill("Healing") and not API.Player.IsDead:
        guildmate = find_nearest_guildmate()
        target_mode = f"Guildmate: {guildmate.Name}" if guildmate is not None else "Self"

        if target_mode != last_target_mode:
            API.SysMsg(f"[Healing] Casting Cure -> {target_mode} (Healing: {get_skill_value('Healing'):.1f} / {skill_cap:.1f})", 66)
            last_target_mode = target_mode

        cast_named_spell("Cure", 6, prefer_guildmate=guildmate is not None)
        API.Pause(CAST_RECOVERY_SEC)

    if not API.Player.IsDead:
        API.SysMsg(f"Healing training finished! Current skill: {get_skill_value('Healing'):.1f}", 65)


# ==========================================
# Stage 11: Bushido Training (self-safe moves only, no enemy needed)
# ==========================================

def train_bushido():
    if not should_train_skill("Bushido"):
        API.SysMsg("Skipping Bushido (not set to Up or already at cap).", 68)
        return

    if get_skill_value("Bushido") < 30.0:
        API.SysMsg("[Bushido] Below 30 - only an NPC Samurai trainer can raise it. Skipping.", 68)
        return

    API.SysMsg(f"[Bushido] Training by tier (Confidence/Counter Attack/Evasion/Momentum Strike). Skill: {get_skill_value('Bushido'):.1f} / {get_skill_cap('Bushido'):.1f}", 66)

    while should_train_skill("Bushido") and not API.Player.IsDead:
        skill = get_skill_value("Bushido")
        move_name, cooldown = None, MOVE_COOLDOWN_SEC
        for low, high, name, cd in BUSHIDO_TIERS:
            if low <= skill < high:
                move_name, cooldown = name, cd
                break
        if move_name is None:  # past the last tier (e.g. 120+)
            move_name, cooldown = "Momentum Strike", MOVE_COOLDOWN_SEC

        cast_named_spell(move_name, 0)
        API.Pause(cooldown)

    if not API.Player.IsDead:
        API.SysMsg(f"Bushido training finished! Current skill: {get_skill_value('Bushido'):.1f}", 65)


# ==========================================
# Stage 12: Ninjitsu Training (self-safe moves only, no enemy needed)
# ==========================================

def train_ninjitsu():
    if not should_train_skill("Ninjitsu"):
        API.SysMsg("Skipping Ninjitsu (not set to Up or already at cap).", 68)
        return

    skill_cap = get_skill_cap("Ninjitsu")
    API.SysMsg(f"[Ninjitsu] Cycling {', '.join(NINJITSU_SELF_MOVES)} (no enemy needed). Skill: {get_skill_value('Ninjitsu'):.1f} / {skill_cap:.1f}", 66)

    move_index = 0
    while should_train_skill("Ninjitsu") and not API.Player.IsDead:
        move_name = NINJITSU_SELF_MOVES[move_index % len(NINJITSU_SELF_MOVES)]
        move_index += 1

        cast_named_spell(move_name, 0)
        API.Pause(MOVE_COOLDOWN_SEC)

    if not API.Player.IsDead:
        API.SysMsg(f"Ninjitsu training finished! Current skill: {get_skill_value('Ninjitsu'):.1f}", 65)


# ==========================================
# Stage 13: Anatomy Training (target Self/Guildmate/Pet)
# ==========================================

def train_anatomy():
    if not should_train_skill("Anatomy"):
        API.SysMsg("Skipping Anatomy (not set to Up or already at cap).", 68)
        return

    skill_cap = get_skill_cap("Anatomy")
    API.SysMsg(f"[Anatomy] Examining targets. Skill: {get_skill_value('Anatomy'):.1f} / {skill_cap:.1f}", 66)

    while should_train_skill("Anatomy") and not API.Player.IsDead:
        use_targeted_skill("Anatomy")
        API.Pause(ACTIVE_SKILL_COOLDOWN_SEC)

    if not API.Player.IsDead:
        API.SysMsg(f"Anatomy training finished! Current skill: {get_skill_value('Anatomy'):.1f}", 65)


# ==========================================
# Stage 15: Animal Lore Training (needs a pet nearby)
# ==========================================

def train_animal_lore():
    if not should_train_skill("Animal Lore"):
        API.SysMsg("Skipping Animal Lore (not set to Up or already at cap).", 68)
        return

    skill_cap = get_skill_cap("Animal Lore")
    API.SysMsg(f"[Animal Lore] Skill: {get_skill_value('Animal Lore'):.1f} / {skill_cap:.1f}", 66)

    announced_serial = None
    while should_train_skill("Animal Lore") and not API.Player.IsDead:
        animal = find_nearest_animal()
        if animal is None:
            # Still set to Up and below cap - wait for an animal instead of moving on
            API.SysMsg("Animal Lore: no animal in range, waiting...", 68)
            API.Pause(TARGET_RETRY_WAIT_SEC)
            continue

        if animal.Serial != announced_serial:
            API.SysMsg(f"[Animal Lore] Loring {animal.Name} (0x{animal.Serial:08X}).", 66)
            announced_serial = animal.Serial

        # Recorded fast loop: use the skill, brief pause for the target prompt, click the animal.
        if API.HasTarget():
            API.CancelTarget()
        API.UseSkill("Animal Lore")
        API.Pause(ANIMAL_LORE_TARGET_WAIT)
        API.Target(animal.Serial)

    if not API.Player.IsDead:
        API.SysMsg(f"Animal Lore training finished! Current skill: {get_skill_value('Animal Lore'):.1f}", 65)


def train_archery():
    # Shooting trains BOTH Archery and Tactics - the stage only ends when each is at cap (or no longer set to Up)
    if not should_train_skill("Archery") and not should_train_skill("Tactics"):
        API.SysMsg("Skipping Archery (Archery and Tactics both not set to Up or already at cap).", 68)
        return

    API.SysMsg(
        f"[Archery] Archery: {get_skill_value('Archery'):.1f}/{get_skill_cap('Archery'):.1f}, "
        f"Tactics: {get_skill_value('Tactics'):.1f}/{get_skill_cap('Tactics'):.1f}", 66)

    announced = False
    archery_done_announced = False
    while (should_train_skill("Archery") or should_train_skill("Tactics")) and not API.Player.IsDead:
        if not should_train_skill("Archery") and not archery_done_announced:
            API.SysMsg("[Archery] Archery at cap - continuing to train Tactics.", 66)
            archery_done_announced = True
        criminal = API.NearestMobile([API.Notoriety.Criminal], ARCHERY_RANGE)
        if criminal is None:
            # Still set to Up and below cap - wait for a criminal instead of moving on
            API.SysMsg("Archery: no criminal in range, waiting...", 68)
            API.Pause(TARGET_RETRY_WAIT_SEC)
            continue

        if not announced:
            API.SysMsg(f"[Archery] Shooting {criminal.Name} (0x{criminal.Serial:08X}).", 66)
            announced = True

        # The criminal fights back - keep HP up (self-heal below 70%)
        check_and_heal_allies()

        if API.HasTarget():
            API.CancelTarget()
        API.Attack(criminal.Serial)
        API.Pause(ARCHERY_SHOT_COOLDOWN_SEC)

    if not API.Player.IsDead:
        API.SysMsg(
            f"Archery training finished! Archery: {get_skill_value('Archery'):.1f}, "
            f"Tactics: {get_skill_value('Tactics'):.1f}", 65)


# ==========================================
# Stage 16: Poisoning Training (Poison Vial on Self)
# ==========================================

def train_poisoning():
    if not should_train_skill("Poisoning"):
        API.SysMsg("Skipping Poisoning (not set to Up or already at cap).", 68)
        return

    vial_serial = find_poison_vial_serial()
    if not vial_serial:
        API.SysMsg("Skipping Poisoning (no Poison Vial found in backpack).", 68)
        return

    skill_cap = get_skill_cap("Poisoning")
    API.SysMsg(f"[Poisoning] Dosing self with the poison vial. Skill: {get_skill_value('Poisoning'):.1f} / {skill_cap:.1f}", 66)

    while should_train_skill("Poisoning") and not API.Player.IsDead:
        # Clean up any lingering poison on allies (including us) first.
        while check_and_heal_allies():
            pass

        if API.HasTarget():
            API.CancelTarget()

        API.UseObject(vial_serial)
        if API.WaitForTarget(timeout=4.0):
            API.TargetSelf()

        API.Pause(ACTIVE_SKILL_COOLDOWN_SEC)

    if not API.Player.IsDead:
        API.SysMsg(f"Poisoning training finished! Current skill: {get_skill_value('Poisoning'):.1f}", 65)


# ==========================================
# Stage 17: Focus Training (self-cast)
# ==========================================

def train_focus():
    if not should_train_skill("Focus"):
        API.SysMsg("Skipping Focus (not set to Up or already at cap).", 68)
        return

    skill_cap = get_skill_cap("Focus")
    API.SysMsg(f"[Focus] Casting Focus on self. Skill: {get_skill_value('Focus'):.1f} / {skill_cap:.1f}", 66)

    while should_train_skill("Focus") and not API.Player.IsDead:
        use_targeted_skill("Focus")
        API.Pause(ACTIVE_SKILL_COOLDOWN_SEC)

    if not API.Player.IsDead:
        API.SysMsg(f"Focus training finished! Current skill: {get_skill_value('Focus'):.1f}", 65)


# ==========================================
# Stage 18: Detect Hidden Training
# ==========================================

def train_detect_hidden():
    if not should_train_skill("Detect Hidden"):
        API.SysMsg("Skipping Detect Hidden (not set to Up or already at cap).", 68)
        return

    skill_cap = get_skill_cap("Detect Hidden")
    API.SysMsg(f"[Detect Hidden] Scanning for hidden mobiles. Skill: {get_skill_value('Detect Hidden'):.1f} / {skill_cap:.1f}", 66)

    while should_train_skill("Detect Hidden") and not API.Player.IsDead:
        API.UseSkill("Detect Hidden")
        API.Pause(ACTIVE_SKILL_COOLDOWN_SEC)

    if not API.Player.IsDead:
        API.SysMsg(f"Detect Hidden training finished! Current skill: {get_skill_value('Detect Hidden'):.1f}", 65)


# ==========================================
# Stage 19: Hiding Training (hide, then cast Clumsy on self to break stealth)
# ==========================================

def train_hiding():
    if not should_train_skill("Hiding"):
        API.SysMsg("Skipping Hiding (not set to Up or already at cap).", 68)
        return

    skill_cap = get_skill_cap("Hiding")
    API.SysMsg(f"[Hiding] Hiding each round; casting Clumsy on self to break stealth so the next Hide re-rolls. Skill: {get_skill_value('Hiding'):.1f} / {skill_cap:.1f}", 66)

    while should_train_skill("Hiding") and not API.Player.IsDead:
        use_targeted_skill("Hiding", expects_target=False)
        API.Pause(3.0)                    # wait for the hide to take effect
        cast_named_spell("Clumsy", 4)     # casting reveals us -> next Hide is a fresh roll
        API.Pause(6.0)

    if not API.Player.IsDead:
        API.SysMsg(f"Hiding training finished! Current skill: {get_skill_value('Hiding'):.1f}", 65)


# ==========================================
# Stage 21: Meditation Skill Training (time-boxed, passive)
# ==========================================

def train_meditation_skill():
    """The Meditation skill itself trains slowly from meditating. This stage is time-boxed so it
    never blocks the other stages; any meditation done in meditate_if_needed also counts."""
    if not should_train_skill("Meditation"):
        API.SysMsg("Skipping Meditation (not set to Up or already at cap).", 68)
        return

    skill_cap = get_skill_cap("Meditation")
    start_time = time.time()
    API.SysMsg(f"[Meditation] Holding meditation for up to {int(MEDITATION_STAGE_MINUTES)} min. Skill: {get_skill_value('Meditation'):.1f} / {skill_cap:.1f}", 66)

    API.ClearJournal()
    API.UseSkill("Meditation")
    meditating = True

    while should_train_skill("Meditation") and not API.Player.IsDead:
        if time.time() - start_time >= MEDITATION_STAGE_MINUTES * 60.0:
            break

        # Heal allies (including us) when needed; casting interrupts meditation.
        if anyone_needs_heal() and API.Player.Mana >= 6:
            check_and_heal_allies()
            meditating = False
            API.Pause(CAST_RECOVERY_SEC)

        if not meditating or API.InJournalAny(["You cannot focus your concentration", "You stop meditating"]):
            API.ClearJournal()
            API.Pause(MEDITATION_RETRY_SEC)
            if not should_train_skill("Meditation") or API.Player.IsDead:
                break
            API.UseSkill("Meditation")
            meditating = True

        API.Pause(5.0)

    if not API.Player.IsDead:
        API.SysMsg(f"Meditation stage finished. Current skill: {get_skill_value('Meditation'):.1f}", 65)


# ==========================================
# Stage 22: Veterinary Training (bandage ally pets)
# ==========================================

def train_veterinary():
    if not should_train_skill("Veterinary"):
        API.SysMsg("Skipping Veterinary (not set to Up or already at cap).", 68)
        return

    skill_cap = get_skill_cap("Veterinary")
    API.SysMsg(f"[Veterinary] Bandaging ally pets. Skill: {get_skill_value('Veterinary'):.1f} / {skill_cap:.1f}", 66)

    # Tell the poison assistant to stand down once Vet reaches 80.0
    # (also covers restarting this stage when already at/above 80).
    poison_stop_sent = get_skill_value("Veterinary") >= VET_STOP_POISON_SKILL
    if poison_stop_sent:
        API.GuildMsg(VET_STOP_POISON_MSG)

    while should_train_skill("Veterinary") and not API.Player.IsDead:
        if not poison_stop_sent and get_skill_value("Veterinary") >= VET_STOP_POISON_SKILL:
            poison_stop_sent = True
            API.SysMsg(f"[Veterinary] Reached {VET_STOP_POISON_SKILL:.1f} - telling the guild to stop poisoning pets.", 68)
            API.GuildMsg(VET_STOP_POISON_MSG)

        # Skill split (per user): below 80 bandage hurt-but-alive pets;
        # at/above 80 bandage dead pets.
        want_dead = get_skill_value("Veterinary") >= VET_DEAD_SKILL_THRESHOLD
        pet = find_ally_pet(dead=True if want_dead else False)
        if pet is None:
            mode = "dead" if want_dead else "hurt but alive"
            API.SysMsg(f"Veterinary: no {mode} ally pet in range, waiting...", 68)
            API.Pause(TARGET_RETRY_WAIT_SEC)
            continue

        bandage = find_bandage_serial()
        if bandage is None:
            API.SysMsg("Veterinary: no bandages in backpack, waiting...", 68)
            API.Pause(TARGET_RETRY_WAIT_SEC)
            continue

        # Recorded working sequence: use the bandage item, wait for the
        # target cursor, then click the pet by serial (WaitForTarget proved
        # unreliable in this client, same fix as Animal Lore).
        if API.HasTarget():
            API.CancelTarget()
        API.ClearJournal()
        API.UseObject(bandage)
        API.Pause(VET_BANDAGE_TARGET_WAIT)
        API.Target(pet.Serial)

        # Reapply as soon as the client reports the bandage result, instead of
        # waiting out the fixed 10.5s cooldown. Falls back to the timeout if no
        # result line shows up (missed journal entry, lag, etc.).
        result_start = time.time()
        while not API.Player.IsDead:
            if API.StopRequested:
                return
            if API.InJournalAny(VET_BANDAGE_RESULT_KEYWORDS, clearMatches=True):
                # Result seen: pad out the rest of the fixed 2s Vet timer
                # before re-applying (timeout path needs no pad - 8s already passed).
                API.Pause(VET_BANDAGE_REAPPLY_DELAY)
                break
            if time.time() - result_start >= VET_BANDAGE_RESULT_TIMEOUT:
                break
            API.Pause(VET_BANDAGE_POLL_SEC)

    if not API.Player.IsDead:
        API.SysMsg(f"Veterinary training finished! Current skill: {get_skill_value('Veterinary'):.1f}", 65)


# ==========================================
# Stage 23: Spirit Speak Training (plain skill use, no target needed)
# ==========================================

def train_spirit_speak():
    if not should_train_skill("Spirit Speak"):
        API.SysMsg("Skipping Spirit Speak (not set to Up or already at cap).", 68)
        return

    skill_cap = get_skill_cap("Spirit Speak")
    API.SysMsg(f"[Spirit Speak] Using Skill. Skill: {get_skill_value('Spirit Speak'):.1f} / {skill_cap:.1f}", 66)

    while should_train_skill("Spirit Speak") and not API.Player.IsDead:
        meditate_if_needed(SPIRIT_SPEAK_MANA)
        check_and_heal_allies()
        if API.Player.IsDead:
            break
        # Trained by simply repeating the skill - no target (per recorded script)
        API.UseSkill("Spirit Speak")
        API.Pause(ACTIVE_SKILL_COOLDOWN_SEC)

    if not API.Player.IsDead:
        API.SysMsg(f"Spirit Speak training finished! Current skill: {get_skill_value('Spirit Speak'):.1f}", 65)


# ==========================================
# Stage 24: Camping Training (self-cast active skill)
# ==========================================

def train_camping():
    if not should_train_skill("Camping"):
        API.SysMsg("Skipping Camping (not set to Up or already at cap).", 68)
        return

    skill_cap = get_skill_cap("Camping")
    API.SysMsg(f"[Camping] Using Camping on self. Skill: {get_skill_value('Camping'):.1f} / {skill_cap:.1f}", 66)

    while should_train_skill("Camping") and not API.Player.IsDead:
        if API.HasTarget():
            API.CancelTarget()
        API.UseSkill("Camping")
        if API.WaitForTarget(timeout=4.0):
            API.TargetSelf()
        API.Pause(ACTIVE_SKILL_COOLDOWN_SEC)

    if not API.Player.IsDead:
        API.SysMsg(f"Camping training finished! Current skill: {get_skill_value('Camping'):.1f}", 65)


# ==========================================
# Stage 25: Taste Identification Training (use on food in the backpack)
# ==========================================

def train_taste_identification():
    if not should_train_skill("Taste Identification"):
        API.SysMsg("Skipping Taste Identification (not set to Up or already at cap).", 68)
        return

    food_serial = find_item_serial_by_graphics(TASTE_ID_FOOD_GRAPHICS)
    if not food_serial:
        API.SysMsg("Skipping Taste Identification (no food/drink in backpack - add bread, water or fruit).", 68)
        return

    skill_cap = get_skill_cap("Taste Identification")
    API.SysMsg(f"[Taste ID] Tasting items. Skill: {get_skill_value('Taste Identification'):.1f} / {skill_cap:.1f}", 66)

    while should_train_skill("Taste Identification") and not API.Player.IsDead:
        if API.HasTarget():
            API.CancelTarget()
        API.UseSkill("Taste Identification")
        if API.WaitForTarget(timeout=4.0):
            API.Target(food_serial)
        API.Pause(ACTIVE_SKILL_COOLDOWN_SEC)

    if not API.Player.IsDead:
        API.SysMsg(f"Taste Identification training finished! Current skill: {get_skill_value('Taste Identification'):.1f}", 65)


# ==========================================
# Stage 26: Arms Lore Training (examine a weapon/shield in the backpack)
# ==========================================

def train_arms_lore():
    if not should_train_skill("Arms Lore"):
        API.SysMsg("Skipping Arms Lore (not set to Up or already at cap).", 68)
        return

    weapon_serial = find_item_serial_by_graphics(ARMS_LORE_WEAPON_GRAPHICS)
    if not weapon_serial:
        API.SysMsg("Skipping Arms Lore (no weapon/shield in backpack - add one or extend ARMS_LORE_WEAPON_GRAPHICS).", 68)
        return

    skill_cap = get_skill_cap("Arms Lore")
    API.SysMsg(f"[Arms Lore] Examining weapons. Skill: {get_skill_value('Arms Lore'):.1f} / {skill_cap:.1f}", 66)

    while should_train_skill("Arms Lore") and not API.Player.IsDead:
        if API.HasTarget():
            API.CancelTarget()
        API.UseSkill("Arms Lore")
        if API.WaitForTarget(timeout=4.0):
            API.Target(weapon_serial)
        API.Pause(ACTIVE_SKILL_COOLDOWN_SEC)

    if not API.Player.IsDead:
        API.SysMsg(f"Arms Lore training finished! Current skill: {get_skill_value('Arms Lore'):.1f}", 65)


# ==========================================
# Stage 27: Lockpicking Training (pick a padlock from the backpack)
# ==========================================

def train_lockpicking():
    if not should_train_skill("Lockpicking"):
        API.SysMsg("Skipping Lockpicking (not set to Up or already at cap).", 68)
        return

    lock_serial = find_item_serial_by_graphics([PADLOCK_GRAPHIC])
    if not lock_serial:
        API.SysMsg("Skipping Lockpicking (no padlock in backpack - add a Padlock item, graphic 0x1BBF).", 68)
        return

    skill_cap = get_skill_cap("Lockpicking")
    API.SysMsg(f"[Lockpicking] Picking padlocks. Skill: {get_skill_value('Lockpicking'):.1f} / {skill_cap:.1f}", 66)

    while should_train_skill("Lockpicking") and not API.Player.IsDead:
        if API.HasTarget():
            API.CancelTarget()
        API.UseSkill("Lockpicking")
        if API.WaitForTarget(timeout=4.0):
            API.Target(lock_serial)
        API.Pause(ACTIVE_SKILL_COOLDOWN_SEC)

    if not API.Player.IsDead:
        API.SysMsg(f"Lockpicking training finished! Current skill: {get_skill_value('Lockpicking'):.1f}", 65)


# ==========================================
# Stage 28: Remove Trap Training (place & remove a snare at home)
# ==========================================

def train_remove_trap():
    if not should_train_skill("Remove Trap"):
        API.SysMsg("Skipping Remove Trap (not set to Up or already at cap).", 68)
        return

    trap_serial = find_item_serial_by_graphics([SNARE_GRAPHIC])
    if not trap_serial:
        API.SysMsg("Skipping Remove Trap (no Snare in backpack - add a Snare item, graphic 0x1EDB).", 68)
        return

    skill_cap = get_skill_cap("Remove Trap")
    API.SysMsg(f"[Remove Trap] Placing and removing a snare at home. Skill: {get_skill_value('Remove Trap'):.1f} / {skill_cap:.1f}", 66)

    missing_cycles = 0
    while should_train_skill("Remove Trap") and not API.Player.IsDead:
        # The snare must be in the backpack to place it; if it is stuck on the ground, wait briefly then bail.
        trap_serial = find_item_serial_by_graphics([SNARE_GRAPHIC])
        if not trap_serial:
            missing_cycles += 1
            if missing_cycles >= REMOVE_TRAP_MAX_MISSING_CYCLES:
                API.SysMsg("Remove Trap: snare did not return to the backpack - pick it up manually and re-run.", 33)
                return
            API.Pause(2.0)
            continue
        missing_cycles = 0

        # Place the snare on the ground (it keeps its serial while placed)
        if API.HasTarget():
            API.CancelTarget()
        API.UseObject(trap_serial)
        API.Pause(REMOVE_TRAP_SETTLE_SEC)

        # Remove it with the skill - trains Remove Trap and returns the snare to the backpack
        if API.HasTarget():
            API.CancelTarget()
        API.UseSkill("Remove Trap")
        if API.WaitForTarget(timeout=4.0):
            API.Target(trap_serial)
        API.Pause(REMOVE_TRAP_RETURN_WAIT_SEC)

    if not API.Player.IsDead:
        API.SysMsg(f"Remove Trap training finished! Current skill: {get_skill_value('Remove Trap'):.1f}", 65)


# ==========================================
# Stage 29: Stealth Training (hide, then walk while hidden)
# ==========================================

def train_stealth():
    if not should_train_skill("Stealth"):
        API.SysMsg("Skipping Stealth (not set to Up or already at cap).", 68)
        return

    skill_cap = get_skill_cap("Stealth")
    API.SysMsg(f"[Stealth] Hiding and walking a small square while hidden. Skill: {get_skill_value('Stealth'):.1f} / {skill_cap:.1f}", 66)

    directions = ["North", "East", "South", "West"]
    side = 0
    while should_train_skill("Stealth") and not API.Player.IsDead:
        # Stealth only works while hidden - hide first, retry if the roll fails
        use_targeted_skill("Hiding", expects_target=False)
        API.Pause(3.0)
        if API.InJournal("Your attempt to hide failed"):
            API.ClearJournal()
            API.Pause(2.0)
            continue

        # Walk a small square; each step while hidden re-rolls the stealth check
        for _ in range(STEALTH_LOOP_STEPS):
            if not should_train_skill("Stealth") or API.Player.IsDead:
                break
            API.Walk(directions[side % len(directions)])
            API.Pause(0.8)
        side += 1

        cast_named_spell("Clumsy", 4)     # casting reveals us -> next cycle is a fresh hide
        API.Pause(STEALTH_REHIDE_PAUSE_SEC)

    if not API.Player.IsDead:
        API.SysMsg(f"Stealth training finished! Current skill: {get_skill_value('Stealth'):.1f}", 65)


# ==========================================
# Main Entry Point
# ==========================================

# ==========================================
# Stage: Tailoring Training (craft clothing at home)
# ==========================================

def count_cut_cloth(bp_serial):
    """Total stacked amount of cut cloth in the backpack."""
    return sum(count_type_in_container(g, bp_serial) for g in CUT_CLOTH_GRAPHICS)


def count_tailoring_leather(bp_serial):
    """Total stacked amount of leather (cut leather 0x1081 + leather 0x1067) in the backpack."""
    return sum(count_type_in_container(g, bp_serial) for g in LEATHER_ITEMS)


def backpack_free_weight():
    """Stones of free weight on the character, or None if unavailable."""
    try:
        p = API.Player
        if p.Weight is not None and p.WeightMax is not None:
            return int(p.WeightMax) - int(p.Weight)
    except Exception:
        pass
    return None


def item_hue(item):
    """Hue of an item (0 = no hue). Mirrors Functions.GetItemHue."""
    return int(getattr(item, "Hue", getattr(item, "Color", 0)) or 0)


def count_items_by_hue(container_serial, graphics, hue):
    """Total stacked amount of the given graphics inside a container whose
    hue matches exactly (hue 0 = plain/no-hue material)."""
    total = 0
    for g in graphics:
        items = (API.FindTypeAll(g, container_serial) or []) if hasattr(API, "FindTypeAll") else []
        for it in items:
            if item_hue(it) == hue:
                total += get_item_amount(it)
    return total


def pull_tailoring_resources(bp_serial, graphics, needed, item_cap=None, hue=None):
    """Moves up to `needed` units of the given graphics from the tailoring
    resource bag (TAILORING_RESOURCES_BAG) into the backpack.

    item_cap overrides TAILORING_PULL_MAX for calls that should move in bulk
    (e.g. the 200-unit cut leather restock).
    hue filters the pull to stacks with exactly that hue (0 = plain leather;
    hue 0x08AC = 2220 is spined leather and must never be pulled for
    regular studded crafts).

    Guards against overfilling:
    - hard cap of TAILORING_PULL_MAX (20) items per call,
    - stacked items are moved partially (never drags a whole 60-stack when
      only a few units are needed),
    - stops when free weight drops below BACKPACK_PULL_FREE_WEIGHT,
    - any failed move stops all further pulling (no retry spam).

    Returns the number of units moved. Materials must sit in the backpack to
    be used (scissors cutting, crafting gump consumption).
    """
    moved = 0
    stop = False
    cap = item_cap if item_cap else TAILORING_PULL_MAX
    for g in graphics:
        while moved < needed and not stop and moved < cap:
            free = backpack_free_weight()
            if free is not None and free < BACKPACK_PULL_FREE_WEIGHT:
                API.SysMsg(f"[Tailoring] Backpack nearly full ({free} weight free) - "
                           "not pulling more resources.", 68)
                stop = True
                break
            item = None
            if hue is not None and hasattr(API, "FindTypeAll"):
                # Hue-aware pick: open the bag once, then take the first
                # stack whose hue matches exactly (skip spined/hued leather).
                API.UseObject(TAILORING_RESOURCES_BAG)
                API.Pause(0.5)
                for cand in (API.FindTypeAll(g, TAILORING_RESOURCES_BAG) or []):
                    if item_hue(cand) == hue:
                        item = cand
                        break
                if item is None:
                    break  # no stacks of this hue left in the bag
            else:
                item = find_item_in_container(g, TAILORING_RESOURCES_BAG)
            serial = get_item_serial(item)
            if not serial:
                break
            # Partial move: never take more than the remaining need from a stack
            amt = min(needed - moved, get_item_amount(item))
            move_item_stack(serial, bp_serial, amt if amt > 1 else 0)
            if find_item_serial_by_graphics([g], bp_serial):
                moved += amt
            else:
                stop = True  # move failed (weight limit / bag locked) - stop pulling entirely
    return moved


def cut_bolt_of_cloth(bp_serial):
    """Cuts one bolt of cloth from the backpack into cloth with scissors.
    Bolts are pulled from the tailoring resource bag when the backpack is dry.
    Returns True on success."""
    bolt = None
    for g in BOLT_OF_CLOTH_GRAPHICS:
        item = API.FindType(g, bp_serial)
        if item:
            bolt = item
            break
    if not bolt:
        # No bolt in backpack - pull one from the resource bag
        if pull_tailoring_resources(bp_serial, BOLT_OF_CLOTH_GRAPHICS, 1):
            for g in BOLT_OF_CLOTH_GRAPHICS:
                item = API.FindType(g, bp_serial)
                if item:
                    bolt = item
                    break
    if not bolt:
        return False
    scissors = find_item_serial_by_graphics(SCISSORS_GRAPHICS, bp_serial)
    if not scissors:
        API.SysMsg("Tailoring: no scissors in backpack to cut bolts of cloth.", 33)
        return False
    API.CancelTarget()
    API.UseObject(scissors)
    if API.WaitForTarget(timeout=2.0):
        API.Target(get_item_serial(bolt))
        API.Pause(0.8)
        return True
    return False


def ensure_tailoring_cloth(bp_serial, min_units=TAILORING_CLOTH_MIN):
    """Ensures at least min_units of cut cloth in the backpack.

    Restock strategy: pull up to 20 bolts from the resource bag in ONE move
    when the backpack has no bolts, then cut bolts (max 3 per call) into
    cut cloth.
    """
    if count_cut_cloth(bp_serial) >= min_units:
        return True
    bolts_in_bp = sum(count_type_in_container(g, bp_serial) for g in BOLT_OF_CLOTH_GRAPHICS)
    if bolts_in_bp == 0:
        pulled = pull_tailoring_resources(bp_serial, BOLT_OF_CLOTH_GRAPHICS, TAILORING_PULL_MAX)
        API.SysMsg(f"[Tailoring] Restocked {pulled} bolt(s) of cloth from the resource "
                   f"bag (max {TAILORING_PULL_MAX} per pull).", 68)
    for _ in range(3):  # max 3 bolts (~5 stones each, ~15 cut cloth each) per call
        if not cut_bolt_of_cloth(bp_serial):
            break
        if count_cut_cloth(bp_serial) >= min_units:
            return True
    return count_cut_cloth(bp_serial) > 0


def reclaim_crafted_item(bp_serial, item_graphic, before_serials, salvage_serial=0):
    """Reclaims one newly crafted item (graphic not in before_serials).

    Preference order:
    1. If a Salvage Bag is configured and present, move the item into it - the bag
       salvages items placed inside back into base materials (same flow as the
       blacksmith tool/product bags).
    2. Otherwise (or if the move fails - bag missing/out of range), cut the item
       with scissors. It already sits at backpack level, so the cut cloth lands
       in the backpack (wiki: items deeper inside bags would recycle into bandages).
    Returns True when the item was reclaimed.
    """
    def _bp_item_serials():
        if item_graphic:
            return {it.Serial for it in (API.FindTypeAll(item_graphic, bp_serial) or [])}
        # itemID unknown (0): diff ALL top-level backpack items instead
        return {it.Serial for it in (API.ItemsInContainer(bp_serial) or [])}

    target = None
    for s in sorted(_bp_item_serials() - before_serials):
        target = s
        break
    if target is None:
        return False  # failed craft produced nothing to reclaim

    if salvage_serial:
        move_item_stack(target, salvage_serial)
        API.Pause(0.6)
        still_in_bp = target in _bp_item_serials()
        if not still_in_bp:
            return True  # item left the backpack for the Salvage Bag
        # move failed (bag gone or out of range) - fall through to scissors

    scissors = find_item_serial_by_graphics(SCISSORS_GRAPHICS, bp_serial)
    if not scissors:
        return False
    API.CancelTarget()
    API.UseObject(scissors)
    if API.WaitForTarget(timeout=2.0):
        API.Target(target)
        API.Pause(0.8)
        return True
    API.CancelTarget()
    return False


def get_tailoring_tier(skill):
    """Return (tier_label, item_names) for the wiki tier that contains the given
    REAL Tailoring skill (crossroads wiki table).

    The craft loop re-checks this after every craft, so the moment skill crosses
    a tier boundary the next suggested item is picked up automatically - there is
    no trial-and-error across items or tiers. Returns ("", []) past all wiki
    tiers (skill 120+).

    Boundary note: oil cloth's ceiling (99.6) is handled by ending its tier at
    99.5 - a skill stuck at the cap often reads as the float 99.5999..., which
    is >= 99.5, so it always moves on to the studded leather tiers instead of
    wasting cloth. No rounding: the API returns .NET Single values that don't
    support round().
    """
    for lo, hi, names in TAILOR_WIKI_TIERS:
        if lo <= skill < hi:
            return f"{lo:g}-{hi:g}", list(names)
    return "", []


def find_sewing_kit(bp_serial):
    """Locates a sewing kit: backpack first, then the dedicated sewing-kit bag.

    Returns the kit serial (or None). The kit bag itself is searched through
    Data_Items.SewingKitBag - it is where sewing kits are stored when
    not in use. Kits inside the bag are MOVED into the backpack before being
    returned, because a sewing kit can only be used while it is in the
    backpack (UseObject on an item inside a closed bag does nothing).
    """
    kit_serial = find_item_serial_by_graphics([SEWING_KIT_GRAPHIC], bp_serial)
    if kit_serial:
        return kit_serial
    try:
        if SewingKitBag and int(SewingKitBag) > 0:
            kit = find_item_in_container(SEWING_KIT_GRAPHIC, int(SewingKitBag))
            if kit:
                bag_kit_serial = get_item_serial(kit)
                if not bag_kit_serial:
                    return None
                if not bp_serial:
                    API.SysMsg("Tailoring: no backpack serial - cannot pull sewing kit "
                               "from the bag.", 33)
                    return None
                # Drag the kit from the bag into the backpack so it is usable.
                move_item_stack(bag_kit_serial, bp_serial)
                if find_item_serial_by_graphics([SEWING_KIT_GRAPHIC], bp_serial):
                    return bag_kit_serial
                # Move failed (bag locked? out of space?) - re-check the bag in
                # case the item is still there, then fall through to None.
                API.SysMsg("Tailoring: could not move sewing kit from bag to backpack.", 33)
    except Exception as e:
        API.SysMsg(f"Tailoring: sewing kit bag lookup failed ({e}).", 33)
    return None


def train_tailoring():
    if not should_train_skill("Tailoring"):
        API.SysMsg("Skipping Tailoring (not set to Up or already at cap).", 68)
        return

    bp = get_backpack_serial()
    kit_serial = find_sewing_kit(bp)
    if not kit_serial:
        API.SysMsg("Skipping Tailoring (no Sewing Kit in backpack or sewing kit bag "
                   f"{int(SewingKitBag):#x}).", 68)
        return

    skill = get_skill_value("Tailoring")
    tier_label, tier_names = get_tailoring_tier(skill)
    if not tier_names:
        API.SysMsg(f"Skipping Tailoring (skill {skill:.1f} is past all wiki tiers - "
                   f"nothing suggested to craft).", 68)
        return
    if all(n not in TAILOR_BOD_ITEMS for n in tier_names):
        API.SysMsg(f"Tailoring: no gump data yet for tier {tier_label} item(s): "
                   f"{', '.join(tier_names)} - run Dump_Tailoring_Gump.py once, then "
                   f"re-run Training.py.", 33)
        return
    if skill < TAILOR_WIKI_TIERS[0][1]:
        API.SysMsg(f"[Tailoring] Skill {skill:.1f} is below 29 - crafting cheapest cloth items "
                   f"(wiki suggests buying skill from an NPC tailor instead).", 68)
    leather_tier_start = next((lo for lo, hi, names in TAILOR_WIKI_TIERS
                               if any(TAILOR_BOD_ITEMS.get(n, {}).get("res") == "leather" for n in names)), None)
    if leather_tier_start is not None and skill >= leather_tier_start:
        leather = count_tailoring_leather(bp)
        if leather < TAILORING_LEATHER_MIN:
            API.SysMsg(f"[Tailoring] Only {leather} leather in backpack - studded tiers "
                       f"({leather_tier_start:g}+) need leather (cut leather or leather).", 68)

    if TailoringSalvageBag:
        try:
            if not API.FindItem(TailoringSalvageBag):
                API.SysMsg(f"Tailoring: Salvage Bag {TailoringSalvageBag:#x} not found - "
                           "crafted items will fall back to scissor cuts.", 68)
        except Exception:
            pass
    if not find_item_serial_by_graphics(SCISSORS_GRAPHICS, bp):
        API.SysMsg("Tailoring: no scissors in backpack - they are needed to cut bolts of "
                   "cloth. Add a pair of scissors, or set TailoringSalvageBag to reclaim "
                   "crafted products.", 33)
        return
    # Pre-restock: bolts of cloth and leather come from the resource bag
    try:
        if not API.FindItem(TAILORING_RESOURCES_BAG):
            API.SysMsg(f"Tailoring: resource bag {TAILORING_RESOURCES_BAG:#x} not found - "
                       "bolts of cloth / leather must be in the backpack already.", 33)
    except Exception:
        pass

    skill_cap = get_skill_cap("Tailoring")
    API.SysMsg(f"[Tailoring] Crafting clothing. Skill: {get_skill_value('Tailoring'):.1f} / "
               f"{skill_cap:.1f}", 66)

    announced_tier = None    # tier last announced via SysMsg
    last_skill = get_skill_value("Tailoring")
    crafts = 0
    open_failures = 0        # consecutive gump-reopen failures (escape hatch)
    zero_gain_crafts = 0     # crafts since last skill gain (global watchdog)

    while should_train_skill("Tailoring") and not API.Player.IsDead:
        # Close the crafting gump before manipulating materials/tools
        if API.HasGump(CRAFT_GUMP_ID):
            API.CloseGump(CRAFT_GUMP_ID)
            API.Pause(0.3)

        # Pick the wiki-suggested item for the CURRENT real skill FIRST: the
        # recipe decides which material gets restocked - cloth tiers cut bolts,
        # leather tiers (studded) pull cut leather, never the other way around.
        skill_now = get_skill_value("Tailoring")
        tier_label, tier_names = get_tailoring_tier(skill_now)
        avail = [n for n in tier_names if n in TAILOR_BOD_ITEMS]
        missing = [n for n in tier_names if n not in TAILOR_BOD_ITEMS]
        if tier_label != announced_tier:
            announced_tier = tier_label
            if avail:
                API.SysMsg(f"[Tailoring] Skill {skill_now:.1f} - wiki tier {tier_label}: "
                           f"crafting '{avail[0]}'.", 66)
            else:
                API.SysMsg(f"[Tailoring] Skill {skill_now:.1f} - wiki tier {tier_label}: "
                           f"no gump data for {', '.join(missing)}.", 66)
        if not avail:
            API.SysMsg(f"Tailoring: tier {tier_label} item(s) not in TAILOR_BOD_ITEMS: "
                       f"{', '.join(missing)} - run Dump_Tailoring_Gump.py once, then "
                       f"re-run Training.py.", 33)
            break
        name = avail[0]
        spec = TAILOR_BOD_ITEMS[name]
        item_graphic = spec.get("itemID", 0)

        # Leather tiers (studded 99.5+): keep REGULAR cut leather (0x1081,
        # hue 0) stocked in the backpack by pulling it from the same resource
        # bag the bolts of cloth come from (TAILORING_RESOURCES_BAG).
        # Hue matters: 0x08AC (2220) is SPINED leather - a different material
        # that must never be pulled or counted for regular studded crafts.
        if spec.get("res") == "leather":
            have = count_items_by_hue(bp, [CUT_LEATHER_ID], 0)
            if have < TAILORING_LEATHER_MIN:
                pulled = pull_tailoring_resources(bp, [CUT_LEATHER_ID],
                                                  TAILORING_LEATHER_PULL,
                                                  item_cap=TAILORING_LEATHER_PULL,
                                                  hue=0)
                if pulled:
                    API.SysMsg(f"[Tailoring] Pulled {pulled} regular cut leather "
                               f"(hue 0) from resource bag {TAILORING_RESOURCES_BAG:#x} "
                               f"into the backpack (now "
                               f"{count_items_by_hue(bp, [CUT_LEATHER_ID], 0)}).", 68)
                else:
                    # Diagnose: report what leather-type items are actually in
                    # the resource bag so an empty bag vs. a weight/caching
                    # problem is obvious from the log.
                    try:
                        API.UseObject(TAILORING_RESOURCES_BAG)
                        API.Pause(0.5)
                        diag = ", ".join(f"{lbl}={count_items_by_hue(TAILORING_RESOURCES_BAG, [g], h)}"
                                         for g, h, lbl in ((0x1081, 0, "regular cut leather"),
                                                           (0x1081, 0x08AC, "spined cut leather"),
                                                           (0x1067, 0, "regular leather"),
                                                           (0x1067, 0x08AC, "spined leather")))
                    except Exception:
                        diag = "bag unreadable"
                    API.SysMsg(f"Tailoring: '{name}' needs cut leather but none could be "
                               f"moved from resource bag {TAILORING_RESOURCES_BAG:#x} "
                               f"(bag holds: {diag}; backpack may be at weight limit) - "
                               "stopping stage.", 33)
                    break
        else:
            # Cloth recipes only: restock cut cloth by pulling/cutting bolts.
            # Leather recipes never touch this (no wasted bolts of cloth).
            if not ensure_tailoring_cloth(bp):
                API.SysMsg(f"Tailoring: out of cloth - no bolts in backpack or resource bag "
                           f"{TAILORING_RESOURCES_BAG:#x} (and cut cloth + scissors must be "
                           "in the backpack).", 33)
                break

        if not API.HasGump(CRAFT_GUMP_ID):
            API.CancelTarget()
            API.UseObject(kit_serial)
            if not API.WaitForGump(CRAFT_GUMP_ID, 3.0):
                open_failures += 1
                if open_failures >= 4:
                    kit_gone = not find_sewing_kit(bp)
                    if kit_gone:
                        API.SysMsg("Tailoring: sewing kit disappeared (lost during a failed craft?) - stopping stage.", 33)
                    else:
                        API.SysMsg("Tailoring: crafting gump stopped opening after 4 tries - stopping stage.", 33)
                    break
                API.Pause(1.0)
                continue

        if item_graphic:
            before_serials = ({it.Serial for it in (API.FindTypeAll(item_graphic, bp) or [])}
                              if hasattr(API, "FindTypeAll") else set())
        elif hasattr(API, "ItemsInContainer"):
            # Product graphic unknown - snapshot the whole backpack instead
            before_serials = {it.Serial for it in (API.ItemsInContainer(bp) or [])}
        else:
            API.SysMsg(f"[Tailoring] '{name}' has no itemID and API lacks "
                       f"ItemsInContainer - cannot auto-reclaim products; add them "
                       f"to _Data/Data_BOD.py with a real itemID.", 33)
            before_serials = None

        if API.HasGump(CRAFT_GUMP_ID):
            API.ReplyGump(spec["catBtn"], CRAFT_GUMP_ID)
            API.Pause(0.8)
        if API.HasGump(CRAFT_GUMP_ID):
            API.ReplyGump(spec["itemBtn"], CRAFT_GUMP_ID)
            API.Pause(1.6)

        open_failures = 0
        crafts += 1
        # Reclaim the crafted item: into the Salvage Bag if configured, else cut
        # with scissors (failed crafts produce nothing, which reclaim_crafted_item
        # handles gracefully).
        if before_serials is not None:
            reclaim_crafted_item(bp, item_graphic, before_serials, TailoringSalvageBag)

        # Sewing kit restock: the kit is consumed by crafting - pull a fresh one
        # from the dedicated sewing kit bag whenever the backpack runs dry.
        if count_type_in_container(SEWING_KIT_GRAPHIC, bp) < TAILORING_KIT_MIN:
            new_kit = find_sewing_kit(bp)
            if new_kit:
                kit_serial = new_kit
            else:
                API.SysMsg("Tailoring: sewing kit consumed and none left in backpack or "
                           "sewing kit bag - stopping stage.", 33)
                break

        cur = get_skill_value("Tailoring")
        if cur > last_skill:
            last_skill = cur
            zero_gain_crafts = 0
        else:
            zero_gain_crafts += 1
            if zero_gain_crafts >= TAILORING_MAX_ZERO_GAIN_CRAFTS:
                API.SysMsg(f"Tailoring: no skill gain in {zero_gain_crafts} crafts of "
                           f"'{name}' - stopping stage (check cloth, scissors and the "
                           f"sewing kit).", 33)
                break

    if API.HasGump(CRAFT_GUMP_ID):
        API.CloseGump(CRAFT_GUMP_ID)

    if not API.Player.IsDead:
        API.SysMsg(f"Tailoring training finished ({crafts} crafts)! Current skill: {get_skill_value('Tailoring'):.1f}", 65)


# ==========================================
# Stage: Cooking (home hearth: rib -> backpack + skillet tool -> fire -> fridge)
# ==========================================

COOK_RAW_RIBS_ID = 0x09F1        # Cut of Raw Ribs (same graphic as the pet-food MEAT_ID)
COOK_COOKED_RIBS_ID = 0x09F2     # Cooked Cut of Ribs
COOK_SKILLET_ID = 0x097F         # Skillet - double-clicked to open the cook gump.
                                 # NO fixed skillet serial: the serial dies with the
                                 # skillet when it wears out, so it is found BY TYPE
                                 # every cycle (that is what gets UseObject'd).
COOK_GUMP_SELECT_BTN = 22        # Craft gump button: the ribs loaded in the skillet
COOK_GUMP_COOK_BTN = 37          # Craft gump button: cook them
COOK_GUMP_TIMEOUT = 6.0          # Seconds to wait for the skillet's gump after UseObject
COOK_MAX_ZERO_GAIN = 40          # Hard stop: this many ribs cooked with zero skill gain
COOK_MAX_FIRE_FAILURES = 6       # Hearth-gump open retries before the stage gives up


def find_skillet_serial(bp_serial):
    """Finds the skillet BY GRAPHIC: backpack first, then anywhere in range."""
    if bp_serial:
        item = API.FindType(COOK_SKILLET_ID, bp_serial)
        if item:
            return item
    return API.FindType(COOK_SKILLET_ID)


def ensure_skillet_in_backpack(bp_serial):
    """Makes sure the skillet is in the backpack (it is double-clicked to cook, and
    the gump only sees items the character is carrying). Returns its serial, or None
    if no skillet exists."""
    skillet = find_skillet_serial(bp_serial)
    if not skillet:
        return None
    skillet_serial = skillet.Serial if hasattr(skillet, "Serial") else skillet
    if bp_serial and int(getattr(skillet, "Container", 0) or 0) != int(bp_serial):
        # Skillet is stored elsewhere (e.g. the fridge) - bring it to the backpack.
        move_item_stack(skillet_serial, bp_serial, 1)
        # The client cache can lag right after a move (especially right after a
        # skillet swap when the old one wore out), so verify the skillet actually
        # landed - with retries - before declaring it missing.
        for _ in range(6):
            skillet = API.FindType(COOK_SKILLET_ID, bp_serial)
            if skillet:
                return skillet.Serial if hasattr(skillet, "Serial") else skillet
            API.Pause(0.5)
        # Fallback: global search and check where it ended up.
        skillet = API.FindType(COOK_SKILLET_ID)
        if skillet and int(getattr(skillet, "Container", 0) or 0) == int(bp_serial):
            return skillet.Serial if hasattr(skillet, "Serial") else skillet
        return None
    return skillet_serial


def find_fresh_cooked_ribs(bp_serial):
    """Returns a cooked-ribs item that is NOT already sitting in the fridge.

    Backpack first (the normal cooking result), then anywhere in range - fridge
    contents are skipped so we never re-move old stock.
    """
    if bp_serial:
        for it in (API.FindTypeAll(COOK_COOKED_RIBS_ID, bp_serial) or []):
            if get_item_amount(it) > 0:
                return it
    for it in (API.FindTypeAll(COOK_COOKED_RIBS_ID) or []):
        if int(getattr(it, "Container", 0) or 0) != int(FridgeBag):
            return it
    return None


def train_cooking():
    if not should_train_skill("Cooking"):
        API.SysMsg("Skipping Cooking (not set to Up or already at cap).", 68)
        return

    bp = get_backpack_serial()
    if not find_skillet_serial(bp):
        API.SysMsg(f"Skipping Cooking (no skillet {COOK_SKILLET_ID:#06x} in the backpack "
                   "or anywhere nearby).", 68)
        return

    # Sanity check: the fridge must hold raw ribs (we are at home and stocked).
    if not find_item_in_container(COOK_RAW_RIBS_ID, FridgeBag):
        API.SysMsg(f"Skipping Cooking (no cut of raw ribs {COOK_RAW_RIBS_ID:#06x} in the "
                   f"fridge {FridgeBag:#010x} - are we home and stocked?).", 68)
        return

    API.SysMsg(f"[Cooking] Cooking cut of ribs (skillet + home hearth). Skill: "
               f"{get_skill_value('Cooking'):.1f} / {get_skill_cap('Cooking'):.1f}", 66)

    last_skill = get_skill_value("Cooking")
    zero_gain = 0
    cooked = 0
    fire_failures = 0

    def sweep_cooked_to_fridge(bp_serial):
        """Move any cooked ribs that happen to be around (backpack first) into the
        fridge. No waiting - if nothing is found, returns 0 immediately."""
        moved = 0
        while not API.Player.IsDead and moved < 50:
            result = find_fresh_cooked_ribs(bp_serial)
            if not result:
                break
            result_serial = result.Serial if hasattr(result, "Serial") else result
            move_item_stack(result_serial, FridgeBag, 1)
            moved += 1
            API.Pause(0.2)
        return moved

    while should_train_skill("Cooking") and not API.Player.IsDead:
        if API.HasGump(CRAFT_GUMP_ID):
            API.CloseGump(CRAFT_GUMP_ID)
            API.Pause(0.3)

        # Pick up any cooked ribs from earlier attempts that have appeared by now
        # (cooked food can show up a few seconds after the cook click).
        cooked += sweep_cooked_to_fridge(bp)

        skillet_serial = ensure_skillet_in_backpack(bp)
        if not skillet_serial:
            # One second chance: the cache may still be settling after a swap.
            API.Pause(1.0)
            skillet_serial = ensure_skillet_in_backpack(bp)
        if not skillet_serial:
            API.SysMsg("[Cooking] skillet disappeared mid-training - stopping stage.", 33)
            break

        # 1. Make sure we are carrying exactly ONE raw rib. If the backpack already
        #    holds one (e.g. left over from a hearth-gump retry), do NOT pull another:
        #    one rib is all that is needed for skill gain, extra meat is just waste.
        #    The move is VERIFIED before the skillet is used: a silently failed rib
        #    move (e.g. backpack over the weight limit) leaves the skillet with
        #    nothing to cook, which could keep the gump from opening.
        def carrying_raw_ribs():
            for it in (API.FindTypeAll(COOK_RAW_RIBS_ID, bp) or []):
                if get_item_amount(it) > 0:
                    return True
            return False

        if not carrying_raw_ribs():
            ribs = find_item_in_container(COOK_RAW_RIBS_ID, FridgeBag)
            if not ribs:
                API.SysMsg("[Cooking] out of raw ribs in the fridge - stopping stage.", 33)
                break
            rib_serial = ribs.Serial if hasattr(ribs, "Serial") else ribs
            move_item_stack(rib_serial, bp, 1)
            # Verify the rib actually landed (cache can lag; a weight-limit or
            # blocked move fails silently).
            for _ in range(4):
                if carrying_raw_ribs():
                    break
                API.Pause(0.5)
            if not carrying_raw_ribs():
                API.SysMsg("[Cooking] could not move a cut of raw ribs into the backpack "
                           "(over weight limit or move blocked) - stopping stage.", 33)
                break

        # Final gear check right before using the skillet: the cook gump only opens
        # when the character is carrying both the tool and the food.
        if not API.FindType(COOK_SKILLET_ID, bp):
            API.SysMsg("[Cooking] skillet is not in the backpack - stopping stage.", 33)
            break

        # 2. Use the SKILLET itself (found by type this cycle) and work the cook
        #    gump (recorded buttons: select ribs, cook). Never a fixed serial - the
        #    old one died with the skillet when it wore out.
        API.ClearJournal()
        API.UseObject(skillet_serial)
        if not API.WaitForGump(CRAFT_GUMP_ID, COOK_GUMP_TIMEOUT):
            fire_failures += 1
            if API.InJournalAny(["too far", "cannot reach", "close enough"]):
                API.SysMsg("[Cooking] can't reach the skillet/hearth - stopping stage.", 33)
                break
            if fire_failures >= COOK_MAX_FIRE_FAILURES:
                recent = API.GetJournalEntries(15) or []
                tail = " | ".join((e.Text or "") for e in recent[-4:]) or "(no journal)"
                API.SysMsg(f"[Cooking] skillet cook gump never opened after "
                           f"{COOK_MAX_FIRE_FAILURES} tries (skillet+rib confirmed in "
                           f"backpack). Journal: {tail}", 33)
                break
            # Re-check the gear: if the skillet wore out between tries, pull the
            # replacement and use its FRESH serial on the next attempt.
            skillet_serial = ensure_skillet_in_backpack(bp)
            if not skillet_serial:
                API.Pause(1.0)
                skillet_serial = ensure_skillet_in_backpack(bp)
            if not skillet_serial:
                API.SysMsg("[Cooking] skillet disappeared mid-training - stopping stage.", 33)
                break
            API.Pause(1.0)
            continue
        fire_failures = 0

        API.Pause(0.5)
        if API.HasGump(CRAFT_GUMP_ID):
            API.ReplyGump(COOK_GUMP_SELECT_BTN, CRAFT_GUMP_ID)
        if not API.WaitForGump(CRAFT_GUMP_ID, COOK_GUMP_TIMEOUT):
            # The menu closed between steps (this happened right after a skillet
            # swap in the past). Don't give up on the whole stage - retry from the
            # hearth like any other gump failure.
            fire_failures += 1
            if fire_failures >= COOK_MAX_FIRE_FAILURES:
                API.SysMsg(f"[Cooking] cook menu kept closing ({fire_failures} tries) - "
                           "stopping stage.", 33)
                break
            API.SysMsg(f"[Cooking] cook menu closed unexpectedly - retry "
                       f"{fire_failures}/{COOK_MAX_FIRE_FAILURES}.", 33)
            API.Pause(1.0)
            continue
        API.Pause(0.5)
        API.ReplyGump(COOK_GUMP_COOK_BTN, CRAFT_GUMP_ID)

        # 3. Don't wait for a result - if cooked ribs are around, move them to the
        #    fridge; if not, it doesn't matter, keep cooking the next rib.
        API.Pause(0.5)
        cooked += sweep_cooked_to_fridge(bp)

        cur = get_skill_value("Cooking")
        if cur > last_skill:
            last_skill = cur
            zero_gain = 0
        else:
            zero_gain += 1
            if zero_gain >= COOK_MAX_ZERO_GAIN:
                API.SysMsg(f"[Cooking] no skill gain in {zero_gain} cooked ribs - stopping "
                           "stage.", 33)
                break

    if API.HasGump(CRAFT_GUMP_ID):
        API.CloseGump(CRAFT_GUMP_ID)

    if not API.Player.IsDead:
        API.SysMsg(f"Cooking training finished ({cooked} ribs moved to fridge)! "
                   f"Current skill: {get_skill_value('Cooking'):.1f}", 65)


def main():
    stages = [
        # First: Animal Taming (hunts wild animals near home until capped)
        train_animal_taming,
        # Spellcrafting (Magery / Resist / Inscription / Necromancy)
        train_magery,
        train_inscription,
        train_necromancy,
        # Active skills that need a target or an instrument
        train_evaluating_intelligence,
        train_resisting_spells,
        train_musicianship,
        train_provocation,
        train_peacemaking,
        # Other spellcrafting (self-cast at home)
        train_chivalry,
        train_healing,
        train_spirit_speak,
        # Combat skills that need no enemy
        train_bushido,
        train_ninjitsu,
        # Combat training (needs a criminal player in range)
        train_archery,
        # Examination / utility active skills
        train_anatomy,
        train_animal_lore,
        train_veterinary,
        train_poisoning,
        train_camping,
        train_taste_identification,
        train_arms_lore,
        train_lockpicking,
        train_remove_trap,
        train_focus,
        train_detect_hidden,
        train_hiding,
        train_stealth,
        # Home crafting (Sewing Kit + cloth)
        train_tailoring,
        # Home cooking (skillet + hearth: raw ribs in, cooked ribs back to the fridge)
        train_cooking,
        # Passive / movement training (Meditation is time-boxed)
        train_meditation_skill,
        # Spellweaving last (needs the Arcanist quest book; not done yet)
        train_spellweaving
    ]

    for stage in stages:
        stage()
        if API.Player.IsDead:
            API.SysMsg("Character died, stopping training.", 33)
            return

    API.SysMsg("All active training stages complete!", 65)


main()