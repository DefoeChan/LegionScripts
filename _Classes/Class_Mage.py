import time
from collections import deque

from _Classes.Class_Base import ClassBase
from _Functions.RailWalker import RailWalker

# ML-era magery spells reach 10 tiles. Engage from there instead of closing in
# to MAGE_MAX_CAST_DIST (8); ArcherTamer keeps its own hold distance.
MAGE_SPELL_RANGE = 10

# Mage-combat back-off rule: ONLY step back when an enemy is DIRECTLY next to
# us (adjacent tile), and only 3 tiles. Backing off from MAGE_MIN_SAFE_DIST (5)
# was more dangerous than holding ground - it ran the mage away from its pet /
# into unknown terrain. ArcherTamer keeps its own wider kite settings.
MAGE_BACKOFF_TRIGGER_DIST = 1   # Chebyshev tiles; 1 = directly adjacent (m.Distance <= 1)
MAGE_BACKOFF_STEP = 3           # tiles stepped back when we do back off
from _Data.Data_Items import instruments
import _Functions.Functions as Functions


class Class_Mage(ClassBase):
    """
    Ranged Mage:
    - Kites enemies (never uses WarMode / API.Attack(), so the client never
      rushes into melee range).
    - Backs off ONLY when an aggressive mob is directly next to us (adjacent
      tile), with a short 3-tile step-back (MAGE_BACKOFF_* constants), and
      holds at MAGE_SPELL_RANGE (10) to cast Honor, debuffs and offensive
      spells safely from range.
    - Walks the facet rail whenever no hostile mobs are around (delegated to
      RailWalker, same as the Knight).

    Class_BardTamer subclasses this and flips is_bard = True to add
    the Discordance / Peacemaking debuff step before the spell rotation.
    """

    # Flipped to True by Class_BardTamer
    is_bard = False
    offensive_spells = True   # Bard Tamer sets False: no Energy Bolt / Wither

    # Roles can opt out of kiting entirely (kites_enemies = False), or suppress
    # the back-off per tick via _HoldForPetCare() - the Tamer holds beside its
    # pet while bandaging an injured pet instead of backing off.
    kites_enemies = True

    # Minimum seconds a target is held before re-evaluation (anti flip-flop)
    TARGET_HOLD_MIN_SEC = 4.0
    # Tiles the mage closes to / holds while casting. Roles can shorten it
    # (e.g. the Tamer holds at 9 to stay out of anything's reach).
    spell_range = MAGE_SPELL_RANGE

    def __init__(self, api):
        super().__init__(api)
        self.name = "Mage"

        # Combat state
        self.lastTargetSerial = 0
        self.lastTargetPos = None
        self.chaseStartTime = 0.0
        self.wasInCombat = False
        self.discordedTargets = {}      # {mob serial: expiry ts} for bard debuffs
        self._petFrenzyRecallAt = 0.0   # cooldown for the emergency recall
        self._noLosSince = {}           # {mob serial: ts we first lost LOS} - unreachable tracking
        self._castFailSerial = 0        # serial of the last failed targeted-spell acquisition
        self._castFailCount = 0         # consecutive acquisition failures on that serial
        self._targetHeldSince = 0.0     # ts the current target was (re)acquired - target stickiness
        self._meditateStartedAt = 0.0   # ts we started holding to meditate (0 = not meditating)
        self._meditateGiveUpUntil = 0.0 # cooldown after a failed meditation session
        self._meditateLastUse = 0.0     # ts of the last UseSkill('Meditation') call

        # Corpse tracking for safe looting (mage-combat experiment): remember up
        # to 10 death positions and loot them only when no mob with line of sight
        # is within 10 tiles, so we never sprint into a mob group for a corpse.
        self._mobWatch = {}             # {serial: (x, y, last_seen_ts)}
        self._corpseQueue = deque()     # [(x, y), ...] death positions awaiting loot
        self._corpseArrivedAt = 0.0     # ts we stood on the current corpse (autoloot pause)
        self._corpseAttemptPos = None   # corpse pos we are currently trying to reach
        self._corpseAttemptStart = 0.0  # ts we started trying to reach it

        # Rail walking (delegated to RailWalker)
        self.rail_walker = RailWalker(api, self)

        # Attributes expected by Functions.HandleCombatOverweightRecall via hasattr()
        self.activeWaypoints = []
        self.activeAreaName = ""
        self.currentWaypointIndex = -1
        self.combatWaitingAtHome = False
        self.current_hunting_rune_index = 0   # rotated per unload by HandleCombatOverweightRecall

    def on_start(self):
        print("[Mage] Starting operations...")
        self.api.SysMsg("Mage: Kiting Combat + Rail Walking active.", 33)

    # ------------------------------------------------------------------ #
    #  Main Loop
    # ------------------------------------------------------------------ #
    def main_loop(self):
        if not self.api.Player or self.api.Player.IsDead:
            return

        # 1. Self heal / cure / pet care (always available, even out of combat)
        self.HandleMageHealing()
        Functions.HandleHealing()
        Functions.HandlePetHealing()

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
                self.api.SysMsg("Mage: a friendly (guild char/pet) is attacking me! Emergency recall to break the loop.", 29)
                Functions.SetWarModeSafe(False)
                self.api.CancelTarget()
                self.lastTargetSerial = 0
                if Functions.HandleCombatOverweightRecall(self, force=True):
                    self.api.Pause(0.5)
                    return

        # 3. Combat vs. Rail Walking
        mobs = Functions.GetAggressiveMobs()
        self._updateMobWatch(mobs)
        if len(mobs) > 0 or self._corpseQueue:
            if len(mobs) > 0 and not self.wasInCombat:
                self.wasInCombat = True
                self.api.SysMsg('Mage: Combat engaged!', 33)
            self.HandleMageCombat()
        else:
            if self.wasInCombat:
                self.wasInCombat = False
                self.api.Pause(2.0)
            # Not in danger: top mana back up to 90% before moving on to the next target
            if self.HandleMeditation():
                self.api.Pause(1.0)
                return
            # No mobs - walk the rail
            self.rail_walker.main_loop()

    # ------------------------------------------------------------------ #
    #  Mana Recovery (out of combat)
    # ------------------------------------------------------------------ #
    MANA_MEDITATE_PCT = 0.90        # hold and regen until mana >= 90% of ManaMax
    MEDITATE_TIMEOUT_SEC = 180.0    # give up if regen is not happening (safety)
    MEDITATE_GIVEUP_SEC = 300.0     # how long to skip meditation after a timeout

    def HandleMeditation(self):
        """
        Out-of-combat mana top-off. The caller guarantees no aggressive mobs
        (not in danger), so we stand still in peace mode and explicitly use
        the Meditation skill until mana reaches 90% of ManaMax, THEN let rail
        walking / the next engagement resume.

        Safety: if regeneration is not happening (no Meditation skill, blocked
        spot, lag) we give up after MEDITATE_TIMEOUT_SEC and skip meditation
        for a few minutes instead of standing here forever.

        Returns True while still meditating this tick.
        """
        mana = getattr(self.api.Player, "Mana", None)
        manaMax = getattr(self.api.Player, "ManaMax", 0) or 0
        if mana is None or manaMax <= 0:
            return False
        if mana >= manaMax * self.MANA_MEDITATE_PCT:
            self._meditateStartedAt = 0.0
            return False

        now = time.time()
        if now < self._meditateGiveUpUntil:
            return False
        if Functions.GetSkill('Meditation') < 1.0:
            return False   # no Meditation skill: standing still would regen nothing

        if self._meditateStartedAt == 0.0:
            # First tick of a new session: stop moving, cancel targeting, go peace
            self._meditateStartedAt = now
            self._meditateLastUse = 0.0
            try:
                self.api.CancelPathfinding()
            except Exception:
                pass
            self.api.CancelTarget()
            Functions.SetWarModeSafe(False)
            self.api.SysMsg("Mage: Mana below 90% - holding to meditate.", 33)

        # Explicitly use the Meditation skill (re-triggered every 30s in case
        # the skill use got interrupted, e.g. by a bump or lag spike)
        if now - self._meditateLastUse >= 30.0:
            self._meditateLastUse = now
            if hasattr(self.api, "UseSkill"):
                self.api.UseSkill('Meditation')
        elif now - self._meditateStartedAt > self.MEDITATE_TIMEOUT_SEC:
            # Regen not happening - move on, but don't hammer meditation
            self._meditateStartedAt = 0.0
            self._meditateGiveUpUntil = now + self.MEDITATE_GIVEUP_SEC
            self.api.SysMsg("Mage: Meditation timed out - resuming patrol.", 33)
            return False
        return True

    # ------------------------------------------------------------------ #
    #  Corpse Tracking & Safe Looting
    # ------------------------------------------------------------------ #
    CORPSE_QUEUE_MAX = 10            # remember at most this many death positions
    CORPSE_LOOT_PAUSE_SEC = 2.0      # stand on a corpse this long for autoloot
    CORPSE_REACH_TIMEOUT_SEC = 25.0  # give up on an unreachable corpse
    WATCH_STALE_SEC = 120.0          # drop watch entries not seen for this long

    def ForgetCorpseMemory(self):
        """Drop ALL memorized fight/loot positions (corpse queue, dead-mob watch,
        no-LOS tracking, target hold). Called by Functions.HandleCombatOverweight-
        Recall once a home recall is confirmed: those corpses are back in the
        hunting area, and stale watch entries would otherwise get re-queued as
        unreachable loot when their serials vanish from the aggro scan."""
        self._corpseQueue.clear()
        self._mobWatch.clear()
        self._noLosSince.clear()
        self._corpseArrivedAt = 0.0
        self._corpseAttemptPos = None
        self._corpseAttemptStart = 0.0
        self._targetHeldSince = 0.0

    def _updateMobWatch(self, mobs):
        """
        Track aggressive mobs so we know WHERE fights ended. A serial that
        vanishes from the aggro list (10-tile scan) is either dead or moved
        away: confirm with FindObjectSafe - dead/gone => queue its last known
        position as a corpse to loot later, when the area is safe.
        """
        now = time.time()
        seen = set()
        for m in mobs:
            seen.add(m.Serial)
            mx, my = int(m.X), int(m.Y)
            if mx <= 0 or my <= 0:
                # Position unknown (API couldn't resolve it) - don't track it,
                # or a (0,0) "corpse" would end up queued later.
                continue
            self._mobWatch[m.Serial] = (mx, my, now)

        # Drop stale entries (alive but long out of scan range, or handled)
        for s in [s for s, v in self._mobWatch.items() if now - v[2] > self.WATCH_STALE_SEC]:
            self._mobWatch.pop(s, None)

        # Vanished serials: confirm death before queueing the spot
        for s in [s for s in self._mobWatch if s not in seen]:
            x, y, _ = self._mobWatch[s]
            try:
                obj = Functions.FindObjectSafe(s)
            except Exception:
                obj = None
            if obj is not None and not getattr(obj, "IsDead", False):
                continue          # alive, just out of aggro range - keep watching
            self._mobWatch.pop(s, None)
            self._enqueueCorpse(x, y)

    def _enqueueCorpse(self, x, y):
        """Queue a death position (max CORPSE_QUEUE_MAX, no near-duplicates)."""
        if x <= 0 or y <= 0:
            return                          # invalid/unknown coords - never route there
        for cx, cy in self._corpseQueue:
            if abs(cx - x) <= 1 and abs(cy - y) <= 1:
                return                      # corpse already queued (stacked kills)
        self._corpseQueue.append((x, y))
        while len(self._corpseQueue) > self.CORPSE_QUEUE_MAX:
            self._corpseQueue.popleft()

    def _HandleCorpseLooting(self, mobs):
        """
        Walk to queued corpses and let autoloot grab them - but ONLY when the
        area is clear: no aggressive mob WITH LINE OF SIGHT within 10 tiles.
        Mobs we cannot see (behind walls, etc.) do not block looting, and any
        visible threat keeps us in normal combat mode instead. Returns True
        while the mage is looting (or holding for autoloot) this tick.
        """
        if not self._corpseQueue:
            return False

        for m in mobs:
            if m.Distance > 10:
                continue
            try:
                has_los = bool(m.HasLineOfSightFrom())
            except Exception:
                has_los = True   # API without LOS support: treat as a threat
            if has_los:
                return False     # clear the area first - normal combat resumes

        px, py = int(self.api.Player.X), int(self.api.Player.Y)
        idx = min(range(len(self._corpseQueue)),
                  key=lambda i: Functions.Distance(px, py,
                                               self._corpseQueue[i][0], self._corpseQueue[i][1]))
        cx, cy = self._corpseQueue[idx]
        dist = Functions.Distance(px, py, cx, cy)

        if dist <= 2:
            # Standing on the corpse: give autoloot a moment, then move on
            if self._corpseArrivedAt == 0.0:
                self._corpseArrivedAt = time.time()
                self._corpseAttemptPos = None
            elif time.time() - self._corpseArrivedAt >= self.CORPSE_LOOT_PAUSE_SEC:
                self._corpseQueue.remove((cx, cy))
                self._corpseArrivedAt = 0.0
            return True

        # En route: give up on corpses we cannot reach (blocked, cleaned up, etc.)
        if self._corpseAttemptPos != (cx, cy):
            self._corpseAttemptPos = (cx, cy)
            self._corpseAttemptStart = time.time()
            self._corpseArrivedAt = 0.0
        elif time.time() - self._corpseAttemptStart > self.CORPSE_REACH_TIMEOUT_SEC:
            self._corpseQueue.remove((cx, cy))
            self._corpseAttemptPos = None
            self.api.SysMsg(f"Mage: corpse at ({cx},{cy}) unreachable - dropping it.", 33)
        else:
            Functions.RunToTile(cx, cy)
        return True

    def _HoldForPetCare(self):
        """
        Per-tick exception to the combat back-off (checked by HandleMageCombat
        before kiting): True = hold position instead of backing off. The base
        Mage never holds (no pet-care mode); the Tamer overrides this to hold
        beside its pet while bandaging an injured pet (vet > 30, not hurt).
        """
        return False

    # ------------------------------------------------------------------ #
    #  Ranged Combat
    # ------------------------------------------------------------------ #
    def HandleMageCombat(self):
        """
        Ranged Mage / Bard Tamer combat:
        - Never uses WarMode / API.Attack() so the client never rushes into melee range.
        - Backs off ONLY when an enemy is directly next to us (adjacent tile),
          with a short 3-tile step-back (MAGE_BACKOFF_TRIGGER_DIST / MAGE_BACKOFF_STEP).
        - Holds at 6-10 tiles to cast Honor, debuffs, and offensive spells safely from range.
        - Loots queued corpses only once the area is clear (see _HandleCorpseLooting).
        """
        mobs = Functions.GetAggressiveMobs()
        self._updateMobWatch(mobs)
        if self._HandleCorpseLooting(mobs):
            return

        if not mobs:
            return

        # 1. Back off ONLY when a mob is directly next to us (adjacent tile),
        #    with a short 3-tile step-back - backing off from further away was
        #    more dangerous than holding ground (ran us off the pet / into
        #    unknown terrain). A role can opt out of kiting entirely with
        #    kites_enemies = False, or suppress the back-off per tick via
        #    _HoldForPetCare() (the Tamer holds beside the pet while bandaging it).
        if self.kites_enemies and not self._HoldForPetCare():
            is_retreating = Functions.KiteFromEnemies(
                mobs,
                min_safe_dist=MAGE_BACKOFF_TRIGGER_DIST,
                max_cast_dist=self.spell_range,
                step_out=MAGE_BACKOFF_STEP,
            )
        else:
            is_retreating = False

        # 2. Heal / cure self (can be cast while retreating or at safe distance)
        if self.HandleMageHealing():
            return

        # If currently retreating from a melee mob right on top of us (<= 3 tiles), finish creating distance first
        if is_retreating and any(m.Distance <= 3 for m in mobs):
            return

        inRangeMobs = [m for m in mobs if m.Distance <= self.spell_range]
        now0 = time.time()

        # Target stickiness: hold the current target for TARGET_HOLD_MIN_SEC while
        # it is still valid (alive in the aggro list, not temp-ignored). Without
        # this, two mobs (e.g. one inside a house, one outside) make the mage
        # flip targets every tick, and every flip restarts pathfinding toward
        # whichever mob is momentarily closer/weaker.
        held = None
        if self.lastTargetSerial:
            ignUntil = Functions.tempIgnore.get(self.lastTargetSerial, 0.0)
            if now0 >= ignUntil:
                held = next((m for m in mobs if m.Serial == self.lastTargetSerial), None)

        if held is not None and now0 - self._targetHeldSince < self.TARGET_HOLD_MIN_SEC:
            targetToAttack = held
        else:
            # (Re)evaluate: prefer mobs we have line of sight to (a mob inside a
            # house should not pull us off the one outside), then lowest Hits.
            def _sel_key(m):
                try:
                    no_los = 0 if m.HasLineOfSightFrom() else 1
                except Exception:
                    no_los = 0
                return (no_los, getattr(m, "Hits", 100))
            pool = inRangeMobs if inRangeMobs else mobs
            targetToAttack = min(pool, key=_sel_key)
            self._targetHeldSince = now0   # each re-evaluation gets a fresh hold window

        self.lastTargetPos = (targetToAttack.X, targetToAttack.Y)
        if self.lastTargetSerial != targetToAttack.Serial:
            self.lastTargetSerial = targetToAttack.Serial
            self.chaseStartTime = now0
        else:
            if targetToAttack.Distance > self.spell_range:
                if now0 - self.chaseStartTime > 10.0:
                    Functions.tempIgnore[targetToAttack.Serial] = now0 + 15.0
                    self.lastTargetSerial = 0
                    return
            else:
                self.chaseStartTime = now0

        # 3. Line-of-sight gate: never spam spells at a mob we cannot see.
        #    Reposition toward it first; if LOS stays broken for 10s (behind a wall /
        #    across a door) temp-ignore it so we stop stalling and pick another fight.
        now = time.time()
        for s in [s for s, t in self._noLosSince.items() if now - t > 60.0]:
            self._noLosSince.pop(s, None)
        has_los = True
        try:
            has_los = bool(targetToAttack.HasLineOfSightFrom())
        except Exception:
            has_los = True   # API without LOS support: keep the old behavior
        if not has_los:
            first = self._noLosSince.setdefault(targetToAttack.Serial, now)
            if now - first > 10.0:
                Functions.tempIgnore[targetToAttack.Serial] = now + 20.0
                self._noLosSince.pop(targetToAttack.Serial, None)
                self.lastTargetSerial = 0
                self.api.CancelTarget()
                return
            Functions.RunToTile(targetToAttack.X, targetToAttack.Y)
            return
        self._noLosSince.pop(targetToAttack.Serial, None)

        # 4. Always Honor the target first if it is at full health
        Functions.TryHonorFullHealthTarget(targetToAttack)

        # 5. Move closer ONLY if target is beyond spell range (self.spell_range)
        if targetToAttack.Distance > self.spell_range:
            Functions.RunToTile(targetToAttack.X, targetToAttack.Y)
            return

        # 6. Bard debuff if Bard Tamer
        if self.is_bard:
            self.TryBardDebuffTarget(targetToAttack)

        # 7. Defensive / utility buffs (Attune Weapon)
        spellweaving = Functions.GetSkill('Spellweaving')
        mana = getattr(self.api.Player, "Mana", 100)
        if spellweaving >= 50.0 and mana >= 24 and Functions.CheckTimer('attuneWeaponTimer'):
            self.api.CancelTarget()
            self.api.CastSpell('Attune Weapon')
            Functions.SetTimer('attuneWeaponTimer', 60.0)
            Functions.SetTimer('mageCastTimer', 1.5)
            return

        # 8. Offensive spell rotation from safe ranged distance
        #    (Bard Tamer: offensive_spells is False - mana is reserved for
        #    Remote Cure / Greater Heal, never for Energy Bolt / Wither.)
        if not self.offensive_spells:
            return
        if not Functions.CheckTimer('mageCastTimer'):
            return

        magery = Functions.GetSkill('Magery')
        necro = Functions.GetSkill('Necromancy')
        nearbyCount = sum(1 for m in mobs if m.Distance <= 2)

        # Energy Bolt experiment (mage-combat branch): Energy Bolt is the main
        # combat spell (Magery 42+ spell; faster travel than Fireball, no arc).
        # Wither stays only as an AoE exception when swarmed at melee range.
        # Fireball-first variant was b20876c; old full rotation lives on master.
        if necro >= 60.0 and nearbyCount >= 2 and mana >= 23:
            self.api.CancelTarget()
            self.api.CastSpell('Wither')
            Functions.SetTimer('mageCastTimer', 2.2)
        elif magery >= 60.0 and mana >= 20:
            self._CastTargetedSpell('Energy Bolt', targetToAttack.Serial, 2.5, 2.1)

    # ------------------------------------------------------------------ #
    #  Targeted Spell Cast Helper
    # ------------------------------------------------------------------ #
    def _CastTargetedSpell(self, spellName, serial, wait_timeout, cast_delay):
        """
        Casts a targeted spell at `serial`. Returns True when the client acquired
        the target and it was applied, False when acquisition timed out (no LOS,
        out of range, target moved). Consecutive acquisition failures on the same
        mob temp-ignore it after 3 tries, so the mage never stands stuck spamming
        spells at an unreachable monster.
        """
        self.api.CancelTarget()
        self.api.CastSpell(spellName)
        now = time.time()
        if self.api.WaitForTarget(timeout=wait_timeout):
            self.api.Target(serial)
            self._castFailSerial = 0
            self._castFailCount = 0
            Functions.SetTimer('mageCastTimer', cast_delay)
            return True

        # Acquisition timed out - count consecutive failures per serial
        if self._castFailSerial == serial:
            self._castFailCount += 1
        else:
            self._castFailSerial = serial
            self._castFailCount = 1
        Functions.SetTimer('mageCastTimer', cast_delay)
        if self._castFailCount >= 3:
            Functions.tempIgnore[serial] = now + 15.0
            self._castFailSerial = 0
            self._castFailCount = 0
            self.lastTargetSerial = 0
        return False

    # ------------------------------------------------------------------ #
    #  Bard Debuff (Bard Tamer only)
    # ------------------------------------------------------------------ #
    def TryBardDebuffTarget(self, target):
        """Applies the detected bard skill (Discordance / Peacemaking / Provocation)."""
        if not target or target.Distance > 10:
            return False

        now = time.time()
        if target.Serial in self.discordedTargets and now < self.discordedTargets[target.Serial]:
            return False
        if not Functions.CheckTimer('bardDebuffTimer'):
            return False

        skill_to_use = getattr(self, "bard_skill", "Discordance")
        if Functions.GetSkill(skill_to_use) < 50.0:
            return False

        bp = Functions.GetBackpack()
        instrument = None
        for inst_id in instruments:
            found = self.api.FindType(inst_id, bp)
            if found:
                instrument = found
                break

        if not instrument:
            return False

        if hasattr(self.api, "UseSkill"):
            self.api.CancelTarget()
            self.api.UseSkill(skill_to_use)
            if self.api.WaitForTarget(timeout=1.5):
                if self.api.InJournal("What instrument shall you play"):
                    self.api.ClearJournal()
                    self.api.Target(instrument.Serial)
                    if self.api.WaitForTarget(timeout=1.5):
                        self.api.Target(target.Serial)
                else:
                    self.api.Target(target.Serial)
                # Provocation needs a second target: the mob to provoke against.
                if skill_to_use == "Provocation" and self.api.WaitForTarget(timeout=1.5):
                    others = [m for m in Functions.GetAggressiveMobs()
                              if m.Serial != target.Serial and m.Distance <= 10]
                    if others:
                        self.api.Target(min(others, key=lambda m: m.Distance).Serial)
        self.discordedTargets[target.Serial] = now + 20.0
        Functions.SetTimer('bardDebuffTimer', 6.0)
        self.api.Pause(0.25)
        return True

    # ------------------------------------------------------------------ #
    #  Self Healing
    # ------------------------------------------------------------------ #
    def HandleMageHealing(self):
        """Handles self-cure and self-healing for Mage / Bard Tamer roles."""
        if not Functions.CheckTimer('mageHealTimer'):
            return False

        magery = Functions.GetSkill('Magery')
        spirit_speak = Functions.GetSkill('Spirit Speak')
        spellweaving = Functions.GetSkill('Spellweaving')
        hits = getattr(self.api.Player, "Hits", 100)
        hits_max = getattr(self.api.Player, "HitsMax", 100)
        mana = getattr(self.api.Player, "Mana", 100)

        if getattr(self.api.Player, "IsPoisoned", False) and magery >= 40.0 and mana >= 10:
            self.api.CancelTarget()
            self.api.CastSpell('Cure')
            if self.api.WaitForTarget(timeout=2.0):
                self.api.TargetSelf()
            Functions.SetTimer('mageHealTimer', 2.0)
            return True

        if hits < (hits_max * 0.70):
            if magery >= 50.0 and mana >= 11:
                self.api.CancelTarget()
                self.api.CastSpell('Greater Heal')
                if self.api.WaitForTarget(timeout=2.2):
                    self.api.TargetSelf()
                Functions.SetTimer('mageHealTimer', 2.2)
                return True
            elif spirit_speak >= 50.0 and mana >= 10:
                self.api.CancelTarget()
                self.api.CastSpell('Spirit Speak')
                Functions.SetTimer('mageHealTimer', 2.5)
                return True

        if spellweaving >= 50.0 and hits < (hits_max * 0.90) and mana >= 24 and Functions.CheckTimer('giftOfRenewalTimer'):
            self.api.CancelTarget()
            self.api.CastSpell('Gift of Renewal')
            if self.api.WaitForTarget(timeout=2.0):
                self.api.TargetSelf()
            Functions.SetTimer('giftOfRenewalTimer', 30.0)
            Functions.SetTimer('mageHealTimer', 1.8)
            return True

        return False
