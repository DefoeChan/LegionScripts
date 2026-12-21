from _Classes.Class_Base import ClassBase
import _Functions.Functions as Functions
import _Data.Data_Minable as Data_Minable

class Class_Miner(ClassBase):
    def __init__(self, api):
        super().__init__(api)
        self.name = "Miner"
        # State Variables
        self.mining_state = "STATE_IDLE"
        self.saved_mining_spot = None
        self.current_mining_rune_index = 1
        self.current_mining_spot_label = ""
        self.no_ore_tile_cache = set()
        self.non_mineable_tile_cache = set()
        self.target_failover_cache = set()
        self.last_mining_cache_pos = None

    def on_start(self):
        print("[Miner] Starting operations...")

    def main_loop(self):
        if self.mining_state == "STATE_IDLE":
            self.HandleMiningCycle()
        elif self.mining_state == "STATE_MINING":
            self.HandleMiningCycle()
        elif self.mining_state == "STATE_HOME_UNLOAD":
            self.HandleMiningCycle()

    def HandleMiningCycle(self):
        if len(Functions.GetAggressiveMobs()) > 0: 
            return
    
        if self.saved_mining_spot is not None:
            spotX, spotY = self.saved_mining_spot
            if API.Player.X != spotX or API.Player.Y != spotY:
                API.SysMsg(f"Miner: Returning to active mining spot ({spotX}, {spotY})...", 65)
                Functions.RunToTile(spotX, spotY)
                return
    
        if self.mining_state == "STATE_IDLE":
            Functions.RecallToSpot(self, self.current_mining_rune_index, requiredMana=20)
            self.mining_state = "STATE_MINING"
        elif self.mining_state == "STATE_MINING":
            self.MineSurroundingTilesAtSpot()
        elif self.mining_state == "STATE_HOME_UNLOAD":
            self.PerformHomeUnloadAndRestock()

    def MineSurroundingTilesAtSpot(self):
        bp = Functions.GetBackpack()
        if Functions.IsOverweightThreshold(0.90):
            self.PerformHomeUnloadAndRestock()
            return
    
        if getattr(API.Player, "Mount", None) is not None:
            API.UseObject(API.Player.Serial)
            API.Pause(0.8)
    
        if self.saved_mining_spot is None:
            self.saved_mining_spot = (int(API.Player.X), int(API.Player.Y))
            self.ResetMiningTileCaches()
    
        self.ResetMiningCachesIfMoved()
    
        originX, originY = self.saved_mining_spot
        originZ = int(API.Player.Z)
        startingOreCount = Functions.GetTotalOreCountInBackpack(bp)
    
        offsets = [
            (0, 0), (0, -1), (0, 1), (-1, 0), (1, 0),
            (-1, -1), (-1, 1), (1, -1), (1, 1),
        ]
    
        for dx, dy in offsets:
            targetX = originX + dx
            targetY = originY + dy
            tile_key = (targetX, targetY)
    
            if len(Functions.GetAggressiveMobs()) > 0 or Functions.IsOverweightThreshold(0.90) or API.Player.IsDead or API.StopRequested:
                return
    
            if tile_key in self.no_ore_tile_cache or tile_key in self.non_mineable_tile_cache:
                continue
    
            _, tile_graphic, tile_z, is_mineable, is_land = self.GetMineableTileInfo(targetX, targetY)
            if not is_mineable:
                self.non_mineable_tile_cache.add(tile_key)
                continue
    
            API.ClearJournal()
    
            while not API.StopRequested:
                if Functions.IsOverweightThreshold(0.90) or len(Functions.GetAggressiveMobs()) > 0:
                    return
    
                pickaxe = self.GetBackpackPickaxeWithLeastUses()
                if not pickaxe:
                    self.PerformHomeUnloadAndRestock()
                    return
    
                use_failover = tile_key in self.target_failover_cache
                API.CancelTarget()
                API.UseObject(pickaxe.Serial)
                if API.WaitForTarget(timeout=2.0):
                    self.TargetMineTileSafe(
                        targetX,
                        targetY,
                        tile_z if tile_z is not None else originZ,
                        graphic=tile_graphic,
                        is_land=is_land,
                        use_failover=use_failover,
                    )
                else:
                    self.target_failover_cache.add(tile_key)
                    break
    
                if use_failover:
                    self.target_failover_cache.discard(tile_key)
    
                API.Pause(0.8)
    
                if any(API.InJournal(msg) for msg in Functions.NO_ORE_JOURNAL_TEXTS):
                    self.no_ore_tile_cache.add(tile_key)
                    self.target_failover_cache.discard(tile_key)
                    API.ClearJournal()
                    break
    
                if any(API.InJournal(msg) for msg in Functions.INVALID_TILE_JOURNAL_TEXTS):
                    self.non_mineable_tile_cache.add(tile_key)
                    self.target_failover_cache.discard(tile_key)
                    API.ClearJournal()
                    break
    
                if any(API.InJournal(msg) for msg in Functions.SIGHT_FAILOVER_JOURNAL_TEXTS):
                    API.ClearJournal()
                    if not use_failover:
                        self.target_failover_cache.add(tile_key)
                        continue
                    self.no_ore_tile_cache.add(tile_key)
                    self.target_failover_cache.discard(tile_key)
                    break
    
                if not any(API.InJournal(msg) for msg in Functions.DIG_PROGRESS_JOURNAL_TEXTS) and not use_failover:
                    self.target_failover_cache.add(tile_key)
    
                API.ClearJournal()
                if len(Functions.GetAggressiveMobs()) > 0:
                    return
                API.Pause(0.4)
    
        if len(Functions.GetAggressiveMobs()) == 0:
            endingOreCount = Functions.GetTotalOreCountInBackpack(bp)
            if endingOreCount <= startingOreCount:
                API.SysMsg(f"Mining alert: {self.current_mining_spot_label} at ({originX}, {originY}) yielded 0 ore (too close to previous spot).")
            self.PerformHomeUnloadAndRestock()

    def IsMinerReadyToLeave(self):
        bp = Functions.GetBackpack()
        if Functions.GetTotalOreCountInBackpack(bp) > 0: return False
        if Functions.GetTotalRareGemCountInBackpack(bp) > 0: return False
        if Functions.GetTotalGoldCountInBackpack(bp) > 0: return False
        if Functions.CountTypeInContainer(Functions.pickaxeItemID, bp) < 2: return False
        hits_max = getattr(API.Player, "HitsMax", 100)
        mana_max = getattr(API.Player, "ManaMax", 100)
        stam, stam_max = Functions.GetPlayerStamina()
        if API.Player.Hits < hits_max or API.Player.Mana < mana_max or stam < stam_max: return False
        return True

    def PerformHomeUnloadAndRestock(self):
        self.saved_mining_spot = None  
        bp = Functions.GetBackpack()
        if Functions.RecallHomeUsingBook():
            self.ResetMiningTileCaches()
        Functions.PathfindToHomeCoord(timeout_sec=25.0)
        if not Functions.AtHomeUnloadSpot():
            API.SysMsg("Miner: NOT on the exact home unload spot - skipping unload/restock this cycle.", 33)
            return
        Functions.UnloadOresFromBackpack(bp, Functions.dropChestSerial, max_passes=4)
        Functions.UnloadGemsFromBackpack(bp, Functions.CRAFTING_RESOURCES_BAG, max_passes=3)
        Functions.UnloadGoldFromBackpack(bp, Functions.goldBagSerial, max_passes=3)
        Functions.OffloadFoodToFridge(bp)   # meat & apples -> Fridge (home only)
        Functions.FeedPetIfNeeded(self, at_home=True)   # feed the pet NOW - this unload blocks main_loop; fridge is only reachable here
        neededPickaxes = 2 - Functions.CountTypeInContainer(Functions.pickaxeItemID, bp)
        if neededPickaxes > 0:
            API.UseObject(Functions.pickaxeSupplyBagSerial)
            API.Pause(1.0)
            if hasattr(API, "FindTypeAll"):
                bagPickaxes = API.FindTypeAll(Functions.pickaxeItemID, Functions.pickaxeSupplyBagSerial) or []
                for p in bagPickaxes[:neededPickaxes]:
                    API.MoveItem(p.Serial, bp, 1)
                    API.Pause(0.95)
        if not self.IsMinerReadyToLeave():
            API.SysMsg('Miner: Resting at base until HP, Mana & Stamina reach 100% and backpack is clear...', 65)
            while not API.StopRequested and not self.IsMinerReadyToLeave() and Functions.botActive and not API.Player.IsDead:
                if len(Functions.GetAggressiveMobs()) > 0:
                    self.HandleMinerDefense()
                    continue
                if Functions.GetTotalOreCountInBackpack(bp) > 0: Functions.UnloadOresFromBackpack(bp, Functions.dropChestSerial, max_passes=2)
                if Functions.GetTotalRareGemCountInBackpack(bp) > 0: Functions.UnloadGemsFromBackpack(bp, Functions.CRAFTING_RESOURCES_BAG, max_passes=2)
                if Functions.GetTotalGoldCountInBackpack(bp) > 0: Functions.UnloadGoldFromBackpack(bp, Functions.goldBagSerial, max_passes=2)
                if Functions.CountTypeInContainer(Functions.pickaxeItemID, bp) < 2:
                    neededPickaxes = 2 - Functions.CountTypeInContainer(Functions.pickaxeItemID, bp)
                    API.UseObject(Functions.pickaxeSupplyBagSerial)
                    API.Pause(1.0)
                    if hasattr(API, "FindTypeAll"):
                        bagPickaxes = API.FindTypeAll(Functions.pickaxeItemID, Functions.pickaxeSupplyBagSerial) or []
                        for p in bagPickaxes[:neededPickaxes]:
                            API.MoveItem(p.Serial, bp, 1)
                            API.Pause(0.95)
                API.Pause(1.0)
        miningBooks = Functions.GetMiningRunebooks()
        maxRunes = len(miningBooks) * 16 if miningBooks else 16
        self.current_mining_rune_index = (self.current_mining_rune_index % maxRunes) + 1
        API.SysMsg(f"Miner: Fully rested! Recalling to Mining Spot #{self.current_mining_rune_index} of {maxRunes}...", 65)
        Functions.RecallToSpot(self, self.current_mining_rune_index, requiredMana=20)
        self.mining_state = "STATE_MINING"

    def GetBackpackPickaxeWithLeastUses(self):
        bp = Functions.GetBackpack()
        if hasattr(API, "FindTypeAll"):
            pickaxes = API.FindTypeAll(Functions.pickaxeItemID, bp) or []
            if not pickaxes: return None
            return pickaxes[0]
        return API.FindType(Functions.pickaxeItemID, bp)

    def HandleMinerDefense(self):
        mobs = Functions.GetAggressiveMobs()
        if Functions.IsWaitingForLoot(mobs): return
        if not mobs: return
        magery = Functions.GetSkill('Magery')
        mana = getattr(API.Player, "Mana", 100)
        hits = getattr(API.Player, "Hits", 100)
        hits_max = getattr(API.Player, "HitsMax", 100)
        has_pet_bodyguard = self.MinerHasPetBodyguard()
        if Functions.CheckTimer('mageHealTimer'):
            if getattr(API.Player, "IsPoisoned", False) and magery >= 40.0 and mana >= 10:
                API.CancelTarget()
                API.CastSpell('Cure')
                if API.WaitForTarget(timeout=2.0): API.TargetSelf()
                Functions.SetTimer('mageHealTimer', 2.0)
                return
            heal_threshold = 0.80 if has_pet_bodyguard else 0.75
            if hits < (hits_max * heal_threshold) and magery >= 50.0 and mana >= 11:
                API.CancelTarget()
                API.CastSpell('Greater Heal')
                if API.WaitForTarget(timeout=2.2): API.TargetSelf()
                Functions.SetTimer('mageHealTimer', 2.2)
                return
        if Functions.HandlePetHealing():
            return
        targetToAttack = min(mobs, key=lambda m: m.Distance)
        # Record the live target so IsWaitingForLoot holds near its corpse for autoloot after the kill
        Functions.NoteTarget(targetToAttack.Serial, targetToAttack.X, targetToAttack.Y)
        if has_pet_bodyguard:
            if Functions.CheckTimer('petGuardCmdTimer'):
                API.Say("all guard")
                Functions.SetTimer('petGuardCmdTimer', 12.0)
            Functions.TryHonorFullHealthTarget(targetToAttack)
            Functions.SetWarModeSafe(True)
            API.Attack(targetToAttack.Serial)
            return
        Functions.TryHonorFullHealthTarget(targetToAttack)
        Functions.SetWarModeSafe(True)
        API.Attack(targetToAttack.Serial)
        if targetToAttack.Distance > 10:
            Functions.RunToTile(targetToAttack.X, targetToAttack.Y)
            return
        if not Functions.CheckTimer('minerCastTimer'): return
        if magery >= 50.0 and mana >= 14:
            API.CancelTarget()
            API.CastSpell('Mind Blast')
            if API.WaitForTarget(timeout=2.4): API.Target(targetToAttack.Serial)
            Functions.SetTimer('minerCastTimer', 2.1)
        elif magery >= 40.0 and mana >= 11:
            API.CancelTarget()
            API.CastSpell('Lightning')
            if API.WaitForTarget(timeout=2.0): API.Target(targetToAttack.Serial)
            Functions.SetTimer('minerCastTimer', 1.8)
        elif magery >= 30.0 and mana >= 9:
            API.CancelTarget()
            API.CastSpell('Fireball')
            if API.WaitForTarget(timeout=1.8): API.Target(targetToAttack.Serial)
            Functions.SetTimer('minerCastTimer', 1.6)

    def ResetMiningTileCaches(self):
        self.no_ore_tile_cache.clear()
        self.non_mineable_tile_cache.clear()
        self.target_failover_cache.clear()
        self.last_mining_cache_pos = (int(API.Player.X), int(API.Player.Y), int(API.Player.Z))

    def ResetMiningCachesIfMoved(self):
        pos = (int(API.Player.X), int(API.Player.Y), int(API.Player.Z))
        if self.last_mining_cache_pos is None:
            self.last_mining_cache_pos = pos
            return
        if pos != self.last_mining_cache_pos:
            self.ResetMiningTileCaches()

    def GetMineableTileInfo(self, tx, ty):
        candidates = []
        default_z = int(getattr(API.Player, "Z", 0) or 0)
        if hasattr(API, "GetTile"):
            try:
                t = API.GetTile(int(tx), int(ty))
                if t is not None: candidates.append(t)
            except Exception: pass
        if hasattr(API, "GetStaticsAt"):
            try:
                statics = API.GetStaticsAt(int(tx), int(ty)) or []
                for s in statics:
                    if s is not None: candidates.append(s)
            except Exception: pass
        if hasattr(API, "GetLandTile"):
            try:
                lt = API.GetLandTile(int(tx), int(ty))
                if lt is not None: candidates.append(lt)
            except Exception: pass
        if not candidates: return None, None, default_z, True, False
        parsed = []
        for c in candidates:
            g = getattr(c, "Graphic", getattr(c, "ItemID", getattr(c, "TileID", None)))
            if g is None: continue
            g_int = int(g)
            tz = int(getattr(c, "Z", default_z) or default_z)
            parsed.append((c, g_int, tz, g_int in Functions.MINEABLE_GRAPHICS, g_int < 0x4000))
        if not parsed: return None, None, default_z, True, False
        for item in parsed:
            if item[3]: return item
        return parsed[0]

    def TargetMineTileSafe(self, x, y, z, graphic=0, is_land=False, use_failover=False):
        pass

    def MinerHasPetBodyguard(self):
        return False
