import time

from _Roles.Role_Mage import Role_Mage
import _Utils.Utils as Utils
from _Data.Data_Items import bandageItemID
from _Data.Data_Config import bandageCooldownSec


class Role_Tamer(Role_Mage):
    """
    Mage-combat Tamer (build: Animal Taming 120 / Animal Lore 120 / Veterinary 100 /
    Magery 100 / Eval Intel 100 / Meditation 80 / Resisting Spells 100).

    Behaves like the Archer Tamer (pet bodyguard + rail walking + overweight recall)
    but with the Mage's combat logic: Energy Bolt casting, target stickiness, LOS
    gating, corpse tracking / safe looting and out-of-combat meditation - all
    inherited from Role_Mage.

    The one behavioural flip: this role does NOT kite. Instead of backing away
    from enemies it stays close to its pet (the tank) and tends to it - a bandage
    whenever the pet is poisoned or below 85% HP (kites_enemies = False disables
    the Mage's KiteFromEnemies step).
    """

    def __init__(self, api):
        super().__init__(api)
        self.name = "Tamer"
        self.kites_enemies = False   # stay beside the pet, never back off

    def on_start(self):
        print("[Tamer] Starting operations...")
        self.api.SysMsg("Tamer: pet-tank mage combat + rail walking active.", 33)

    # ------------------------------------------------------------------ #
    #  Main Loop (same shape as the Mage, pet care swapped for bandages)
    # ------------------------------------------------------------------ #
    def main_loop(self):
        if not self.api.Player or self.api.Player.IsDead:
            return

        # 1. Self heal / cure + bandages on self AND the pet (every tick)
        self.HandleMageHealing()
        Utils.HandleHealing()
        self.TendPet()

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

        # 3. Combat vs. Rail Walking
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
            # Not in danger: top mana back up to 90% before moving on to the next target
            if self.HandleMeditation():
                self.api.Pause(1.0)
                return
            # No mobs - walk the rail
            self.rail_walker.main_loop()

    # ------------------------------------------------------------------ #
    #  Combat: stay beside the pet instead of kiting
    # ------------------------------------------------------------------ #
    PET_STAY_DIST = 4.0   # tiles - closer than this to the pet counts as "with the pet"

    def StayNearPet(self):
        """
        The Tamer does NOT back off. If the pet is farther than PET_STAY_DIST
        tiles, run toward it this tick so we fight beside our tank instead of
        retreating from the fight. Returns True while repositioning toward the
        pet (the caller then skips casting for this tick).
        """
        pet = Utils.GetCachedPet()
        if pet is None:
            return False
        px, py = int(self.api.Player.X), int(self.api.Player.Y)
        try:
            dist = getattr(pet, "Distance", None)
            if dist is None:
                dist = Utils.Distance(px, py, int(pet.X), int(pet.Y))
        except Exception:
            return False
        if dist <= self.PET_STAY_DIST:
            return False
        Utils.RunToTile(int(pet.X), int(pet.Y))
        return True

    def HandleMageCombat(self):
        # Reposition toward the pet first (no kiting); casting resumes next tick
        # once we are beside it. super() then runs the normal mage combat step
        # with the KiteFromEnemies back-off disabled (kites_enemies = False).
        if self.StayNearPet():
            return
        return super().HandleMageCombat()

    # ------------------------------------------------------------------ #
    #  Pet care: bandages (no Chivalry on this build)
    # ------------------------------------------------------------------ #
    PET_BANDAGE_HP_PCT = 0.85   # bandage the pet below this HP fraction

    def TendPet(self):
        """
        Bandage the pet whenever it is poisoned or below 85% HP. This build has
        no Chivalry (Utils.HandlePetHealing's Cleanse/Close Wounds path is a
        no-op here) - bandages are the care tool, in and out of combat.
        Returns True if a bandage was applied this tick.
        """
        pet = Utils.GetCachedPet()
        if pet is None:
            return False
        try:
            if int(getattr(pet, "Hits", 0) or 0) <= 0:
                return False   # pet is down - bandaging won't fix that
        except Exception:
            pass

        hits_max = getattr(pet, "HitsMax", 0) or 0
        hits = getattr(pet, "Hits", 0) or 0
        poisoned = bool(getattr(pet, "IsPoisoned", False))
        if not poisoned and (not hits_max or hits >= hits_max * self.PET_BANDAGE_HP_PCT):
            return False   # healthy pet

        if not Utils.CheckTimer('petBandageTimer'):
            return False

        bp = Utils.GetBackpack()
        bandage = self.api.FindType(bandageItemID, bp)
        if not bandage:
            return False
        bandage_serial = bandage.Serial if hasattr(bandage, "Serial") else bandage

        self.api.CancelTarget()
        self.api.UseObject(bandage_serial)
        if self.api.WaitForTarget(timeout=2.0):
            self.api.Target(pet.Serial)
            Utils.SetTimer('petBandageTimer', bandageCooldownSec)
            return True
        # Acquisition failed (out of range / lag) - retry sooner, don't burn the
        # full bandage cooldown on a miss.
        Utils.SetTimer('petBandageTimer', 1.5)
        return False
