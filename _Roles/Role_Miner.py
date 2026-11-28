from _Roles.Role_Base import RoleBase
import _Utils.Utils as Utils
import _Data.Data_Minable as Data_Minable
import API

class Role_Miner(RoleBase):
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

    def on_start(self):
        print("[Miner] Starting operations...")

    def main_loop(self):
        # Logic to be extracted
        pass

    def HandleMiningCycle():
    
        if len(GetAggressiveMobs()) > 0: return
    
        if savedMiningSpot is not None:
            spotX, spotY = savedMiningSpot
            if API.Player.X != spotX or API.Player.Y != spotY:
                API.SysMsg(f"Miner: Returning to active mining spot ({spotX}, {spotY})...", 65)
                RunToTile(spotX, spotY)
                return
    
        if miningState == "STATE_IDLE":
            RecallToSpot(currentMiningRuneIndex, requiredMana=20)
            miningState = "STATE_MINING"
        elif miningState == "STATE_MINING":
            MineSurroundingTilesAtSpot()
        elif miningState == "STATE_HOME_UNLOAD":
            PerformHomeUnloadAndRestock()
    

    def MineSurroundingTilesAtSpot():
    
        bp = GetBackpack()
        if IsOverweightThreshold(0.90):
            PerformHomeUnloadAndRestock()
            return
    
        if getattr(API.Player, "Mount", None) is not None:
            API.UseObject(API.Player.Serial)
            API.Pause(0.8)
    
        if savedMiningSpot is None:
            savedMiningSpot = (int(API.Player.X), int(API.Player.Y))
            ResetMiningTileCaches()
    
        ResetMiningCachesIfMoved()
    
        originX, originY = savedMiningSpot
        originZ = int(API.Player.Z)
        startingOreCount = GetTotalOreCountInBackpack(bp)
    
        # Prioritized 3x3 offsets (center -> cardinal -> diagonal)
        offsets = [
            (0, 0),
            (0, -1), (0, 1), (-1, 0), (1, 0),
            (-1, -1), (-1, 1), (1, -1), (1, 1),
        ]
    
        for dx, dy in offsets:
            targetX = originX + dx
            targetY = originY + dy
            tile_key = (targetX, targetY)
    
            if len(GetAggressiveMobs()) > 0 or IsOverweightThreshold(0.90) or API.Player.IsDead or API.StopRequested:
                return
    
            if tile_key in NO_ORE_TILE_CACHE or tile_key in NON_MINEABLE_TILE_CACHE:
                continue
    
            _, tile_graphic, tile_z, is_mineable, is_land = GetMineableTileInfo(targetX, targetY)
            if not is_mineable:
                NON_MINEABLE_TILE_CACHE.add(tile_key)
                continue
    
            API.ClearJournal()
    
            while not API.StopRequested:
                if IsOverweightThreshold(0.90) or len(GetAggressiveMobs()) > 0:
                    return
    
                pickaxe = GetBackpackPickaxeWithLeastUses()
                if not pickaxe:
                    PerformHomeUnloadAndRestock()
                    return
    
                use_failover = tile_key in TARGET_FAILOVER_CACHE
                API.CancelTarget()
                API.UseObject(pickaxe.Serial)
                if API.WaitForTarget(timeout=2.0):
                    TargetMineTileSafe(
                        targetX,
                        targetY,
                        tile_z if tile_z is not None else originZ,
                        graphic=tile_graphic,
                        is_land=is_land,
                        use_failover=use_failover,
                    )
                else:
                    TARGET_FAILOVER_CACHE.add(tile_key)
                    break
    
                if use_failover:
                    TARGET_FAILOVER_CACHE.discard(tile_key)
    
                API.Pause(0.8)
    
                if any(API.InJournal(msg) for msg in NO_ORE_JOURNAL_TEXTS):
                    NO_ORE_TILE_CACHE.add(tile_key)
                    TARGET_FAILOVER_CACHE.discard(tile_key)
                    API.ClearJournal()
                    break
    
                if any(API.InJournal(msg) for msg in INVALID_TILE_JOURNAL_TEXTS):
                    NON_MINEABLE_TILE_CACHE.add(tile_key)
                    TARGET_FAILOVER_CACHE.discard(tile_key)
                    API.ClearJournal()
                    break
    
                if any(API.InJournal(msg) for msg in SIGHT_FAILOVER_JOURNAL_TEXTS):
                    API.ClearJournal()
                    if not use_failover:
                        TARGET_FAILOVER_CACHE.add(tile_key)
                        continue
                    NO_ORE_TILE_CACHE.add(tile_key)
                    TARGET_FAILOVER_CACHE.discard(tile_key)
                    break
    
                if not any(API.InJournal(msg) for msg in DIG_PROGRESS_JOURNAL_TEXTS) and not use_failover:
                    TARGET_FAILOVER_CACHE.add(tile_key)
    
                API.ClearJournal()
                if len(GetAggressiveMobs()) > 0:
                    return
                API.Pause(0.4)
    
        if len(GetAggressiveMobs()) == 0:
            endingOreCount = GetTotalOreCountInBackpack(bp)
            if endingOreCount <= startingOreCount:
                SendGuildMessage(f"Mining alert: {currentMiningSpotLabel} at ({originX}, {originY}) yielded 0 ore (too close to previous spot).")
            PerformHomeUnloadAndRestock()

    def IsMinerReadyToLeave():
        bp = GetBackpack()
        if GetTotalOreCountInBackpack(bp) > 0:
            return False
    
        if GetTotalRareGemCountInBackpack(bp) > 0:
            return False
    
        if GetTotalGoldCountInBackpack(bp) > 0:
            return False
    
        if CountTypeInContainer(pickaxeItemID, bp) < 2:
            return False
    
        hits_max = getattr(API.Player, "HitsMax", 100)
        mana_max = getattr(API.Player, "ManaMax", 100)
        stam, stam_max = GetPlayerStamina()
        if API.Player.Hits < hits_max or API.Player.Mana < mana_max or stam < stam_max:
            return False
        return True

    def PerformHomeUnloadAndRestock():
    
    
        savedMiningSpot = None  
        bp = GetBackpack()
    
        # 1. Recall Home using Magery Recall (Button 5)
        if RecallHomeUsingBook():
            ResetMiningTileCaches()
    
        # 2. Directly pathfind onto exact home coordinate X=765, Y=1160, Z=25 after recalling home
        PathfindToHomeCoord(HOME_DEST_X, HOME_DEST_Y, HOME_DEST_Z, timeout_sec=25.0)
    
        # 3. Unload ores into dropChestSerial, rare mining gems into CRAFTING_RESOURCES_BAG, and gold into goldBagSerial
        UnloadOresFromBackpack(bp, dropChestSerial, max_passes=4)
        UnloadGemsFromBackpack(bp, CRAFTING_RESOURCES_BAG, max_passes=3)
        UnloadGoldFromBackpack(bp, goldBagSerial, max_passes=3)
    
        # 4. Restock
        neededPickaxes = 2 - CountTypeInContainer(pickaxeItemID, bp)
        if neededPickaxes > 0:
            API.UseObject(pickaxeSupplyBagSerial)
            API.Pause(1.0)
            if hasattr(API, "FindTypeAll"):
                bagPickaxes = API.FindTypeAll(pickaxeItemID, pickaxeSupplyBagSerial) or []
                for p in bagPickaxes[:neededPickaxes]:
                    API.MoveItem(p.Serial, bp, 1)
                    API.Pause(0.95)
    
        # 5. Wait safely at home AND actively retry unloading/restocking if anything remained
        if not IsMinerReadyToLeave():
            API.SysMsg('Miner: Resting at base until HP, Mana & Stamina reach 100% and backpack is clear...', 65)
            while not API.StopRequested and not IsMinerReadyToLeave() and botActive and not API.Player.IsDead:
                if len(GetAggressiveMobs()) > 0:
                    HandleMinerDefense()
                    continue
    
                if GetTotalOreCountInBackpack(bp) > 0:
                    UnloadOresFromBackpack(bp, dropChestSerial, max_passes=2)
    
                if GetTotalRareGemCountInBackpack(bp) > 0:
                    UnloadGemsFromBackpack(bp, CRAFTING_RESOURCES_BAG, max_passes=2)
    
                if GetTotalGoldCountInBackpack(bp) > 0:
                    UnloadGoldFromBackpack(bp, goldBagSerial, max_passes=2)
    
                if CountTypeInContainer(pickaxeItemID, bp) < 2:
                    neededPickaxes = 2 - CountTypeInContainer(pickaxeItemID, bp)
                    API.UseObject(pickaxeSupplyBagSerial)
                    API.Pause(1.0)
                    if hasattr(API, "FindTypeAll"):
                        bagPickaxes = API.FindTypeAll(pickaxeItemID, pickaxeSupplyBagSerial) or []
                        for p in bagPickaxes[:neededPickaxes]:
                            API.MoveItem(p.Serial, bp, 1)
                            API.Pause(0.95)
    
                API.Pause(1.0)
    
        # 6. Advance Index
        miningBooks = GetMiningRunebooks()
        maxRunes = len(miningBooks) * 16 if miningBooks else 16
        currentMiningRuneIndex = (currentMiningRuneIndex % maxRunes) + 1
    
        API.SysMsg(f"Miner: Fully rested! Recalling to Mining Spot #{currentMiningRuneIndex} of {maxRunes}...", 65)
        RecallToSpot(currentMiningRuneIndex, requiredMana=20)
        miningState = "STATE_MINING"

    def GetBackpackPickaxeWithLeastUses():
        bp = GetBackpack()
        if hasattr(API, "FindTypeAll"):
            pickaxes = API.FindTypeAll(pickaxeItemID, bp) or []
            if not pickaxes: return None
            return pickaxes[0]
        return API.FindType(pickaxeItemID, bp)

    def HandleMinerDefense():
        """
        Defends the Miner:
        - If Followers >= 2 (bonded pet bodyguard active): ensures 'all guard', honors full-health target,
          engages API.Attack(target) so the guarding pet attacks it (never 'all kill'), and stands by
          casting Cure and Greater Heal when needed.
        - If Followers < 2 (solo miner): uses Magery (Mind Blast since EI is 0, plus Cure & Greater Heal).
        """
    
    
        mobs = GetAggressiveMobs()
        if IsWaitingForLoot(mobs):
            return
    
        if not mobs:
            return
    
        magery = GetSkill('Magery')
        mana = getattr(API.Player, "Mana", 100)
        hits = getattr(API.Player, "Hits", 100)
        hits_max = getattr(API.Player, "HitsMax", 100)
        has_pet_bodyguard = MinerHasPetBodyguard()
    
        # 1. Cure poison / Greater Heal self when needed
        if CheckTimer('mageHealTimer'):
            if getattr(API.Player, "IsPoisoned", False) and magery >= 40.0 and mana >= 10:
                API.CancelTarget()
                API.CastSpell('Cure')
                if API.WaitForTarget(timeout=2.0):
                    API.TargetSelf()
                SetTimer('mageHealTimer', 2.0)
                return
    
            heal_threshold = 0.80 if has_pet_bodyguard else 0.75
            if hits < (hits_max * heal_threshold) and magery >= 50.0 and mana >= 11:
                API.CancelTarget()
                API.CastSpell('Greater Heal')
                if API.WaitForTarget(timeout=2.2):
                    API.TargetSelf()
                SetTimer('mageHealTimer', 2.2)
                return
    
        # 2. Select closest attacker
        targetToAttack = min(mobs, key=lambda m: m.Distance)
        lastTargetSerial = targetToAttack.Serial
        lastTargetPos = (targetToAttack.X, targetToAttack.Y)
    
        # 3. Pet Bodyguard Mode (Followers >= 2): guard mode + attack target (no 'all kill'), then wait & heal/cure
        if has_pet_bodyguard:
            if CheckTimer('petGuardCmdTimer'):
                if hasattr(API, "Msg"):
                    API.Msg("all guard")
                elif hasattr(API, "Say"):
                    API.Say("all guard")
                SetTimer('petGuardCmdTimer', 12.0)
    
            TryHonorFullHealthTarget(targetToAttack)
            SetWarModeSafe(True)
            API.Attack(targetToAttack.Serial)
            return
    
        # 4. Solo Miner Mode (Followers < 2): Honor at full health, engage war mode, and cast Mind Blast
        TryHonorFullHealthTarget(targetToAttack)
        SetWarModeSafe(True)
        API.Attack(targetToAttack.Serial)
    
        if targetToAttack.Distance > 10:
            RunToTile(targetToAttack.X, targetToAttack.Y)
            return
    
        if not CheckTimer('minerCastTimer'):
            return
    
        if magery >= 50.0 and mana >= 14:
            API.CancelTarget()
            API.CastSpell('Mind Blast')
            if API.WaitForTarget(timeout=2.4):
                API.Target(targetToAttack.Serial)
            SetTimer('minerCastTimer', 2.1)
        elif magery >= 40.0 and mana >= 11:
            API.CancelTarget()
            API.CastSpell('Lightning')
            if API.WaitForTarget(timeout=2.0):
                API.Target(targetToAttack.Serial)
            SetTimer('minerCastTimer', 1.8)
        elif magery >= 30.0 and mana >= 9:
            API.CancelTarget()
            API.CastSpell('Fireball')
            if API.WaitForTarget(timeout=1.8):
                API.Target(targetToAttack.Serial)
            SetTimer('minerCastTimer', 1.6)

    def ResetMiningTileCaches():
        """Clears per-spot depleted, non-mineable, and failover tile caches."""
    
        NO_ORE_TILE_CACHE.clear()
        NON_MINEABLE_TILE_CACHE.clear()
        TARGET_FAILOVER_CACHE.clear()
        LAST_MINING_CACHE_POS = (int(API.Player.X), int(API.Player.Y), int(API.Player.Z))

    def ResetMiningCachesIfMoved():
        """Clears per-spot caches if the miner's coordinates changed."""
    
        pos = (int(API.Player.X), int(API.Player.Y), int(API.Player.Z))
        if LAST_MINING_CACHE_POS is None:
            LAST_MINING_CACHE_POS = pos
            return
        if pos != LAST_MINING_CACHE_POS:
            ResetMiningTileCaches()

    def GetMineableTileInfo(tx, ty):
        """
        Inspects map tile (tx, ty) across GetTile, GetStaticsAt, and GetLandTile.
        Returns (tile_obj, graphic_int_or_None, tile_z, is_mineable, is_land).
        If no tile API returns valid data, returns (None, None, int(API.Player.Z), True, False) so the bot still attempts mining.
        """
        candidates = []
        default_z = int(getattr(API.Player, "Z", 0) or 0)
    
        if hasattr(API, "GetTile"):
            try:
                t = API.GetTile(int(tx), int(ty))
                if t is not None:
                    candidates.append(t)
            except Exception:
                pass
    
        if hasattr(API, "GetStaticsAt"):
            try:
                statics = API.GetStaticsAt(int(tx), int(ty)) or []
                for s in statics:
                    if s is not None:
                        candidates.append(s)
            except Exception:
                pass
    
        if hasattr(API, "GetLandTile"):
            try:
                lt = API.GetLandTile(int(tx), int(ty))
                if lt is not None:
                    candidates.append(lt)
            except Exception:
                pass
    
        if not candidates:
            return None, None, default_z, True, False
    
        parsed = []
        for c in candidates:
            g = getattr(c, "Graphic", getattr(c, "ItemID", getattr(c, "TileID", None)))
            if g is None:
                continue
            g_int = int(g)
            tz = int(getattr(c, "Z", default_z) or default_z)
            parsed.append((c, g_int, tz, g_int in MINEABLE_GRAPHICS, g_int < 0x4000))
    
        if not parsed:
            return None, None, default_z, True, False
    
        for item in parsed:
            if item[3]:
                return item
    
        return parsed[0]

    def TargetTileSafe(x, y, z, graphic=0):
        """Targets a map tile (x, y, z) using TazUO's overloaded API.Target(x, y, z)."""
        if hasattr(API, "TargetXYZ"):
            API.TargetXYZ(x, y, z)
            return
        if hasattr(API, "TargetTile"):
            try:
                API.TargetTile(x, y, z, graphic)
                return
            except TypeError:
                API.TargetTile(x, y, z)
                return
        if hasattr(API, "TargetGround"):
            try:
                API.TargetGround(x, y, z, graphic)
                return
            except TypeError:
                API.TargetGround(x, y, z)
                return
        try:
            API.Target(x, y, z, graphic)
        except TypeError:
            API.Target(x, y, z)

    def TargetMineTileSafe(tx, ty, tileZ, graphic=None, is_land=False, use_failover=False):
        """
        Smart tile targeting for cave, rock, and mountainside tiles:
        - Uses TargetLandRel(dx, dy) for land/mountain tiles (< 0x4000) or failover attempts.
        - Uses TargetTileRel(dx, dy, graphic) for static cave/rock graphics (>= 0x4000).
        - Falls back to absolute TargetTileSafe(tx, ty, tileZ, graphic) if relative helpers fail or are absent.
        """
        dx = int(tx) - int(API.Player.X)
        dy = int(ty) - int(API.Player.Y)
    
        if (is_land or use_failover) and hasattr(API, "TargetLandRel"):
            API.TargetLandRel(dx, dy)
            API.Pause(0.15)
            if not API.HasTarget():
                return
    
        if graphic is not None and not is_land and hasattr(API, "TargetTileRel"):
            for _ in range(3):
                if not API.HasTarget():
                    API.WaitForTarget(timeout=0.35)
                API.TargetTileRel(dx, dy, int(graphic))
                API.Pause(0.15)
                if not API.HasTarget():
                    return
    
        if API.HasTarget():
            TargetTileSafe(tx, ty, tileZ, int(graphic) if graphic is not None else 0)
            API.Pause(0.15)
        if API.HasTarget():
            API.CancelTarget()

    def CombineOreStacksInContainer(container_serial):
        """Combines separate ore stacks of identical (Graphic, Hue) inside container_serial so 1-unit piles merge."""
        for oreId in oreItemIDs:
            if hasattr(API, "FindTypeAll"):
                ores = API.FindTypeAll(oreId, container_serial) or []
            else:
                ores = []
            if len(ores) <= 1:
                continue
    
            by_hue = {}
            for o in ores:
                by_hue.setdefault(GetItemHue(o), []).append(o)
    
            for hue, group in by_hue.items():
                if len(group) <= 1:
                    continue
                target_stack = group[0]
                for extra_stack in group[1:]:
                    if API.StopRequested or not botActive:
                        return
                    API.MoveItem(extra_stack.Serial, target_stack.Serial, 0)
                    API.Pause(0.85)

    def EnsurePickaxeStock():
        EnsureTinkeredItemStock(
            pickaxeItemID,
            pickaxeSupplyBagSerial,
            pickaxeGumpButton,
            PICKAXE_STOCK_TARGET,
            4,
            "Pickaxe"
        )

    def FindSmeltableOreInContainer(container_serial):
        """Returns the first ore stack in container_serial with enough units to smelt (1 for 0x19B9, 2+ for others)."""
        for oreId in oreItemIDs:
            min_needed = 1 if oreId == 0x19B9 else 2
            if hasattr(API, "FindTypeAll"):
                ores = API.FindTypeAll(oreId, container_serial) or []
                for o in ores:
                    if (getattr(o, "Amount", 1) or 1) >= min_needed:
                        return o
            else:
                ore = API.FindType(oreId, container_serial)
                if ore and (getattr(ore, "Amount", 1) or 1) >= min_needed:
                    return ore
        return None

    def GetMiningRunebooks(debug=False):
        raw_books = FindAllRunebooksInBackpack()
        books = []
        debug_descriptions = []
    
        for book in raw_books:
            full_text = GetItemFullText(book)
            debug_descriptions.append(f"0x{book.Serial:X}: '{full_text}'")
            match = re.search(r'mining\s*(\d+)', full_text, re.IGNORECASE)
            if match:
                book_num = int(match.group(1))
                books.append((book_num, full_text, book))
    
        if not books and debug:
            if debug_descriptions:
                API.SysMsg(f"Miner DEBUG: Found {len(raw_books)} runebooks -> " + " | ".join(debug_descriptions), 48)
            else:
                API.SysMsg(f"Miner DEBUG: 0 runebooks (0x22C5) detected in backpack 0x{GetBackpack() or 0:X}.", 48)
    
        # Sort numerically by book number (Mining 01 -> Mining 02 -> Mining 03 -> Mining 10)
        books.sort(key=lambda x: x[0])
        return [b[2] for b in books]

    def GetTotalOreCountInBackpack(bp=None):
        if bp is None:
            bp = GetBackpack()
        total = 0
        for oreId in oreItemIDs:
            total += CountTypeInContainer(oreId, bp)
        return total

    def MinerHasPetBodyguard():
        """True when the Miner has >= 2 follower slots occupied (bonded pet bodyguard active)."""
        return GetPlayerFollowers() >= 2

    def SmeltOreFromOreBag():
        """
        Smelts ore directly inside oreBagSerial without moving ore into the backpack.
        If an ore pile is too large for the resulting ingots (0.1 stones each) to fit safely in the
        Blacksmith's backpack, separates a large ingot-safe chunk inside oreBagSerial and smelts that chunk.
        """
        bp = GetBackpack()
        API.UseObject(oreBagSerial)
        API.Pause(0.8)
    
        CombineOreStacksInContainer(oreBagSerial)
    
        if not FindSmeltableOreInContainer(oreBagSerial):
            return
    
        forge = FindNearbyForge()
        if not forge:
            API.SysMsg("Blacksmith ERROR: No forge found within 3 tiles to smelt ore!", 33)
            return
    
        API.UseObject(CRAFTING_RESOURCES_BAG)
        API.Pause(0.8)
        API.SysMsg("Blacksmith: Smelting ore directly from ore bag...", 65)
    
        smelt_guard = 0
        while not API.StopRequested and botActive and not API.Player.IsDead and smelt_guard < 150:
            API.UseObject(oreBagSerial)
            API.Pause(0.5)
    
            oreStack = FindSmeltableOreInContainer(oreBagSerial)
            if not oreStack:
                break
    
            if not DepositIngotsIfNeeded(bp, force=False):
                break
    
            oreGraphic = getattr(oreStack, "Graphic", 0x19B9)
            minUnitsRequired = 1 if oreGraphic == 0x19B9 else 2
            stackAmount = getattr(oreStack, "Amount", 1) or 1
            ingotsPerUnit = ORE_INGOT_YIELD.get(oreGraphic, 2.0)
            ingotWeightPerOreUnit = ingotsPerUnit * 0.1
    
            curWeight = getattr(API.Player, "Weight", 0) or 0
            maxWeight = getattr(API.Player, "WeightMax", getattr(API.Player, "MaxWeight", 400)) or 400
            safeAvailableWeight = max(0.0, (maxWeight - 10) - curWeight)
            expectedIngotWeight = stackAmount * ingotWeightPerOreUnit
    
            targetOreToSmelt = oreStack
    
            if expectedIngotWeight > safeAvailableWeight:
                if not DepositIngotsIfNeeded(bp, force=True):
                    break
                curWeight = getattr(API.Player, "Weight", 0) or 0
                safeAvailableWeight = max(0.0, (maxWeight - 10) - curWeight)
    
                if (stackAmount * ingotWeightPerOreUnit) > safeAvailableWeight:
                    maxSafeUnits = int(safeAvailableWeight // ingotWeightPerOreUnit)
                    if maxSafeUnits < minUnitsRequired:
                        API.SysMsg("Blacksmith WARNING: Backpack too full to hold resulting ingots safely!", 33)
                        break
    
                    if stackAmount - maxSafeUnits == 1 and (maxSafeUnits - 1) >= minUnitsRequired:
                        maxSafeUnits -= 1
    
                    splitChunk = SplitOreChunkInsideBag(oreStack, maxSafeUnits, oreBagSerial)
                    if not splitChunk:
                        API.SysMsg("Blacksmith WARNING: Failed to split ore chunk inside ore bag.", 33)
                        break
                    targetOreToSmelt = splitChunk
    
            smelt_guard += 1
            API.ClearJournal()
            API.CancelTarget()
            API.UseObject(targetOreToSmelt.Serial)
            if API.WaitForTarget(timeout=2.0):
                API.Target(forge.Serial)
            API.Pause(1.1)
    
            if API.InJournal("not enough of metal-bearing ore"):
                API.ClearJournal()
                CombineOreStacksInContainer(oreBagSerial)
                if not FindSmeltableOreInContainer(oreBagSerial):
                    break
    
            DepositIngotsIfNeeded(bp, force=False)
    
        CombineOreStacksInContainer(oreBagSerial)
        DepositIngotsIfNeeded(bp, force=True)
        API.SysMsg("Blacksmith: Finished smelting ore batch.", 65)

    def SplitOreChunkInsideBag(ore_stack, chunk_amount, container_serial):
        """
        Splits `chunk_amount` units off `ore_stack` and places the split stack back inside `container_serial`
        (without moving any ore into the player's backpack). Returns the newly separated ore item object.
        """
        graphic = getattr(ore_stack, "Graphic", 0x19B9)
        hue = GetItemHue(ore_stack)
        before_serials = set()
        if hasattr(API, "FindTypeAll"):
            for o in (API.FindTypeAll(graphic, container_serial) or []):
                before_serials.add(o.Serial)
    
        API.MoveItem(ore_stack.Serial, container_serial, chunk_amount)
        API.Pause(0.95)
    
        if hasattr(API, "FindTypeAll"):
            for o in (API.FindTypeAll(graphic, container_serial) or []):
                if o.Serial not in before_serials and GetItemHue(o) == hue:
                    return o
            for o in (API.FindTypeAll(graphic, container_serial) or []):
                if GetItemHue(o) == hue and (getattr(o, "Amount", 0) or 0) == chunk_amount:
                    return o
        return None

    def UnloadOresFromBackpack(bp, chest_serial, max_passes=4):
        """Moves all ores in backpack into chest_serial with retries to recover from action-throttle delays."""
        chest = FindObjectSafe(chest_serial)
        if not chest:
            return False
    
        for attempt in range(max_passes):
            if API.StopRequested or not botActive or API.Player.IsDead:
                return False
    
            if GetTotalOreCountInBackpack(bp) == 0:
                return True
    
            API.UseObject(chest.Serial)
            API.Pause(1.0)
    
            for oreId in oreItemIDs:
                if hasattr(API, "FindTypeAll"):
                    ores = API.FindTypeAll(oreId, bp) or []
                else:
                    single = API.FindType(oreId, bp)
                    ores = [single] if single else []
    
                for ore in ores:
                    if API.StopRequested or not botActive:
                        return False
                    API.MoveItem(ore.Serial, chest.Serial, 0)
                    API.Pause(1.1)
    
            if GetTotalOreCountInBackpack(bp) == 0:
                return True
    
            API.SysMsg(f"Miner: Retrying leftover ore unload (attempt {attempt + 2}/{max_passes})...", 48)
            API.Pause(1.2)
    
        return GetTotalOreCountInBackpack(bp) == 0

