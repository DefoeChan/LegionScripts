import time

from _Roles.Role_Base import RoleBase
from _Roles.Role_RailWalker import Role_RailWalker
from _Data.Data_Config import MAGE_MIN_SAFE_DIST, MAGE_MAX_CAST_DIST
from _Data.Data_Items import instruments
import _Utils.Utils as Utils


class Role_Mage(RoleBase):
    """
    Ranged Mage:
    - Kites enemies (never uses WarMode / API.Attack(), so the client never
      rushes into melee range).
    - Backs off whenever an aggressive mob gets within MAGE_MIN_SAFE_DIST tiles
      and holds at MAGE_MAX_CAST_DIST to cast Honor, debuffs and offensive
      spells safely from range.
    - Walks the facet rail whenever no hostile mobs are around (delegated to
      Role_RailWalker, same as the Knight).

    Role_DiscordMage subclasses this and flips is_discord_mage = True to add
    the Discordance / Peacemaking debuff step before the spell rotation.
    """

    # Flipped to True by Role_DiscordMage
    is_discord_mage = False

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
        self._meditateStartedAt = 0.0   # ts we started holding to meditate (0 = not meditating)
        self._meditateGiveUpUntil = 0.0 # cooldown after a failed meditation session
        self._meditateLastUse = 0.0     # ts of the last UseSkill('Meditation') call

        # Rail walking (delegated to Role_RailWalker)
        self.rail_walker = Role_RailWalker(api, self)

        # Attributes expected by Utils.HandleCombatOverweightRecall via hasattr()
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
        Utils.HandleHealing()
        Utils.HandlePetHealing()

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
                self.api.SysMsg("Mage: a friendly (guild char/pet) is attacking me! Emergency recall to break the loop.", 29)
                Utils.SetWarModeSafe(False)
                self.api.CancelTarget()
                self.lastTargetSerial = 0
                if Utils.HandleCombatOverweightRecall(self, force=True):
                    self.api.Pause(0.5)
                    return

        # 3. Combat vs. Rail Walking
        mobs = Utils.GetAggressiveMobs()
        if len(mobs) > 0 or not Utils.CheckTimer('lootWaitTimer'):
            if not self.wasInCombat:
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
        if Utils.GetSkill('Meditation') < 1.0:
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
            Utils.SetWarModeSafe(False)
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
    #  Ranged Combat
    # ------------------------------------------------------------------ #
    def HandleMageCombat(self):
        """
        Ranged Mage / Discord Mage combat:
        - Never uses WarMode / API.Attack() so the client never rushes into melee range.
        - Backs off (kites) whenever any aggressive enemy gets within <= 5 tiles.
        - Holds at 6-8 tiles to cast Honor, debuffs, and offensive spells safely from range.
        """
        mobs = Utils.GetAggressiveMobs()
        if Utils.IsWaitingForLoot(mobs):
            return

        if not mobs:
            return

        # 1. Back off immediately if any aggressive mob gets too close (<= 5 tiles)
        is_retreating = Utils.KiteFromEnemies(mobs, min_safe_dist=MAGE_MIN_SAFE_DIST, max_cast_dist=MAGE_MAX_CAST_DIST)

        # 2. Heal / cure self (can be cast while retreating or at safe distance)
        if self.HandleMageHealing():
            return

        # If currently retreating from a melee mob right on top of us (<= 3 tiles), finish creating distance first
        if is_retreating and any(m.Distance <= 3 for m in mobs):
            return

        inRangeMobs = [m for m in mobs if m.Distance <= 10]
        targetToAttack = min(inRangeMobs, key=lambda m: getattr(m, "Hits", 100)) if inRangeMobs else mobs[0]

        if self.lastTargetSerial != targetToAttack.Serial:
            self.lastTargetSerial = targetToAttack.Serial
            self.lastTargetPos = (targetToAttack.X, targetToAttack.Y)
            self.chaseStartTime = time.time()
        else:
            self.lastTargetPos = (targetToAttack.X, targetToAttack.Y)
            if targetToAttack.Distance > 10:
                if time.time() - self.chaseStartTime > 10.0:
                    Utils.tempIgnore[targetToAttack.Serial] = time.time() + 15.0
                    self.lastTargetSerial = 0
                    return
            else:
                self.chaseStartTime = time.time()

        # Record the live target so IsWaitingForLoot holds near its corpse for autoloot after the kill
        Utils.NoteTarget(targetToAttack.Serial, targetToAttack.X, targetToAttack.Y)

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
                Utils.tempIgnore[targetToAttack.Serial] = now + 20.0
                self._noLosSince.pop(targetToAttack.Serial, None)
                self.lastTargetSerial = 0
                self.api.CancelTarget()
                return
            Utils.RunToTile(targetToAttack.X, targetToAttack.Y)
            return
        self._noLosSince.pop(targetToAttack.Serial, None)

        # 4. Always Honor the target first if it is at full health
        Utils.TryHonorFullHealthTarget(targetToAttack)

        # 5. Move closer ONLY if target is beyond max casting range (> 8 tiles)
        if targetToAttack.Distance > MAGE_MAX_CAST_DIST:
            Utils.RunToTile(targetToAttack.X, targetToAttack.Y)
            return

        # 6. Discordance / Peacemaking debuff if Discord Mage
        if self.is_discord_mage:
            self.TryBardDebuffTarget(targetToAttack)

        # 7. Defensive / utility buffs (Attune Weapon)
        spellweaving = Utils.GetSkill('Spellweaving')
        mana = getattr(self.api.Player, "Mana", 100)
        if spellweaving >= 50.0 and mana >= 24 and Utils.CheckTimer('attuneWeaponTimer'):
            self.api.CancelTarget()
            self.api.CastSpell('Attune Weapon')
            Utils.SetTimer('attuneWeaponTimer', 60.0)
            Utils.SetTimer('mageCastTimer', 1.5)
            return

        # 8. Offensive spell rotation from safe ranged distance
        if not Utils.CheckTimer('mageCastTimer'):
            return

        magery = Utils.GetSkill('Magery')
        eval_intel = Utils.GetEvalIntelSkill()
        necro = Utils.GetSkill('Necromancy')
        nearbyCount = sum(1 for m in mobs if m.Distance <= 2)

        if necro >= 60.0 and nearbyCount >= 2 and mana >= 23:
            self.api.CancelTarget()
            self.api.CastSpell('Wither')
            Utils.SetTimer('mageCastTimer', 2.2)
        elif eval_intel < 50.0 and magery >= 50.0 and mana >= 14:
            self._CastTargetedSpell('Mind Blast', targetToAttack.Serial, 2.4, 2.1)
        elif magery >= 70.0 and mana >= 40 and getattr(targetToAttack, "Hits", 0) > 60:
            self._CastTargetedSpell('Flamestrike', targetToAttack.Serial, 2.8, 2.4)
        elif magery >= 60.0 and mana >= 20:
            self._CastTargetedSpell('Energy Bolt', targetToAttack.Serial, 2.5, 2.1)
        elif magery >= 40.0 and mana >= 11:
            self._CastTargetedSpell('Lightning', targetToAttack.Serial, 2.0, 1.8)
        elif magery >= 30.0 and mana >= 9:
            self._CastTargetedSpell('Fireball', targetToAttack.Serial, 1.8, 1.6)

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
            Utils.SetTimer('mageCastTimer', cast_delay)
            return True

        # Acquisition timed out - count consecutive failures per serial
        if self._castFailSerial == serial:
            self._castFailCount += 1
        else:
            self._castFailSerial = serial
            self._castFailCount = 1
        Utils.SetTimer('mageCastTimer', cast_delay)
        if self._castFailCount >= 3:
            Utils.tempIgnore[serial] = now + 15.0
            self._castFailSerial = 0
            self._castFailCount = 0
            self.lastTargetSerial = 0
        return False

    # ------------------------------------------------------------------ #
    #  Bard Debuff (Discord Mage only)
    # ------------------------------------------------------------------ #
    def TryBardDebuffTarget(self, target):
        """Applies Discordance or Peacemaking for Discord Mage before/during combat."""
        if not target or target.Distance > 10:
            return False

        now = time.time()
        if target.Serial in self.discordedTargets and now < self.discordedTargets[target.Serial]:
            return False
        if not Utils.CheckTimer('bardDebuffTimer'):
            return False

        disc_skill = Utils.GetSkill('Discordance')
        peace_skill = Utils.GetSkill('Peacemaking')
        if disc_skill < 50.0 and peace_skill < 50.0:
            return False

        bp = Utils.GetBackpack()
        instrument = None
        for inst_id in instruments:
            found = self.api.FindType(inst_id, bp)
            if found:
                instrument = found
                break

        if not instrument:
            return False

        skill_to_use = 'Discordance' if disc_skill >= peace_skill else 'Peacemaking'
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
        self.discordedTargets[target.Serial] = now + 20.0
        Utils.SetTimer('bardDebuffTimer', 6.0)
        self.api.Pause(0.25)
        return True

    # ------------------------------------------------------------------ #
    #  Self Healing
    # ------------------------------------------------------------------ #
    def HandleMageHealing(self):
        """Handles self-cure and self-healing for Mage / Discord Mage roles."""
        if not Utils.CheckTimer('mageHealTimer'):
            return False

        magery = Utils.GetSkill('Magery')
        spirit_speak = Utils.GetSkill('Spirit Speak')
        spellweaving = Utils.GetSkill('Spellweaving')
        hits = getattr(self.api.Player, "Hits", 100)
        hits_max = getattr(self.api.Player, "HitsMax", 100)
        mana = getattr(self.api.Player, "Mana", 100)

        if getattr(self.api.Player, "IsPoisoned", False) and magery >= 40.0 and mana >= 10:
            self.api.CancelTarget()
            self.api.CastSpell('Cure')
            if self.api.WaitForTarget(timeout=2.0):
                self.api.TargetSelf()
            Utils.SetTimer('mageHealTimer', 2.0)
            return True

        if hits < (hits_max * 0.70):
            if magery >= 50.0 and mana >= 11:
                self.api.CancelTarget()
                self.api.CastSpell('Greater Heal')
                if self.api.WaitForTarget(timeout=2.2):
                    self.api.TargetSelf()
                Utils.SetTimer('mageHealTimer', 2.2)
                return True
            elif spirit_speak >= 50.0 and mana >= 10:
                self.api.CancelTarget()
                self.api.CastSpell('Spirit Speak')
                Utils.SetTimer('mageHealTimer', 2.5)
                return True

        if spellweaving >= 50.0 and hits < (hits_max * 0.90) and mana >= 24 and Utils.CheckTimer('giftOfRenewalTimer'):
            self.api.CancelTarget()
            self.api.CastSpell('Gift of Renewal')
            if self.api.WaitForTarget(timeout=2.0):
                self.api.TargetSelf()
            Utils.SetTimer('giftOfRenewalTimer', 30.0)
            Utils.SetTimer('mageHealTimer', 1.8)
            return True

        return False
