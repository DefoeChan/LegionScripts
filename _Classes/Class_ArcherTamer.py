from _Classes.Class_Base import ClassBase
import _Functions.Functions as Functions
import time
from _Data.Data_Items import *
from _Data.Data_Config import MAGE_MIN_SAFE_DIST, MAGE_MAX_CAST_DIST, chivHealCooldownSec
from _Functions.RailWalker import RailWalker

BOW_RANGE = 10.0        # max bow range in tiles
CHASE_TIMEOUT = 10.0    # seconds to chase a target out of range before ignoring it
AMMO_WARN_COOLDOWN = 120.0


class Class_ArcherTamer(ClassBase):
    def __init__(self, api):
        super().__init__(api)
        self.name = "Archer Tamer"

        # Combat state
        self.lastTargetSerial = 0
        self.lastTargetPos = None
        self.chaseStartTime = 0.0
        self.wasInCombat = False
        self._ammoWarnAt = 0.0

        # Rail walking (delegated to RailWalker)
        self.rail_walker = RailWalker(api, self)

        # Attributes expected by Functions.HandleCombatOverweightRecall via hasattr()
        self.activeWaypoints = []
        self.activeAreaName = ""
        self.currentWaypointIndex = -1
        self.combatWaitingAtHome = False
        self.current_hunting_rune_index = 0   # rotated per unload by HandleCombatOverweightRecall
        self._petFrenzyRecallAt = 0.0         # cooldown for the emergency pet-frenzy recall

    def on_start(self):
        print("[Archer Tamer] Starting operations...")
        self.api.SysMsg("Archer Tamer: archery kiting + rail walking active.", 33)
        self.CheckAndSwitchBow()

    # ------------------------------------------------------------------ #
    #  Main Loop
    # ------------------------------------------------------------------ #
    def main_loop(self):
        if not self.api.Player or self.api.Player.IsDead:
            return

        # 1. Chivalry heal (Cleanse by Fire / Close Wounds) + bandages + pet
        self.HandleChivalryHealing()
        Functions.HandleHealing()
        Functions.HandlePetHealing()

        # 2. Overweight recall check - if we recall home, skip this tick
        if Functions.HandleCombatOverweightRecall(self):
            self.api.Pause(0.5)
            return

        # 3a. Emergency break: a PROTECTED mobile (own pet, guild char or its
        #     pet) is swinging at us - e.g. after a manual misclick. Recall home
        #     to reset the distance and calm it down.
        if Functions.GetProtectedAggressors():
            now = time.time()
            if now - self._petFrenzyRecallAt > 60.0:
                self._petFrenzyRecallAt = now
                self.api.SysMsg("Archer Tamer: a friendly (guild char/pet) is attacking me! Emergency recall to break the loop.", 29)
                Functions.SetWarModeSafe(False)
                self.api.CancelTarget()
                self.lastTargetSerial = 0
                if Functions.HandleCombatOverweightRecall(self, force=True):
                    self.api.Pause(0.5)
                    return

        # 3. Combat vs. Rail Walking
        mobs = Functions.GetAggressiveMobs()
        if len(mobs) > 0 or not Functions.CheckTimer('lootWaitTimer'):
            if not self.wasInCombat:
                self.wasInCombat = True
                self.api.SysMsg('Archer Tamer: Combat engaged!', 33)
            self.HandleRangedCombat()
        else:
            if self.wasInCombat:
                self.wasInCombat = False
                self.api.Pause(2.0)
            # No mobs - walk the rail
            self.rail_walker.main_loop()

    # ------------------------------------------------------------------ #
    #  Chivalry (this build runs 80+ Chivalry)
    # ------------------------------------------------------------------ #
    def HandleChivalryHealing(self):
        """Cleanse by Fire when poisoned, Close Wounds below threshold."""
        if Functions.GetSkill('Chivalry') < 30.0 or not Functions.CheckTimer('chivHealTimer'):
            return False

        if self.api.Player.IsPoisoned and self.api.Player.Mana >= 10:
            self.api.CancelTarget()
            self.api.CastSpell('Cleanse by Fire')
            if self.api.WaitForTarget(timeout=2.0):
                self.api.TargetSelf()
                Functions.SetTimer('chivHealTimer', chivHealCooldownSec)
                self.api.Pause(0.35)
                return True

        healingSkill = Functions.GetSkill('Healing')
        hits_max = getattr(self.api.Player, "HitsMax", 100)
        # Close Wounds at <= 70% HP if bandaging, or <= 85% HP on Chivalry alone
        healThreshold = (hits_max * 0.70) if healingSkill >= 30.0 else (hits_max * 0.85)

        if self.api.Player.Hits < healThreshold and self.api.Player.Mana >= 10:
            self.api.CancelTarget()
            self.api.CastSpell('Close Wounds')
            if self.api.WaitForTarget(timeout=2.0):
                self.api.TargetSelf()
                Functions.SetTimer('chivHealTimer', chivHealCooldownSec)
                self.api.Pause(0.35)
                return True

        return False

    def HandleChivalryCombatSpells(self, target, pre_cast_delay=0.0):
        """Offensive Chivalry: Enemy of One damage buff (needs 60+ Chiv).
        pre_cast_delay: optional pause before casting so the pet engages the
        target first and takes aggro before we add spell damage on top."""
        chiv = Functions.GetSkill('Chivalry')
        mana = getattr(self.api.Player, "Mana", 100)
        if chiv >= 60.0 and mana >= 15 and Functions.CheckTimer('enemyOfOneTimer'):
            if pre_cast_delay > 0:
                self.api.Pause(pre_cast_delay)
            self.api.CancelTarget()
            self.api.CastSpell('Enemy of One')
            if self.api.WaitForTarget(timeout=2.4):
                self.api.Target(target.Serial)
            Functions.SetTimer('enemyOfOneTimer', 120.0)   # spell lasts ~2 min
            return True
        return False

    # ------------------------------------------------------------------ #
    #  Bow equipment & ammo
    # ------------------------------------------------------------------ #
    def GetEquippedWeapon(self):
        for layer in ('1H', '2H'):
            item = Functions.FindLayerItem(layer)
            if item is not None:
                return item
        return None

    def HasBowEquipped(self):
        w = self.GetEquippedWeapon()
        return bool(w and (w.Graphic in bowIDs or w.Graphic in crossbowIDs))

    def CheckAndSwitchBow(self):
        """Equip a bow/crossbow when one is not equipped and ammo exists."""
        if not Functions.CheckTimer('weaponSwapTimer') or self.HasBowEquipped():
            return
        bp = Functions.GetBackpack()
        arrows = Functions.CountTypeInContainer(arrowItemID, bp)
        bolts = Functions.CountTypeInContainer(boltItemID, bp)
        for item in Functions.GetAllContainerItems(bp):
            if item.Graphic in bowIDs and arrows > 0:
                Functions.SetTimer('weaponSwapTimer', 3.0)
                Functions.EquipItemSafe(item.Serial)
                self.api.Pause(0.6)
                return
            elif item.Graphic in crossbowIDs and bolts > 0:
                Functions.SetTimer('weaponSwapTimer', 3.0)
                Functions.EquipItemSafe(item.Serial)
                self.api.Pause(0.6)
                return

    def HasAmmo(self):
        bp = Functions.GetBackpack()
        return (Functions.CountTypeInContainer(arrowItemID, bp) > 0
                or Functions.CountTypeInContainer(boltItemID, bp) > 0)

    # ------------------------------------------------------------------ #
    #  Ranged combat with kiting (same shape as the Mage kite loop)
    # ------------------------------------------------------------------ #
    def HandleRangedCombat(self):
        """
        Bow kiting loop:
        - Never lets an aggressive mob close within MAGE_MIN_SAFE_DIST tiles;
          KiteFromEnemies backs us up (same helper the Mage uses).
        - Holds at ~6-10 tiles and looses arrows via API.Attack.
        - Honors full-health targets, casts Enemy of One when off cooldown.
        """
        self.CheckAndSwitchBow()

        mobs = Functions.GetAggressiveMobs()
        if Functions.IsWaitingForLoot(mobs):
            return
        if not mobs:
            return

        # 1. Back off immediately if any aggressive mob gets too close (kite)
        is_retreating = Functions.KiteFromEnemies(mobs, min_safe_dist=MAGE_MIN_SAFE_DIST, max_cast_dist=MAGE_MAX_CAST_DIST)

        # If a melee mob is right on top of us, finish creating distance first
        if is_retreating and any(m.Distance <= 3 for m in mobs):
            return

        # 2. Target: weakest within bow range, else closest
        inRangeMobs = [m for m in mobs if m.Distance <= BOW_RANGE]
        targetToAttack = min(inRangeMobs, key=lambda m: getattr(m, "Hits", 100)) if inRangeMobs else min(mobs, key=lambda m: m.Distance)

        # 3. Chase timeout - don't run across the map forever
        if self.lastTargetSerial != targetToAttack.Serial:
            self.lastTargetSerial = targetToAttack.Serial
            self.lastTargetPos = (targetToAttack.X, targetToAttack.Y)
            self.chaseStartTime = time.time()
        else:
            self.lastTargetPos = (targetToAttack.X, targetToAttack.Y)
            if targetToAttack.Distance > BOW_RANGE + 2:
                if time.time() - self.chaseStartTime > CHASE_TIMEOUT:
                    Functions.tempIgnore[targetToAttack.Serial] = time.time() + 15.0
                    self.lastTargetSerial = 0
                    return
            else:
                self.chaseStartTime = time.time()

        # Record the live target so IsWaitingForLoot holds near its corpse for autoloot
        Functions.NoteTarget(targetToAttack.Serial, targetToAttack.X, targetToAttack.Y)

        # 4. Honor full-health targets (free kills / pet participation)
        Functions.TryHonorFullHealthTarget(targetToAttack)

        # 5. Out of ammo - warn and stop wasting ticks
        if not self.HasAmmo():
            now = time.time()
            if now - self._ammoWarnAt > AMMO_WARN_COOLDOWN:
                self._ammoWarnAt = now
                self.api.SysMsg("Archer Tamer: out of arrows/bolts! Refill at home.", 31)
            return

        # 6. Move closer ONLY if the target is beyond bow range (kite keeps us from closing in)
        if targetToAttack.Distance > BOW_RANGE:
            Functions.RunToTile(targetToAttack.X, targetToAttack.Y)
            return

        # 7. Loose the arrow FIRST (client fires the equipped bow at the target).
        #    Attack order matters: the pet engages on the attack and takes aggro
        #    before we add spell damage, so it stays the tank.
        Functions.SetWarModeSafe(True)
        self.api.Attack(targetToAttack.Serial)

        # 8. Chivalry combat spell (80+ Chiv build): Enemy of One damage buff,
        #    held ~1s after the arrow so the pet gets first bite and aggro.
        if self.HandleChivalryCombatSpells(targetToAttack, pre_cast_delay=1.0):
            return
