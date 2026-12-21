"""Mobile identification data, learned from Training.py's Animal Lore /
Veterinary stages. Shared by the _Functions.Functions helpers (IsAllyMobile /
IsPetMobile) so roles can find ally pets dynamically - ally notoriety +
these tests - WITHOUT hardcoding serials or guild-name lists anywhere.
Mirrors Training.py's ANIMAL_LORE_BODY_IDS / ANIMAL_LORE_NAMES; keep in sync."""

# Animal mobile graphics (rename-proof; incl. 0x00F3 Lesser Hiryu).
# Player characters have humanoid graphics that never match, so guildmates
# themselves are excluded from pet scans by the same set.
ANIMAL_BODY_IDS = {
    0x00F3, 0x00D9, 0x00C9, 0x00C8, 0x00E2, 0x00E4, 0x00CC, 0x00DC, 0x00D6, 0x00E1, 0x00D3,
    0x0006, 0x00D0, 0x00D1, 0x00D8, 0x00DF, 0x00EA, 0x00ED, 0x00CB, 0x00CD, 0x00CF,
    0x00D4, 0x00D7, 0x00DD, 0x00E7, 0x00E8, 0x00E9, 0x00EE, 0x0122, 0x0123, 0x0124
}

# Animal name keywords (substring match - catches renamed pets)
ANIMAL_NAME_KEYWORDS = (
    'hiryu', 'dog', 'cat', 'horse', 'pack horse', 'pack llama', 'llama', 'ostard', 'beetle',
    'bird', 'chicken', 'eagle', 'crane', 'turkey', 'penguin', 'parrot', 'crow', 'raven',
    'rabbit', 'jack rabbit', 'hind', 'great hart', 'deer', 'cow', 'bull', 'sheep',
    'goat', 'mountain goat', 'pig', 'boar', 'walrus', 'rat', 'sewer rat', 'mongbat',
    'gorilla', 'panther', 'cougar', 'black bear', 'brown bear', 'grizzly bear', 'timber wolf', 'grey wolf'
)
