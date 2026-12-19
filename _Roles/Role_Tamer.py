import time

from _Roles.Role_Mage import Role_Mage
import _Utils.Utils as Utils
from _Data.Data_Items import bandageItemID


class Role_Tamer(Role_Mage):
    """
    Mage-combat Tamer (build: Animal Taming 120 / Animal Lore 120 / Veterinary 100 /
    Magery 100 / Eval Intel 100 / Meditation 80 / Resisting Spells 100).

    Behaves like the Archer Tamer (pet bodyguard + rail walking + overweight recall)
    but with the Mage's combat logic: Energy Bolt casting, target stickiness, LOS
    gating, corpse tracking / safe looting and out-of-combat meditation - all
    inherited from Role_Mage.

    Combat is the Mage's kiting loop (back off from melee, cast from range at
    9 tiles). Pet/ally care is a dedicated follow-and-bandage mode: own
    pet below 85% HP -> pathfind to it when it is far (never trudge on foot),
    then auto-follow and bandage once next to it, staying until it is healed.
    ALLY pets (any guildmate's) below 60% get the same follow-and-bandage
    treatment and ally CHARACTERS below 50% get a Greater Heal from range -
    allies are found by notoriety + Training.py's pet/animal tests, never by
    hardcoded serials or name lists.
    """

    # Care-mode movement: beyond this many tiles from the care target we close
    # the gap with the client pathfinder - AutoFollow only walks, which is slow
    # and gets stuck on doors / obstacles across rooms.
    CARE_PATHFIND_DIST = 4.0

    def __init__(self, api):
        super().__init__(api)
        self.name = "Tamer"
        self.kites_enemies = True    # kite like the Mage; hug the pet only when it's hurt
        self._petAggroHoldSerial = 0  # target whose first spell was already held
        self._petAttackSerial = 0     # target the guard-mode pet was already sent at
        self._leashChasing = False    # mid-chase: keep going until the pet is beside us
        self._careSerial = 0          # mobile we're currently caring for (follow/bandage)
        self._careFollowing = False   # True while AutoFollow is active on the care target

    def on_start(self):
        print("[Tamer] Starting operations...")
        self.api.SysMsg("Tamer: kiting mage combat + pet care active.", 33)

    # ------------------------------------------------------------------ #
    #  Main Loop (same shape as the Mage, pet care swapped for bandages)
    # ------------------------------------------------------------------ #
    def main_loop(self):
        if not self.api.Player or self.api.Player.IsDead:
            return

        # 1. Self heal / cure + bandage on self (every tick)
        self.HandleMageHealing()
        Utils.HandleHealing()

        # 2. Overweight recall check - if we recall home, skip this tick
        if Utils.HandleCombatOverweightRecall(self):
            self.api.Pause(0.5)
            return

        # 3a. Emergency break: if a PROTECTED mobile (own pet, guild character or
        #     one of their pets) is swinging at us - e.g. after a manual misclick -
        #     recall home. Pets do not follow player recalls, so the distance resets
        #     and it calms down; GetAggressiveMobs will never re-target it anyway.
        if Utils.GetProtectedAggressors():
            now = time.time()
            if now - self._petFrenzyRecallAt > 60.0:
                self._petFrenzyRecallAt = now
                self.api.SysMsg("Tamer: a friendly (guild char/pet) is attacking me! Emergency recall to break the loop.", 29)
                Utils.SetWarModeSafe(False)
                self.api.CancelTarget()
                self.lastTargetSerial = 0
                if Utils.HandleCombatOverweightRecall(self, force=True):
                    self.api.Pause(0.5)
                    return

        # 3b. Care mode: own pet below 85% HP (or a guildmate's pet below 60%)
        #     -> auto-follow it and bandage once we're next to it; guildmate
        #     CHARACTERS below 50% get a Greater Heal from range. While a
        #     follow-and-bandage is active we skip combat / rail walking so
        #     nothing breaks the auto-follow or runs off mid-bandage.
        if self.HandleCareMode():
            self.api.Pause(0.3)
            return

        # 4. Combat vs. Rail Walking
        mobs = Utils.GetAggressiveMobs()
        self._updateMobWatch(mobs)
        if len(mobs) > 0 or self._corpseQueue:
            if len(mobs) > 0 and not self.wasInCombat:
                self.wasInCombat = True
                self.api.SysMsg('Tamer: Combat engaged!', 33)
            self.HandleMageCombat()
        else:
            if self.wasInCombat:
                self.wasInCombat = False
                self.api.Pause(2.0)
            # Pet leash: never rail-walk away from a pet that fell behind, got
            # stuck, or is fighting somewhere else - run to it first.
            if self.ReturnToPetIfFar():
                return
            # Not in danger: top mana back up to 90% before moving on to the next target
            if self.HandleMeditation():
                self.api.Pause(1.0)
                return
            # No mobs - walk the rail
            self.rail_walker.main_loop()

    # ------------------------------------------------------------------ #
    #  Pet leash (out-of-combat): never rail-walk away from the pet
    # ------------------------------------------------------------------ #
    PET_LEASH_DIST = 10.0   # tiles - beyond this from the pet we start chasing it
    PET_ARRIVE_DIST = 2.0   # tiles - once chasing, keep pathfinding until right next to it

    def ReturnToPetIfFar(self):
        """
        Pet leash: tamed pets follow us, but a stuck pet (or one busy fighting
        somewhere else) does not - and then rail walking drags us away and
        leaves it behind. Once the pet is more than PET_LEASH_DIST tiles away
        we pathfind to it and KEEP going until it is right next to us
        (PET_ARRIVE_DIST) - not just until 10 tiles. Works even when the
        client has lost sight of the pet (another room / z-level): we fall
        back to its last known position (Utils.GetPetLastKnown); if we reach
        that spot and the pet is still unseen we stop chasing and wait for it
        to come back into view. Returns True while repositioning (the caller
        then skips meditation / rail walking for this tick).
        """
        px, py = int(self.api.Player.X), int(self.api.Player.Y)
        pet = Utils.GetCachedPet()
        if pet is not None:
            # Pet in client sight - chase its live position
            try:
                x, y = int(pet.X), int(pet.Y)
                z = getattr(pet, "Z", None)
                dist = getattr(pet, "Distance", None)
                if dist is None:
                    dist = Utils.Distance(px, py, x, y)
            except Exception:
                return False
            if dist <= self.PET_ARRIVE_DIST:
                self._leashChasing = False
                return False
            if not self._leashChasing and dist <= self.PET_LEASH_DIST:
                return False   # close enough - no jitter-chasing
            self._leashChasing = True
            Utils.RunToTile(x, y, z, exact=True)
            return True

        # Pet NOT in client sight (stuck in another room etc.) - pathfind toward
        # its last known position so we don't rail-walk past and lose it for good
        last = Utils.GetPetLastKnown()
        if last is None:
            self._leashChasing = False
            return False
        x, y, z, _age = last
        if Utils.Distance(px, py, x, y) <= self.PET_ARRIVE_DIST + 1.0:
            # At the last known spot and the pet is still unseen - stop and wait
            self._leashChasing = False
            return False
        self._leashChasing = True
        Utils.RunToTile(x, y, z, exact=True)
        return True

    # ------------------------------------------------------------------ #
    #  Pet engagement: send the guard-mode pet in, then hold our first spell
    # ------------------------------------------------------------------ #
    PET_AGGRO_HOLD_SEC = 1.0
    spell_range = 9.0   # tiles - close to / hold at 9, never walk into melee

    def _CancelCharge(self):
        """Cancel any client-driven movement so we don't walk into the enemy."""
        try:
            if self.api.Pathfinding():
                self.api.CancelPathfinding()
        except Exception:
            pass

    def _EngagePetOnTarget(self, serial):
        """
        Guard-mode pet engagement: API.Attack on the target orders our pet
        (guard mode) to engage it, so the pet hits first / is at least on its
        way during the 1s hold before our spell lands. Called once per target.

        The client reads the attack order as "walk the CHAR into melee range"
        too - that is what sent us charging deep behind the enemy line and
        getting surrounded. So right after the order we cancel the client
        pathfinding (twice, with a short beat between: the charge step can
        start a moment after the order lands) to pin us at our ~9-tile casting
        spot. Only OUR movement is canceled - the pet runs in on its own.
        """
        if not serial or serial == self._petAttackSerial:
            return
        self._petAttackSerial = serial
        Utils.SetWarModeSafe(True)
        self.api.Attack(serial)          # sends the guard-mode pet in
        self._CancelCharge()
        self.api.Pause(0.2)
        self._CancelCharge()

    def _CastTargetedSpell(self, spellName, serial, wait_timeout, cast_delay):
        """
        Mage targeted cast with pet-first ordering: Honor already fired first
        (parent step 4), then we send the guard-mode pet at the target and hold
        the FIRST spell on each newly acquired target for ~1s, letting the pet
        take aggro before we add damage from range. Subsequent casts on the
        same target are unaffected.
        """
        self._EngagePetOnTarget(serial)
        if serial != self._petAggroHoldSerial:
            self.api.Pause(self.PET_AGGRO_HOLD_SEC)
        landed = super()._CastTargetedSpell(spellName, serial, wait_timeout, cast_delay)
        if landed:
            # Only mark the target as held once a spell actually LANDED on it:
            # a failed acquisition must not consume the hold, so the retry
            # still gets its 1s "let the pet engage" gap.
            self._petAggroHoldSerial = serial
        return landed

    # ------------------------------------------------------------------ #
    #  Care mode: follow-and-bandage healing (own pet + allies)
    # ------------------------------------------------------------------ #
    PET_BANDAGE_HP_PCT = 0.85   # own pet: care mode while below this HP fraction
    GUILD_PET_HP_PCT = 0.60     # ally pet (guildmate's): care mode while below this
    GUILD_CHAR_HP_PCT = 0.50    # ally character: Greater Heal below this
    GUILD_SCAN_DIST = 12        # tiles - scan range for allies / their pets
    BANDAGE_RANGE = 2.5         # tiles - bandage once we're this close to the target
    BANDAGE_TARGET_WAIT = 0.6   # s - UseObject -> Target cursor grace (Training.py vet constant)
    BANDAGE_REAPPLY_DELAY = 1.4 # s - after the click; the fixed 2.0s bandage timer
                                # includes the 0.6s wait, so 2.0 - 0.6 = 1.4s here

    def _HpFrac(self, m):
        """HP as a fraction of max, or None when dead / unknown (not healable)."""
        try:
            hits_max = getattr(m, "HitsMax", 0) or 0
            hits = getattr(m, "Hits", 0) or 0
            if not hits_max or hits <= 0:
                return None
            return hits / hits_max
        except Exception:
            return None

    def _DistTo(self, m):
        try:
            d = getattr(m, "Distance", None)
            if d is None:
                d = Utils.Distance(int(self.api.Player.X), int(self.api.Player.Y),
                                   int(m.X), int(m.Y))
            return d
        except Exception:
            return 999.0

    def HandleCareMode(self):
        """
        Continuous healing mode, checked every tick before combat / rail:

        - Own pet below 85% HP  -> when it is FAR we pathfind to it (AutoFollow
          only walks - slow, stuck on doors/obstacles); once close we
          AUTO-FOLLOW it and bandage, staying until it is healed back above
          85%; if it's still low we bandage again.
        - An ALLY's pet (any guildmate's, found by ally notoriety + the pet /
          animal tests from Training.py's Veterinary stage - no hardcoded
          serials or name lists) below 60% HP gets the same follow-and-bandage
          treatment (own pet always has priority).
        - Ally CHARACTERS below 50% HP get a Greater Heal from range.

        Returns True while a follow-and-bandage mode is active, so the caller
        skips combat / rail walking this tick.
        """
        try:
            mobiles = self.api.GetAllMobiles(distance=self.GUILD_SCAN_DIST) or []
        except Exception:
            mobiles = []
        self._GreatHealAllies(mobiles)

        # 1) Own pet first: below 85% -> care mode on it
        pet = Utils.GetCachedPet()
        frac = self._HpFrac(pet) if pet is not None else None
        target = pet if (frac is not None and frac < self.PET_BANDAGE_HP_PCT) else None
        if target is None:
            # Own pet healthy / gone / dead - release any follow, then look for
            # a hurt ally pet.
            self._ExitCareMode()
            target = self._ScanAllyPet(mobiles)
            if target is None:
                return False

        # 2) Track the care target (own pet has priority; guild pet second)
        serial = int(getattr(target, "Serial", 0) or 0)
        if not serial:
            return True
        if self._careSerial != serial:
            self._ExitCareMode()
            self._careSerial = serial

        # 3) FAR: close the gap with the client pathfinder instead of letting
        #    AutoFollow walk us there (slow, gets stuck on doors / obstacles).
        dist = self._DistTo(target)
        if dist > self.CARE_PATHFIND_DIST:
            if self._careFollowing:
                self._careFollowing = False
                try:
                    self.api.CancelAutoFollow()
                except Exception:
                    pass
            try:
                x, y = int(target.X), int(target.Y)
                z = getattr(target, "Z", None)
                Utils.RunToTile(x, y, z, exact=True)
            except Exception:
                pass
            return True

        # 4) CLOSE: (re)establish the follow so we stay attached without
        #    pathfinding, and bandage once within reach. Repeat bandaging
        #    happens naturally: while the target is still below its threshold
        #    this mode re-enters every tick and the shared bandage cooldown
        #    paces the applications.
        if not self._careFollowing:
            try:
                self.api.AutoFollow(serial)
                self._careFollowing = True
            except Exception:
                self._careFollowing = False
        if dist <= self.BANDAGE_RANGE:
            self._BandageMobile(target)
        return True

    def _ExitCareMode(self):
        """Stop following / bandaging (target healed, dead or gone)."""
        if self._careSerial or self._careFollowing:
            try:
                self.api.CancelAutoFollow()
            except Exception:
                pass
            self._careSerial = 0
            self._careFollowing = False

    def _ScanAllyPet(self, mobiles):
        """Closest ALLY pet below GUILD_PET_HP_PCT, or None.

        Vet-style detection (learned from Training.py's Veterinary stage):
        ally notoriety + pet naming convention OR animal graphic / name
        keyword. No hardcoded serials or guild-name lists - works for any
        guildmate / friend's pet that wanders into range."""
        my_serial = int(getattr(self.api.Player, "Serial", 0) or 0)
        pet = Utils.GetCachedPet()
        my_pet_serial = int(getattr(pet, "Serial", 0) or 0) if pet is not None else 0
        best = None
        for m in mobiles:
            try:
                s = int(getattr(m, "Serial", 0) or 0)
            except Exception:
                continue
            if not s or s == my_serial or s == my_pet_serial:
                continue
            if not Utils.IsAllyMobile(m) or not Utils.IsPetMobile(m):
                continue
            if getattr(m, "IsDead", False):
                continue
            frac = self._HpFrac(m)
            if frac is None or frac >= self.GUILD_PET_HP_PCT:
                continue
            if best is None or self._DistTo(m) < self._DistTo(best):
                best = m
        return best

    def _GreatHealAllies(self, mobiles):
        """Greater Heal the first ALLY CHARACTER below GUILD_CHAR_HP_PCT.

        Ally = ally notoriety (the dynamic test Training.py's Veterinary /
        guildmate healing uses); humanoid characters only - anything that
        looks like a pet gets bandages instead. No name list required."""
        if not mobiles or not Utils.CheckTimer('guildHealTimer'):
            return False
        magery = Utils.GetSkill('Magery')
        mana = getattr(self.api.Player, "Mana", 0) or 0
        if magery < 50.0 or mana < 11:
            return False
        my_serial = int(getattr(self.api.Player, "Serial", 0) or 0)
        for m in mobiles:
            try:
                if int(getattr(m, "Serial", 0) or 0) == my_serial:
                    continue
            except Exception:
                continue
            if not Utils.IsAllyMobile(m) or Utils.IsPetMobile(m):
                continue            # pets get bandages; only characters get spells
            frac = self._HpFrac(m)
            if frac is None or frac >= self.GUILD_CHAR_HP_PCT:
                continue
            self.api.CancelTarget()
            self.api.CastSpell('Greater Heal')
            if self.api.WaitForTarget(timeout=2.2):
                self.api.Target(m.Serial)
                Utils.SetTimer('guildHealTimer', 3.0)
                return True
            Utils.SetTimer('guildHealTimer', 1.5)   # acquisition failed - retry soon
            return False
        return False

    def _BandageMobile(self, m):
        """Use one bandage on `m` - recorded vet sequence from Training.py:
        cancel any stale cursor, UseObject, 0.6s target-cursor grace, then
        Target by serial (WaitForTarget proved unreliable in this client).
        Re-applies after a 1.4s pad so each bandage lands as the fixed 2.0s
        bandage timer expires: 0.6s wait + 1.4s delay = one 2.0s cycle."""
        if not Utils.CheckTimer('petBandageTimer'):
            return False
        bp = Utils.GetBackpack()
        bandage = self.api.FindType(bandageItemID, bp)
        if not bandage:
            return False
        bandage_serial = bandage.Serial if hasattr(bandage, "Serial") else bandage
        if self.api.HasTarget():
            self.api.CancelTarget()
        self.api.UseObject(bandage_serial)
        time.sleep(self.BANDAGE_TARGET_WAIT)       # target cursor grace / latency
        self.api.Target(m.Serial)
        Utils.SetTimer('petBandageTimer', self.BANDAGE_REAPPLY_DELAY)
        return True
