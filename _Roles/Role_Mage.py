from _Roles.Role_Base import RoleBase
import _Utils.Utils as Utils
from _Data.Data_Config import MAGE_MIN_SAFE_DIST, MAGE_MAX_CAST_DIST
import _Data.Data_Minable as Data_Minable

class Role_Mage(RoleBase):
    def __init__(self, api):
        super().__init__(api)
        self.name = "Mage"
        # State Variables
        self.mining_state = "STATE_IDLE"
        self.saved_mining_spot = None
        self.current_mining_rune_index = 1
        self.current_mining_spot_label = ""
        self.no_ore_tile_cache = set()
        self.non_mineable_tile_cache = set()
        self.target_failover_cache = set()

    def on_start(self):
        print("[Mage] Starting operations...")

    def main_loop(self):
        # Logic to be extracted
        pass

    def HandleMageCombat():
        """
        Ranged Mage / Discord Mage combat:
        - Never uses WarMode / API.Attack() so the client never rushes into melee range.
        - Backs off (kites) whenever any aggressive enemy gets within <= 5 tiles.
        - Holds at 6-8 tiles to cast Honor, debuffs, and offensive spells safely from range.
        """
    
    
        mobs = Utils.GetAggressiveMobs()
        if IsWaitingForLoot(mobs):
            return
    
        if not mobs:
            return
    
        # 1. Back off immediately if any aggressive mob gets too close (<= 5 tiles)
        is_retreating = Utils.KiteFromEnemies(mobs, min_safe_dist=MAGE_MIN_SAFE_DIST, max_cast_dist=MAGE_MAX_CAST_DIST)
    
        # 2. Heal / cure self (can be cast while retreating or at safe distance)
        if HandleMageHealing():
            return
    
        # If currently retreating from a melee mob right on top of us (<= 3 tiles), finish creating distance first
        if is_retreating and any(m.Distance <= 3 for m in mobs):
            return
    
        inRangeMobs = [m for m in mobs if m.Distance <= 10]
        targetToAttack = min(inRangeMobs, key=lambda m: getattr(m, "Hits", 100)) if inRangeMobs else mobs[0]
    
        if lastTargetSerial != targetToAttack.Serial:
            lastTargetSerial = targetToAttack.Serial
            lastTargetPos = (targetToAttack.X, targetToAttack.Y)
            chaseStartTime = time.time()
        else:
            lastTargetPos = (targetToAttack.X, targetToAttack.Y)
            if targetToAttack.Distance > 10:
                if time.time() - chaseStartTime > 10.0:
                    Utils.tempIgnore[targetToAttack.Serial] = time.time() + 15.0
                    lastTargetSerial = 0
                    return
            else:
                chaseStartTime = time.time()

        # Record the live target so IsWaitingForLoot holds near its corpse for autoloot after the kill
        Utils.NoteTarget(targetToAttack.Serial, targetToAttack.X, targetToAttack.Y)
    
        # 3. Always Honor the target first if it is at full health
        TryHonorFullHealthTarget(targetToAttack)
    
        # 4. Move closer ONLY if target is beyond max casting range (> 8 tiles)
        if targetToAttack.Distance > MAGE_MAX_CAST_DIST:
            Utils.RunToTile(targetToAttack.X, targetToAttack.Y)
            return
    
        # 5. Discordance / Peacemaking debuff if Discord Mage
        if characterRole == "Discord Mage":
            TryBardDebuffTarget(targetToAttack)
    
        # 6. Defensive / utility buffs (Attune Weapon)
        spellweaving = Utils.GetSkill('Spellweaving')
        mana = getattr(API.Player, "Mana", 100)
        if spellweaving >= 50.0 and mana >= 24 and Utils.CheckTimer('attuneWeaponTimer'):
            API.CancelTarget()
            API.CastSpell('Attune Weapon')
            Utils.SetTimer('attuneWeaponTimer', 60.0)
            Utils.SetTimer('mageCastTimer', 1.5)
            return
    
        # 7. Offensive spell rotation from safe ranged distance
        if not Utils.CheckTimer('mageCastTimer'):
            return
    
        magery = Utils.GetSkill('Magery')
        eval_intel = GetEvalIntelSkill()
        necro = Utils.GetSkill('Necromancy')
        nearbyCount = sum(1 for m in mobs if m.Distance <= 2)
    
        if necro >= 60.0 and nearbyCount >= 2 and mana >= 23:
            API.CancelTarget()
            API.CastSpell('Wither')
            Utils.SetTimer('mageCastTimer', 2.2)
        elif eval_intel < 50.0 and magery >= 50.0 and mana >= 14:
            API.CancelTarget()
            API.CastSpell('Mind Blast')
            if API.WaitForTarget(timeout=2.4):
                API.Target(targetToAttack.Serial)
            Utils.SetTimer('mageCastTimer', 2.1)
        elif magery >= 70.0 and mana >= 40 and getattr(targetToAttack, "Hits", 0) > 60:
            API.CancelTarget()
            API.CastSpell('Flamestrike')
            if API.WaitForTarget(timeout=2.8):
                API.Target(targetToAttack.Serial)
            Utils.SetTimer('mageCastTimer', 2.4)
        elif magery >= 60.0 and mana >= 20:
            API.CancelTarget()
            API.CastSpell('Energy Bolt')
            if API.WaitForTarget(timeout=2.5):
                API.Target(targetToAttack.Serial)
            Utils.SetTimer('mageCastTimer', 2.1)
        elif magery >= 40.0 and mana >= 11:
            API.CancelTarget()
            API.CastSpell('Lightning')
            if API.WaitForTarget(timeout=2.0):
                API.Target(targetToAttack.Serial)
            Utils.SetTimer('mageCastTimer', 1.8)
        elif magery >= 30.0 and mana >= 9:
            API.CancelTarget()
            API.CastSpell('Fireball')
            if API.WaitForTarget(timeout=1.8):
                API.Target(targetToAttack.Serial)
            Utils.SetTimer('mageCastTimer', 1.6)
    

    def HandleMageHealing():
        """Handles self-cure and self-healing for Mage / Discord Mage roles."""
        if not Utils.CheckTimer('mageHealTimer'):
            return False
    
        magery = Utils.GetSkill('Magery')
        spirit_speak = Utils.GetSkill('Spirit Speak')
        spellweaving = Utils.GetSkill('Spellweaving')
        hits = getattr(API.Player, "Hits", 100)
        hits_max = getattr(API.Player, "HitsMax", 100)
        mana = getattr(API.Player, "Mana", 100)
    
        if getattr(API.Player, "IsPoisoned", False) and magery >= 40.0 and mana >= 10:
            API.CancelTarget()
            API.CastSpell('Cure')
            if API.WaitForTarget(timeout=2.0):
                API.TargetSelf()
            Utils.SetTimer('mageHealTimer', 2.0)
            return True
    
        if hits < (hits_max * 0.70):
            if magery >= 50.0 and mana >= 11:
                API.CancelTarget()
                API.CastSpell('Greater Heal')
                if API.WaitForTarget(timeout=2.2):
                    API.TargetSelf()
                Utils.SetTimer('mageHealTimer', 2.2)
                return True
            elif spirit_speak >= 50.0 and mana >= 10:
                API.CancelTarget()
                API.CastSpell('Spirit Speak')
                Utils.SetTimer('mageHealTimer', 2.5)
                return True
    
        if spellweaving >= 50.0 and hits < (hits_max * 0.90) and mana >= 24 and Utils.CheckTimer('giftOfRenewalTimer'):
            API.CancelTarget()
            API.CastSpell('Gift of Renewal')
            if API.WaitForTarget(timeout=2.0):
                API.TargetSelf()
            Utils.SetTimer('giftOfRenewalTimer', 30.0)
            Utils.SetTimer('mageHealTimer', 1.8)
            return True
    
        return False

    def IsMage():
        return (
            Utils.GetSkill('Magery') >= 80.0
            and GetEvalIntelSkill() >= 80.0
            and Utils.GetSkill('Necromancy') >= 80.0
            and Utils.GetSkill('Spirit Speak') >= 80.0
            and Utils.GetSkill('Meditation') >= 80.0
            and Utils.GetSkill('Resisting Spells') >= 80.0
        )

    def IsDiscordMage():
        has_bard_debuff = (
            Utils.GetSkill('Discordance') >= 100.0
            or Utils.GetSkill('Peacemaking') >= 100.0
        )
        return (
            Utils.GetSkill('Magery') >= 80.0
            and GetEvalIntelSkill() >= 80.0
            and Utils.GetSkill('Spirit Speak') >= 80.0
            and Utils.GetSkill('Musicianship') >= 80.0
            and has_bard_debuff
        )

