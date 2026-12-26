import time

from _Classes.Class_Mage import Class_Mage
import _Functions.Functions as Functions
from _Data.Data_Items import bandageItemID, FACETS


class Class_BardTamer(Class_Mage):
    """
    Mage-combat Tamer (build: Animal Taming 120 / Animal Lore 120 / Veterinary 100 /
    Magery 100 / Meditation 70 / Musicianship 120 / Discordance 120).

    Behaves like the Archer Tamer (pet bodyguard + rail walking + overweight recall)
    but with the Mage's combat logic: Energy Bolt casting, target stickiness, LOS
    gating, corpse tracking / safe looting and out-of-combat meditation - all
    inherited from Class_Mage.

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
        self.name = "BardTamer"
        self.is_bard = True          # bard debuff step (Class_Mage)
        self.offensive_spells = False  # Bard Tamer: no Energy Bolt / Wither - mana reserved for Remote Cure + Greater Heal
        self.bard_skill = "Discordance"  # detected on start: Discordance / Peacemaking / Provocation
        self.mana_reserve = 30        # keep this much mana for Remote Cure (10) + Greater Heal (11)
        self.kites_enemies = True    # kite like the Mage; hug the pet only when it's hurt
        self._petAggroHoldSerial = 0  # target whose first spell was already held
        self._petAttackSerial = 0     # target the guard-mode pet was already sent at
        self._leashChasing = False    # mid-chase: keep going until the pet is beside us
        # Door-aware leash-chase state (see ReturnToPetIfFar / _LeashChaseStep)
        self._chaseStart = 0.0          # time.time() when the current chase began
        self._chaseLastPos = None       # last tick's player position (stall watch)
        self._chaseStallSince = 0.0     # when the current no-movement streak began
        self._chaseLastDest = None      # (x, y) we last issued pathfinding for
        self._chaseLastPathAt = 0.0     # when we last (re)issued pathfinding
        self._chaseDoorTries = 0        # door opens attempted in this chase episode
        self._chaseLastDoorAt = 0.0     # cooldown anchor between door attempts
        self._chaseBackoffUntil = 0.0   # backing off (moving away) until this time
        self._chaseBackoffDir = ""      # compass direction of the current back-off
        self._leashPausedUntil = 0.0    # leash give-up cooldown: no chasing until then
        self._careSerial = 0          # mobile we're currently caring for (follow/bandage)
        self._careFollowing = False   # True while AutoFollow is active on the care target

    def on_start(self):
        print("[BardTamer] Starting operations...")
        self._DetectBardSkill()
        self.api.SysMsg(f"Bard Tamer: bard skill = {self.bard_skill} (no offensive spells; mana reserved for Remote Cure / Greater Heal).", 33)

    # ------------------------------------------------------------------ #
    #  Main Loop (same shape as the Mage, pet care swapped for bandages)
    # ------------------------------------------------------------------ #
    def main_loop(self):
        if not self.api.Player or self.api.Player.IsDead:
            return

        # 1. Self heal / cure + bandage on self (every tick)
        self.HandleMageHealing()
        Functions.HandleHealing()

        # 2. Overweight recall check - if we recall home, skip this tick
        if Functions.HandleCombatOverweightRecall(self):
            self.api.Pause(0.5)
            return

        # 3a. Emergency break: if a PROTECTED mobile (own pet, guild character or
        #     one of their pets) is swinging at us - e.g. after a manual misclick -
        #     recall home. Pets do not follow player recalls, so the distance resets
        #     and it calms down; GetAggressiveMobs will never re-target it anyway.
        if Functions.GetProtectedAggressors():
            now = time.time()
            if now - self._petFrenzyRecallAt > 60.0:
                self._petFrenzyRecallAt = now
                self.api.SysMsg("Tamer: a friendly (guild char/pet) is attacking me! Emergency recall to break the loop.", 29)
                Functions.SetWarModeSafe(False)
                self.api.CancelTarget()
                self.lastTargetSerial = 0
                if Functions.HandleCombatOverweightRecall(self, force=True):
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
        mobs = Functions.GetAggressiveMobs()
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

    # Door-aware chase. The old chase re-ran Functions.RunToTile toward the pet's
    # tile; when a closed door blocked the route the client pathfinder failed
    # and RunToTile fell through to its directional-run fallback, which
    # sprinted us into the wall on the wrong side (the "Opening door..." spam
    # next to a carve loop). The chase now owns its own movement: entity/tile
    # pathfinding ONLY - a no-route or stalled result goes to recovery
    # (open the blocking door -> back off -> eventually give up), never to
    # directional running at a wall.
    LEASH_STALL_SEC = 3.0        # s of no player movement while chasing -> intervene
    LEASH_REPATH_SEC = 0.8       # s between pathfind re-issues (same cadence as RunToTile)
    LEASH_DOOR_SCAN_DIST = 5     # tiles - scan radius for a blocking door
    LEASH_DOOR_MAX_TRIES = 2     # door opens per chase episode before backing off for good
    LEASH_DOOR_COOLDOWN = 2.5    # s between two door UseObject calls
    LEASH_BACKOFF_SEC = 1.2      # s of backing away after a failed door attempt
    LEASH_GIVEUP_SEC = 40.0      # chase this long without arriving -> pause the leash
    LEASH_PAUSED_SEC = 30.0      # s the leash stays off after giving up, then retries

    def ReturnToPetIfFar(self):
        """
        Pet leash: tamed pets follow us, but a stuck pet (or one busy fighting
        somewhere else) does not - and then rail walking drags us away and
        leaves it behind. Once the pet is more than PET_LEASH_DIST tiles away
        we chase it and KEEP going until it is right next to us
        (PET_ARRIVE_DIST) - not just until 10 tiles.

        The chase is door-aware (see the LEASH_* constants above): it paths to
        the LIVE pet (PathfindEntity) while the client can see it and to its
        last known position (Functions.GetPetLastKnown) while it cannot; if we
        stall (closed door / unreachable spot) it opens a nearby door, backs
        off and retries, and after LEASH_GIVEUP_SEC without success it pauses
        the leash entirely so rail walking / meditation continue instead of
        grinding against a wall forever. Returns True while repositioning
        (the caller then skips meditation / rail walking for this tick).
        """
        now = time.time()
        if now < self._leashPausedUntil:
            return False
        try:
            px, py = int(self.api.Player.X), int(self.api.Player.Y)
        except Exception:
            return False

        pet = Functions.GetCachedPet()
        if pet is not None:
            # Pet in client sight - chase its live position
            try:
                x, y = int(pet.X), int(pet.Y)
                z = getattr(pet, "Z", None)
                dist = getattr(pet, "Distance", None)
                if dist is None:
                    dist = Functions.Distance(px, py, x, y)
            except Exception:
                return False
            if dist <= self.PET_ARRIVE_DIST:
                self._ResetLeashChase()
                return False
            if not self._leashChasing and dist <= self.PET_LEASH_DIST:
                return False   # close enough - no jitter-chasing
        else:
            # Pet NOT in client sight (stuck in another room etc.) - chase its
            # last known position so we don't rail-walk past and lose it for good
            last = Functions.GetPetLastKnown()
            if last is None:
                self._ResetLeashChase()
                return False
            x, y, z, _age = last
            if Functions.Distance(px, py, x, y) <= self.PET_ARRIVE_DIST + 1.0:
                # At the last known spot and the pet is still unseen - stop and wait
                self._ResetLeashChase()
                return False

        # Begin / continue the chase
        if not self._leashChasing:
            self._leashChasing = True
            self._chaseStart = now
        if now - self._chaseStart > self.LEASH_GIVEUP_SEC:
            # Unreachable (locked room, wrong Z-level, ...): stop grinding and
            # let the role work again; retry once the pause expires (state was
            # reset, so door tries and all timers start fresh).
            self._leashPausedUntil = now + self.LEASH_PAUSED_SEC
            self._ResetLeashChase()
            self.api.SysMsg("Tamer: can't reach my pet - pausing the leash chase, will retry shortly.", 33)
            return False
        return self._LeashChaseStep(px, py, x, y, z, pet, now)

    def _LeashChaseStep(self, px, py, tx, ty, tz, pet, now):
        """One tick of leash-chase movement. Always returns True (still repositioning)."""
        # 1) Backing off after a failed door attempt: keep moving away, no pathing.
        if now < self._chaseBackoffUntil:
            if self._chaseBackoffDir:
                self._LeashMove(self._chaseBackoffDir)
            return True

        # 2) Stall watch: no player movement for LEASH_STALL_SEC -> intervene.
        cur = (px, py)
        if self._chaseLastPos == cur:
            if self._chaseStallSince == 0.0:
                self._chaseStallSince = now
            elif now - self._chaseStallSince >= self.LEASH_STALL_SEC:
                return self._LeashStallIntervene(px, py, tx, ty, now)
        else:
            self._chaseLastPos = cur
            self._chaseStallSince = 0.0

        # 3) Normal chase movement: (re)issue client pathfinding when idle, the
        #    target tile changed, or the repath interval elapsed.
        active = False
        try:
            active = bool(self.api.Pathfinding())
        except Exception:
            active = False
        dest_changed = (tx, ty) != self._chaseLastDest
        due = now - self._chaseLastPathAt >= self.LEASH_REPATH_SEC
        if active and not dest_changed and not due:
            return True   # client pathfinder is already working on this target
        if not self._IssuePetPath(pet, tx, ty, tz):
            # No route at all (door closed / unreachable): recover immediately
            # instead of standing still or running at the wall.
            return self._LeashStallIntervene(px, py, tx, ty, now)
        self._chaseLastDest = (tx, ty)
        self._chaseLastPathAt = now
        return True

    def _IssuePetPath(self, pet, tx, ty, tz):
        """
        (Re)issue client pathfinding toward the pet: entity-first while it is
        in sight, tile-form otherwise. Returns True when a route was found.

        PathfindEntity's doc example passes the mobile object while its type
        hint says serial - try the object first, fall back to the serial, then
        to plain tile pathfinding (which also covers the pet-unseen branch).
        """
        if pet is not None:
            serial = 0
            try:
                serial = int(getattr(pet, "Serial", 0) or 0)
            except Exception:
                serial = 0
            args = (pet, serial) if serial else (pet,)
            for arg in args:
                try:
                    return bool(self.api.PathfindEntity(arg))
                except Exception:
                    continue
        try:
            if tz is not None:
                return bool(self.api.Pathfind(tx, ty, tz))
            return bool(self.api.Pathfind(tx, ty))
        except Exception:
            return False

    def _LeashStallIntervene(self, px, py, tx, ty, now):
        """Stuck while chasing: cancel the stuck pathing, try a door, else back off."""
        try:
            if self.api.Pathfinding():
                self.api.CancelPathfinding()
        except Exception:
            pass
        self._chaseStallSince = 0.0
        self._chaseLastPos = None
        self._chaseLastDest = None

        # Try to open a nearby door first - a closed door is the usual reason a
        # route to a visible pet fails. Best effort: doors are items carrying
        # IsDoor item data; a locked door simply won't open and we back off.
        if (self._chaseDoorTries < self.LEASH_DOOR_MAX_TRIES
                and now - self._chaseLastDoorAt >= self.LEASH_DOOR_COOLDOWN):
            door_serial = self._FindNearbyDoor(px, py)
            if door_serial:
                self._chaseDoorTries += 1
                self._chaseLastDoorAt = now
                try:
                    self.api.UseObject(door_serial)
                    self.api.SysMsg("Tamer: opening a nearby door to reach my pet.", 33)
                except Exception:
                    pass
                return True

        # No door to open (or tries exhausted): back away from the target for a
        # moment, then the chase resumes and paths again from a new angle. This
        # is the "never hammer the wall" behavior.
        self._chaseBackoffUntil = now + self.LEASH_BACKOFF_SEC
        self._chaseBackoffDir = self._AwayDirFrom(px, py, tx, ty)
        self._LeashMove(self._chaseBackoffDir)
        return True

    def _FindNearbyDoor(self, px, py):
        """Serial of the closest unopened door item within LEASH_DOOR_SCAN_DIST, else None."""
        try:
            items = self.api.GetItemsOnGround(self.LEASH_DOOR_SCAN_DIST) or []
        except Exception:
            return None
        best_serial = 0
        best_dist = 999.0
        for it in items:
            try:
                if getattr(it, "Opened", False):
                    continue
                data = it.GetItemData()
                if data is None or not getattr(data, "IsDoor", False):
                    continue
                d = Functions.Distance(px, py, int(it.X), int(it.Y))
                if d < best_dist:
                    best_dist = d
                    best_serial = int(getattr(it, "Serial", 0) or 0)
            except Exception:
                continue
        return best_serial or None

    def _AwayDirFrom(self, px, py, tx, ty):
        """Compass direction that moves AWAY from (tx, ty) - used for backing off."""
        adx, ady = px - tx, py - ty
        if adx == 0 and ady == 0:
            return "North"
        if abs(adx) >= 2 and abs(ady) >= 2:
            if adx > 0 and ady > 0:
                return "Southeast"
            if adx > 0 and ady < 0:
                return "Northeast"
            if adx < 0 and ady > 0:
                return "Southwest"
            return "Northwest"
        if adx > 0:
            return "East"
        if adx < 0:
            return "West"
        if ady > 0:
            return "South"
        return "North"

    def _LeashMove(self, direction):
        """Directional step for the back-off (Run - or Walk on Felucca, per project rules)."""
        try:
            if FACETS.get(self.api.GetMap(), "") == "Felucca":
                self.api.Walk(direction)
            elif hasattr(self.api, "Run"):
                self.api.Run(direction)
            else:
                self.api.Walk(direction)
        except Exception:
            pass

    def _ResetLeashChase(self):
        """Clear all chase state (arrived, given up, or pet gone out of memory)."""
        self._leashChasing = False
        self._chaseStart = 0.0
        self._chaseLastPos = None
        self._chaseStallSince = 0.0
        self._chaseLastDest = None
        self._chaseLastPathAt = 0.0
        self._chaseDoorTries = 0
        self._chaseLastDoorAt = 0.0
        self._chaseBackoffUntil = 0.0
        self._chaseBackoffDir = ""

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
        Functions.SetWarModeSafe(True)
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
                d = Functions.Distance(int(self.api.Player.X), int(self.api.Player.Y),
                                   int(m.X), int(m.Y))
            return d
        except Exception:
            return 999.0

    def _HoldForPetCare(self):
        """
        Tamer exception to the combat back-off (the shared Mage combat loop
        checks this before kiting): when we have Veterinary (> 30), we are not
        hurt ourselves, and we are tending / bandaging our pet, we hold beside
        the pet instead of backing off. The care mode's AutoFollow keeps us
        attached to it (continue following the pet); running away mid-bandage
        strands the pet and drags the fight elsewhere, which is more dangerous
        than holding.
        """
        if Functions.GetSkill('Veterinary') <= 30.0:
            return False
        try:
            hits = getattr(self.api.Player, "Hits", 0) or 0
            hits_max = getattr(self.api.Player, "HitsMax", 0) or 0
        except Exception:
            return False
        if hits_max <= 0 or hits < hits_max * 0.70:
            return False    # hurt - self-heal first; normal back-off rules apply
        # Tending / bandaging the pet: care mode active this tick, or the pet
        # is still below the bandage threshold (mid-care-cycle even if this
        # tick's care check did not engage).
        if self._careSerial or self._careFollowing:
            return True
        pet = Functions.GetCachedPet()
        frac = self._HpFrac(pet) if pet is not None else None
        return frac is not None and frac < self.PET_BANDAGE_HP_PCT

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
        pet = Functions.GetCachedPet()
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
                Functions.RunToTile(x, y, z, exact=True)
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
        pet = Functions.GetCachedPet()
        my_pet_serial = int(getattr(pet, "Serial", 0) or 0) if pet is not None else 0
        best = None
        for m in mobiles:
            try:
                s = int(getattr(m, "Serial", 0) or 0)
            except Exception:
                continue
            if not s or s == my_serial or s == my_pet_serial:
                continue
            if not Functions.IsAllyMobile(m) or not Functions.IsPetMobile(m):
                continue
            if getattr(m, "IsDead", False):
                continue
            frac = self._HpFrac(m)
            if frac is None or frac >= self.GUILD_PET_HP_PCT:
                continue
            if best is None or self._DistTo(m) < self._DistTo(best):
                best = m
        return best

    def _DetectBardSkill(self):
        """Pick the bard skill this character actually has (highest value of
        Discordance / Peacemaking / Provocation) - checked once on start."""
        best, best_val = "Discordance", -1.0
        for skill in ("Discordance", "Peacemaking", "Provocation"):
            val = Functions.GetSkill(skill)
            if val > best_val:
                best, best_val = skill, val
        self.bard_skill = best
        return best

    def _GreatHealAllies(self, mobiles):
        """Remote Cure / Greater Heal the first ally (character OR pet) below
        GUILD_CHAR_HP_PCT, or the first poisoned ally. Mana is reserved for
        these two spells (see mana_reserve)."""
        if not mobiles or not Functions.CheckTimer('guildHealTimer'):
            return False
        magery = Functions.GetSkill('Magery')
        mana = getattr(self.api.Player, "Mana", 0) or 0
        if magery < 50.0:
            return False
        my_serial = int(getattr(self.api.Player, "Serial", 0) or 0)
        for m in mobiles:
            try:
                if int(getattr(m, "Serial", 0) or 0) == my_serial:
                    continue
            except Exception:
                continue
            if not Functions.IsAllyMobile(m):
                continue
            # Remote Cure first: poisoned ally (10 mana), then Greater Heal (11).
            if getattr(m, "IsPoisoned", False) and mana >= 10:
                self.api.CancelTarget()
                self.api.CastSpell('Remote Cure')
                if self.api.WaitForTarget(timeout=2.0):
                    self.api.Target(m.Serial)
                    Functions.SetTimer('guildHealTimer', 3.0)
                    return True
                Functions.SetTimer('guildHealTimer', 1.5)
                return False
            frac = self._HpFrac(m)
            if frac is None or frac >= self.GUILD_CHAR_HP_PCT or mana < 11:
                continue
            self.api.CancelTarget()
            self.api.CastSpell('Greater Heal')
            if self.api.WaitForTarget(timeout=2.2):
                self.api.Target(m.Serial)
                Functions.SetTimer('guildHealTimer', 3.0)
                return True
            Functions.SetTimer('guildHealTimer', 1.5)   # acquisition failed - retry soon
            return False
        return False

    def _BandageMobile(self, m):
        """Use one bandage on `m` - recorded vet sequence from Training.py:
        cancel any stale cursor, UseObject, 0.6s target-cursor grace, then
        Target by serial (WaitForTarget proved unreliable in this client).
        Re-applies after a 1.4s pad so each bandage lands as the fixed 2.0s
        bandage timer expires: 0.6s wait + 1.4s delay = one 2.0s cycle."""
        if not Functions.CheckTimer('petBandageTimer'):
            return False
        bp = Functions.GetBackpack()
        bandage = self.api.FindType(bandageItemID, bp)
        if not bandage:
            return False
        bandage_serial = bandage.Serial if hasattr(bandage, "Serial") else bandage
        if self.api.HasTarget():
            self.api.CancelTarget()
        self.api.UseObject(bandage_serial)
        time.sleep(self.BANDAGE_TARGET_WAIT)       # target cursor grace / latency
        self.api.Target(m.Serial)
        Functions.SetTimer('petBandageTimer', self.BANDAGE_REAPPLY_DELAY)
        return True
