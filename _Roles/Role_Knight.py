from _Roles.Role_Base import RoleBase
import _Utils.Utils as Utils
from _Data.Data_Config import chivHealCooldownSec
import _Data.Data_Minable as Data_Minable

class Role_Knight(RoleBase):
    def __init__(self, api):
        super().__init__(api)
        self.name = "Knight"
        # State Variables
        self.mining_state = "STATE_IDLE"
        self.saved_mining_spot = None
        self.current_mining_rune_index = 1
        self.current_mining_spot_label = ""
        self.no_ore_tile_cache = set()
        self.non_mineable_tile_cache = set()
        self.target_failover_cache = set()

    def on_start(self):
        print("[Knight] Starting operations...")

    def main_loop(self):
        # Logic to be extracted
        pass

    def HandleChivalryHealing():
        if Utils.GetSkill('Chivalry') < 30.0 or not Utils.CheckTimer('chivHealTimer'):
            return False
    
        if API.Player.IsPoisoned and API.Player.Mana >= 10:
            API.CancelTarget()
            API.CastSpell('Cleanse by Fire')
            if API.WaitForTarget(timeout=2.0):
                API.TargetSelf()
                Utils.SetTimer('chivHealTimer', chivHealCooldownSec)
                API.Pause(0.35)
                return True
    
        healingSkill = Utils.GetSkill('Healing')
        hits_max = getattr(API.Player, "HitsMax", 100)
        # Use Close Wounds at <= 70% HP if using bandages, or <= 85% HP if relying purely on Chivalry
        healThreshold = (hits_max * 0.70) if healingSkill >= 30.0 else (hits_max * 0.85)
    
        if API.Player.Hits < healThreshold and API.Player.Mana >= 10:
            API.CancelTarget()
            API.CastSpell('Close Wounds')
            if API.WaitForTarget(timeout=2.0):
                API.TargetSelf()
                Utils.SetTimer('chivHealTimer', chivHealCooldownSec)
                API.Pause(0.35)
                return True
    
        return False

    def HandleWeaponCombat():
    
        CheckAndSwitchWeapons()
    
        mobs = Utils.GetAggressiveMobs()
        if IsWaitingForLoot(mobs):
            return
    
        if not mobs:
            return
    
        hits_max = getattr(API.Player, "HitsMax", 100)
        if API.Player.Hits < (hits_max * 0.80):
            HandleChivalryHealing()
            Utils.HandleHealing()
    
        closeMobs = [m for m in mobs if m.Distance <= 2]
        targetToAttack = min(closeMobs, key=lambda m: getattr(m, "Hits", 100)) if closeMobs else min(mobs, key=lambda m: m.Distance)
    
        equippedWeapon = GetEquippedWeapon()
        hasBowEquipped = equippedWeapon and (equippedWeapon.Graphic in bowIDs or equippedWeapon.Graphic in crossbowIDs)
        isArchery = Utils.GetSkill('Archery') >= 30.0 and hasBowEquipped
    
        if lastTargetSerial != targetToAttack.Serial:
            lastTargetSerial = targetToAttack.Serial
            lastTargetPos = (targetToAttack.X, targetToAttack.Y)
            chaseStartTime = time.time()
        else:
            lastTargetPos = (targetToAttack.X, targetToAttack.Y)
            if not isArchery and targetToAttack.Distance > 1:
                if time.time() - chaseStartTime > 10.0:
                    tempIgnore[targetToAttack.Serial] = time.time() + 15.0
                    lastTargetSerial = 0
                    return
            else:
                chaseStartTime = time.time()
    
        TryHonorFullHealthTarget(targetToAttack)
        SetWarModeSafe(True)
        API.Attack(targetToAttack.Serial)
        HandleSpellsAndAbilities(targetToAttack)
    
        if not isArchery and targetToAttack.Distance > 1:
            Utils.RunToTile(targetToAttack.X, targetToAttack.Y)

    def ManageShieldUsage():
        shield = GetEquippedShield()
        bushidoVal = Utils.GetSkill('Bushido')
        parryVal = Utils.GetSkill('Parry')
        if bushidoVal >= 50.0 and parryVal >= 50.0:
            if shield:
                UnEquipItemSafe(shield.Serial)
                API.Pause(0.5)
        elif parryVal > 30.0 and bushidoVal < 50.0:
            if not shield:
                bp = Utils.GetBackpack()
                for item in Utils.GetAllContainerItems(bp):
                    if item.Graphic in shieldIDs:
                        EquipItemSafe(item.Serial)
                        API.Pause(0.6)
                        return

    def GetHighestMeleeSkill():
        skills = {
            'Swordsmanship': Utils.GetSkill('Swordsmanship'),
            'Fencing': Utils.GetSkill('Fencing'),
            'Mace Fighting': Utils.GetSkill('Mace Fighting')
        }
        highestSkill = max(skills, key=skills.get)
        return highestSkill, skills[highestSkill]

    def FindBestMeleeWeapon(skillName, useTwoHanded, isBoss):
        bp = Utils.GetBackpack()
        db = WEAPON_DB.get(skillName, WEAPON_DB['Swordsmanship'])
        primaryCategory = '2H_Single' if (useTwoHanded and isBoss) else '2H_Whirlwind' if useTwoHanded else '1H_Single' if isBoss else '1H_Whirlwind'
        secondaryCategory = '2H_Single' if useTwoHanded else '1H_Single'
    
        primaryIDs = db.get(primaryCategory, [])
        secondaryIDs = db.get(secondaryCategory, [])
    
        items = Utils.GetAllContainerItems(bp)
    
        for item in items:
            if item.Graphic in primaryIDs: return item
        for item in items:
            if item.Graphic in secondaryIDs: return item
        for item in items:
            allSkillIDs = []
            for catList in db.values(): allSkillIDs.extend(catList)
            if item.Graphic in allSkillIDs: return item
        return None

    def CheckAndSwitchWeapons():
        if not Utils.CheckTimer('weaponSwapTimer'): return
        equippedWeapon = GetEquippedWeapon()
        bp = Utils.GetBackpack()
        arrows = Utils.CountTypeInContainer(arrowItemID, bp)
        bolts = Utils.CountTypeInContainer(boltItemID, bp)
        archerySkill = Utils.GetSkill('Archery')
    
        if archerySkill >= 30.0 and (not equippedWeapon or equippedWeapon.Graphic in bowIDs or equippedWeapon.Graphic in crossbowIDs):
            if not equippedWeapon:
                items = Utils.GetAllContainerItems(bp)
                for item in items:
                    if item.Graphic in bowIDs and arrows > 0:
                        Utils.SetTimer('weaponSwapTimer', 3.0)
                        EquipItemSafe(item.Serial)
                        API.Pause(0.6)
                        return
                    elif item.Graphic in crossbowIDs and bolts > 0:
                        Utils.SetTimer('weaponSwapTimer', 3.0)
                        EquipItemSafe(item.Serial)
                        API.Pause(0.6)
                        return
    
        highestSkillName, highestSkillVal = GetHighestMeleeSkill()
        if equippedWeapon and highestSkillVal >= 30.0:
            ManageShieldUsage()
            return
    
        if not equippedWeapon and highestSkillVal >= 30.0:
            targetWeapon = FindBestMeleeWeapon(highestSkillName, False, IsBossPresent())
            if targetWeapon:
                Utils.SetTimer('weaponSwapTimer', 3.5)
                SetWarModeSafe(False)
                API.Pause(0.15)
                EquipItemSafe(targetWeapon.Serial)
                API.Pause(0.6)
                ManageShieldUsage()

    def GetEquippedWeapon():
        rightHand = Utils.FindLayerItem("RightHand")
        if rightHand and rightHand.Graphic not in shieldIDs: return rightHand
        leftHand = Utils.FindLayerItem("LeftHand")
        if leftHand and leftHand.Graphic not in shieldIDs: return leftHand
        return None

    def GetEquippedShield():
        leftHand = Utils.FindLayerItem("LeftHand")
        if leftHand and leftHand.Graphic in shieldIDs: return leftHand
        return None

    def HasWeaponSkillAbove30():
        for skill in ['Archery', 'Swordsmanship', 'Mace Fighting', 'Fencing']:
            if Utils.GetSkill(skill) >= 30.0: return True
        return False

