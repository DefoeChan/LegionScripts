import time

from _Classes.Class_Base import ClassBase
from _Functions.RailWalker import RailWalker
from _Data.Data_Config import chivHealCooldownSec
from _Data.Data_Items import (
    WEAPON_DB, bowIDs, crossbowIDs, shieldIDs,
    arrowItemID, boltItemID
)
import _Functions.Functions as Functions


class Class_Knight(ClassBase):
    def __init__(self, api):
        super().__init__(api)
        self.name = "Knight"

        # Combat state
        self.lastTargetSerial = 0
        self.lastTargetPos = None
        self.chaseStartTime = 0.0
        self.wasInCombat = False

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
        print("[Knight] Starting operations...")
        self.api.SysMsg("Knight: Combat + Rail Walking active.", 33)

    # ------------------------------------------------------------------ #
    #  Main Loop
    # ------------------------------------------------------------------ #
    def main_loop(self):
        if not self.api.Player or self.api.Player.IsDead:
            return

        # 1. Chivalry / Healing (always available, even out of combat)
        self.HandleChivalryHealing()
        Functions.HandleHealing()
        Functions.HandlePetHealing()

        # 2. Overweight recall check – if we recall home, skip this tick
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
                self.api.SysMsg("Knight: a friendly (guild char/pet) is attacking me! Emergency recall to break the loop.", 29)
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
                self.api.SysMsg('Knight: Combat engaged!', 33)
            self.HandleWeaponCombat()
        else:
            if self.wasInCombat:
                self.wasInCombat = False
                self.api.Pause(2.0)
            # No mobs – walk the rail
            self.rail_walker.main_loop()

    # ------------------------------------------------------------------ #
    #  Chivalry Healing
    # ------------------------------------------------------------------ #
    def HandleChivalryHealing(self):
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
        # Use Close Wounds at <= 70% HP if using bandages, or <= 85% HP if relying purely on Chivalry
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

    # ------------------------------------------------------------------ #
    #  Weapon Combat
    # ------------------------------------------------------------------ #
    def HandleWeaponCombat(self):
        self.CheckAndSwitchWeapons()

        mobs = Functions.GetAggressiveMobs()
        if Functions.IsWaitingForLoot(mobs):
            return

        if not mobs:
            return

        hits_max = getattr(self.api.Player, "HitsMax", 100)
        if self.api.Player.Hits < (hits_max * 0.80):
            self.HandleChivalryHealing()
            Functions.HandleHealing()

        closeMobs = [m for m in mobs if m.Distance <= 2]
        targetToAttack = min(closeMobs, key=lambda m: getattr(m, "Hits", 100)) if closeMobs else min(mobs, key=lambda m: m.Distance)

        equippedWeapon = self.GetEquippedWeapon()
        hasBowEquipped = equippedWeapon and (equippedWeapon.Graphic in bowIDs or equippedWeapon.Graphic in crossbowIDs)
        isArchery = Functions.GetSkill('Archery') >= 30.0 and hasBowEquipped

        # Chase / target tracking
        if self.lastTargetSerial != targetToAttack.Serial:
            self.lastTargetSerial = targetToAttack.Serial
            self.lastTargetPos = (targetToAttack.X, targetToAttack.Y)
            self.chaseStartTime = time.time()
        else:
            self.lastTargetPos = (targetToAttack.X, targetToAttack.Y)
            if not isArchery and targetToAttack.Distance > 1:
                if time.time() - self.chaseStartTime > 10.0:
                    Functions.tempIgnore[targetToAttack.Serial] = time.time() + 15.0
                    self.lastTargetSerial = 0
                    return
            else:
                self.chaseStartTime = time.time()

        # Record the live target so IsWaitingForLoot holds near its corpse for autoloot after the kill
        Functions.NoteTarget(targetToAttack.Serial, targetToAttack.X, targetToAttack.Y)

        Functions.TryHonorFullHealthTarget(targetToAttack)
        Functions.SetWarModeSafe(True)
        self.api.Attack(targetToAttack.Serial)
        Functions.HandleSpellsAndAbilities(targetToAttack)

        if not isArchery and targetToAttack.Distance > 1:
            Functions.RunToTile(targetToAttack.X, targetToAttack.Y)

    # ------------------------------------------------------------------ #
    #  Weapon / Shield Management
    # ------------------------------------------------------------------ #
    def ManageShieldUsage(self):
        shield = self.GetEquippedShield()
        bushidoVal = Functions.GetSkill('Bushido')
        parryVal = Functions.GetSkill('Parry')
        if bushidoVal >= 50.0 and parryVal >= 50.0:
            if shield:
                Functions.UnEquipItemSafe(shield.Serial)
                self.api.Pause(0.5)
        elif parryVal > 30.0 and bushidoVal < 50.0:
            if not shield:
                bp = Functions.GetBackpack()
                for item in Functions.GetAllContainerItems(bp):
                    if item.Graphic in shieldIDs:
                        Functions.EquipItemSafe(item.Serial)
                        self.api.Pause(0.6)
                        return

    def GetHighestMeleeSkill(self):
        skills = {
            'Swordsmanship': Functions.GetSkill('Swordsmanship'),
            'Fencing': Functions.GetSkill('Fencing'),
            'Mace Fighting': Functions.GetSkill('Mace Fighting')
        }
        highestSkill = max(skills, key=skills.get)
        return highestSkill, skills[highestSkill]

    def FindBestMeleeWeapon(self, skillName, useTwoHanded, isBoss):
        bp = Functions.GetBackpack()
        db = WEAPON_DB.get(skillName, WEAPON_DB['Swordsmanship'])
        primaryCategory = '2H_Single' if (useTwoHanded and isBoss) else '2H_Whirlwind' if useTwoHanded else '1H_Single' if isBoss else '1H_Whirlwind'
        secondaryCategory = '2H_Single' if useTwoHanded else '1H_Single'

        primaryIDs = db.get(primaryCategory, [])
        secondaryIDs = db.get(secondaryCategory, [])

        items = Functions.GetAllContainerItems(bp)

        for item in items:
            if item.Graphic in primaryIDs: return item
        for item in items:
            if item.Graphic in secondaryIDs: return item
        for item in items:
            allSkillIDs = []
            for catList in db.values(): allSkillIDs.extend(catList)
            if item.Graphic in allSkillIDs: return item
        return None

    def CheckAndSwitchWeapons(self):
        if not Functions.CheckTimer('weaponSwapTimer'): return
        equippedWeapon = self.GetEquippedWeapon()
        bp = Functions.GetBackpack()
        arrows = Functions.CountTypeInContainer(arrowItemID, bp)
        bolts = Functions.CountTypeInContainer(boltItemID, bp)
        archerySkill = Functions.GetSkill('Archery')

        if archerySkill >= 30.0 and (not equippedWeapon or equippedWeapon.Graphic in bowIDs or equippedWeapon.Graphic in crossbowIDs):
            if not equippedWeapon:
                items = Functions.GetAllContainerItems(bp)
                for item in items:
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

        highestSkillName, highestSkillVal = self.GetHighestMeleeSkill()
        if equippedWeapon and highestSkillVal >= 30.0:
            self.ManageShieldUsage()
            return

        if not equippedWeapon and highestSkillVal >= 30.0:
            targetWeapon = self.FindBestMeleeWeapon(highestSkillName, False, Functions.IsBossPresent())
            if targetWeapon:
                Functions.SetTimer('weaponSwapTimer', 3.5)
                Functions.SetWarModeSafe(False)
                self.api.Pause(0.15)
                Functions.EquipItemSafe(targetWeapon.Serial)
                self.api.Pause(0.6)
                self.ManageShieldUsage()

    def GetEquippedWeapon(self):
        rightHand = Functions.FindLayerItem("RightHand")
        if rightHand and rightHand.Graphic not in shieldIDs: return rightHand
        leftHand = Functions.FindLayerItem("LeftHand")
        if leftHand and leftHand.Graphic not in shieldIDs: return leftHand
        return None

    def GetEquippedShield(self):
        leftHand = Functions.FindLayerItem("LeftHand")
        if leftHand and leftHand.Graphic in shieldIDs: return leftHand
        return None

    def HasWeaponSkillAbove30(self):
        for skill in ['Archery', 'Swordsmanship', 'Mace Fighting', 'Fencing']:
            if Functions.GetSkill(skill) >= 30.0: return True
        return False

