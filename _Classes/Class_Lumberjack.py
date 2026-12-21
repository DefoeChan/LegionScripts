from _Classes.Class_Base import ClassBase
import _Functions.Functions as Functions


class Class_Lumberjack(ClassBase):
    """Chops trees around the current chop spot, then unloads wood at home and
    restocks its axe. Mirrors Class_Miner's gather/unload loop."""

    def __init__(self, api):
        super().__init__(api)
        self.name = "Lumberjack"

        # --- Lumberjacking cycle state ---
        self.state = "IDLE"                       # IDLE -> CHOPPING -> HOME_UNLOAD
        self.current_rune_index = 0               # index into the recall spot list
        self.saved_chopping_spot = None           # (x, y) tile we started chopping at
        self.last_seen_position = None            # for "did I move" cache resets

        # Tile caches (mirrors Class_Miner)
        self.no_wood_tile_cache = set()           # tiles that yielded no wood (depleted)
        self.non_choppable_tile_cache = set()     # tiles with no tree static
        self.target_failover_cache = set()        # tiles needing absolute-target fallback

    def on_start(self):
        print("[Lumberjack] Starting operations...")
        self._verify_axe_available()

    def main_loop(self):
        if not getattr(API, "Player", None) or API.Player.IsDead:
            return
        try:
            if self.state == "IDLE":
                self.HandleChoppingCycle()
            elif self.state == "CHOPPING":
                self.ChopSurroundingTilesAtSpot()
            elif self.state == "HOME_UNLOAD":
                self.PerformHomeUnloadAndRestock()
        except Exception as e:
            print(f"[Lumberjack] main_loop error: {e}")

    # ------------------------------------------------------------------ utils
    def _verify_axe_available(self):
        bp = Functions.GetBackpack()
        if bp is None:
            return
        count = Functions.CountTypeInContainer(Functions.axeItemID, bp)
        g = f"0x{Functions.axeItemID:X}"
        if count > 0:
            print(f"[Lumberjack] Found {count} axe(s) (graphic {g}) in backpack.")
        else:
            print(f"[Lumberjack] WARNING: no item of graphic {g} in backpack. "
                  f"If that is not your axe, set Functions.axeItemID to the correct axe graphic.")

    def ResetChoppingTileCaches(self):
        self.no_wood_tile_cache.clear()
        self.non_choppable_tile_cache.clear()
        self.target_failover_cache.clear()

    def ResetChoppingCachesIfMoved(self):
        px = int(getattr(API.Player, "X", 0) or 0)
        py = int(getattr(API.Player, "Y", 0) or 0)
        if self.last_seen_position is None:
            self.last_seen_position = (px, py)
            return
        lx, ly = self.last_seen_position
        if abs(px - lx) > 3 or abs(py - ly) > 3:
            self.ResetChoppingTileCaches()
        self.last_seen_position = (px, py)

    def _try_defend(self):
        """Best-effort bodyguard/defense hook (method names vary by base class).
        Returns True if we defended this tick; never raises."""
        candidates = [
            ("LumberjackHasPetBodyguard", "HandleLumberjackDefense"),
            ("MinerHasPetBodyguard", "HandleMinerDefense"),
            ("HasPetBodyguard", "HandleDefense"),
        ]
        for has_name, do_name in candidates:
            has = getattr(self, has_name, None)
            do = getattr(self, do_name, None)
            if not (callable(has) and callable(do)):
                continue
            try:
                if has():
                    return bool(do())
            except Exception as e:
                print(f"[Lumberjack] defense hook error ({do_name}): {e}")
        fn = getattr(Functions, "HandlePetHealing", None)
        if callable(fn):
            try:
                return bool(fn(API.Player))
            except Exception:
                pass
        return False

    # ---------------------------------------------------- rune recall helpers
    def GetLumberRunebooks(self, debug=False):
        try:
            return Functions.FindAllRunebooksInBackpack() or []
        except Exception:
            return []

    # Alias so generic recall helpers that call instance.GetMiningRunebooks() work.
    GetMiningRunebooks = GetLumberRunebooks

    # ------------------------------------------------------ tile / tree info
    def GetTreeTileInfo(self, tx, ty):
        """Return (graphic, z, is_choppable) for the tile at (tx, ty)."""
        default_z = int(getattr(API.Player, "Z", 0) or 0)
        candidates = []
        if hasattr(API, "GetStaticsAt"):
            try:
                for s in (API.GetStaticsAt(int(tx), int(ty)) or []):
                    if s is not None:
                        candidates.append(s)
            except Exception:
                pass
        if not candidates:
            return None, default_z, False

        best = None
        for s in candidates:
            g = getattr(s, "Graphic", getattr(s, "ItemID", getattr(s, "TileID", None)))
            if g is None:
                continue
            try:
                g_int = int(g)
            except Exception:
                continue
            tz = int(getattr(s, "Z", default_z) or default_z)
            if g_int in Functions.TREE_GRAPHICS:
                return g_int, tz, True                 # known choppable tree
            if bool(getattr(s, "IsVegetation", False)) and best is None:
                best = (g_int, tz)                      # unknown vegetation candidate

        if best is not None:
            g_int, tz = best
            self._log_unknown_tree_graphic(g_int)
            return g_int, tz, True                      # try it; wood-count guard rejects if wrong
        return None, default_z, False

    def _log_unknown_tree_graphic(self, g_int):
        key = f"unknown_tree_{g_int}"
        try:
            if Functions.CheckTimer(key, 60.0):
                Functions.SetTimer(key)
                API.SysMsg(f"[Lumberjack] Saw vegetation graphic 0x{g_int:X} not in TREE_GRAPHICS; trying it. "
                           f"Add it to _Data/Data_Items.py if it yields wood.")
        except Exception:
            pass

    def TargetChopTileSafe(self, x, y, z, graphic=0, use_failover=False):
        """Target a tree tile. Primary: relative static target by graphic; fallback: absolute."""
        px = int(getattr(API.Player, "X", 0) or 0)
        py = int(getattr(API.Player, "Y", 0) or 0)
        dx, dy = int(x) - px, int(y) - py

        if use_failover:
            try:
                API.Target(int(x), int(y), int(z), int(graphic))
            except TypeError:
                API.Target(int(x), int(y), int(z))
            return

        if graphic and hasattr(API, "TargetTileRel"):
            try:
                API.TargetTileRel(dx, dy, int(graphic))
                return
            except Exception:
                pass
        if hasattr(API, "TargetLandRel"):
            API.TargetLandRel(dx, dy)
            return
        try:
            API.Target(int(x), int(y), int(z), int(graphic))
        except TypeError:
            API.Target(int(x), int(y), int(z))

    # -------------------------------------------------------------- tool find
    def GetBackpackAxe(self):
        bp = Functions.GetBackpack()
        if bp is not None and hasattr(API, "FindTypeAll"):
            try:
                axes = API.FindTypeAll(Functions.axeItemID, bp.Serial) or []
                if axes:
                    return axes[0]
            except Exception:
                pass
        # May already be wielded; search the whole inventory.
        for name in ("FindType", "FindTypeAll"):
            fn = getattr(API, name, None)
            if fn is None:
                continue
            for args in ((Functions.axeItemID,), (Functions.axeItemID, 0)):
                try:
                    res = fn(*args)
                except Exception:
                    continue
                if isinstance(res, (list, tuple)):
                    res = res[0] if res else None
                if res is not None and getattr(res, "Serial", 0):
                    return res
        return None

    # ------------------------------------------------------------- cycle step
    def HandleChoppingCycle(self):
        if API.Player.IsDead:
            return
        # Bodyguard + defense first (chivalry-only character; rely on the Hiryu).
        if self._try_defend():
            return

        # If we wandered off the saved spot, recall back to it before chopping.
        if self.saved_chopping_spot is not None:
            px, py = int(API.Player.X), int(API.Player.Y)
            sx, sy = self.saved_chopping_spot
            if abs(px - sx) > 3 or abs(py - sy) > 3:
                Functions.RecallToSpot(self, self.current_rune_index, requiredMana=20)
                API.Pause(1.0)

        if self.state == "IDLE":
            Functions.RecallToSpot(self, self.current_rune_index, requiredMana=20)
            API.Pause(1.0)
            self.state = "CHOPPING"

    def ChopSurroundingTilesAtSpot(self):
        bp = Functions.GetBackpack()
        if Functions.IsOverweightThreshold(0.90):
            self.PerformHomeUnloadAndRestock()
            return

        # Dismount before chopping.
        if getattr(API.Player, "Mount", None) is not None:
            API.UseObject(API.Player.Serial)
            API.Pause(0.8)

        if self.saved_chopping_spot is None:
            self.saved_chopping_spot = (int(API.Player.X), int(API.Player.Y))
            self.last_seen_position = None
            self.ResetChoppingTileCaches()

        self.ResetChoppingCachesIfMoved()

        originX, originY = self.saved_chopping_spot
        originZ = int(getattr(API.Player, "Z", 0) or 0)
        startingWoodCount = Functions.CountTypeInContainer(Functions.woodItemID, bp)

        offsets = [
            (0, 0), (0, -1), (0, 1), (-1, 0), (1, 0),
            (-1, -1), (-1, 1), (1, -1), (1, 1),
        ]

        for dx, dy in offsets:
            targetX = originX + dx
            targetY = originY + dy
            tile_key = (targetX, targetY)

            if API.Player.IsDead or API.StopRequested or len(Functions.GetAggressiveMobs()) > 0 or Functions.IsOverweightThreshold(0.90):
                return

            if tile_key in self.no_wood_tile_cache or tile_key in self.non_choppable_tile_cache:
                continue

            tree_graphic, tree_z, is_choppable = self.GetTreeTileInfo(targetX, targetY)
            if not is_choppable:
                self.non_choppable_tile_cache.add(tile_key)
                continue

            axe = self.GetBackpackAxe()
            if not axe:
                self.PerformHomeUnloadAndRestock()
                return

            wood_before = Functions.CountTypeInContainer(Functions.woodItemID, bp)
            use_failover = tile_key in self.target_failover_cache

            while not API.StopRequested:
                if API.Player.IsDead or len(Functions.GetAggressiveMobs()) > 0 or Functions.IsOverweightThreshold(0.90):
                    break

                API.CancelTarget()
                API.UseObject(axe.Serial)
                try:
                    got_target = API.WaitForTarget(timeout=2.0)
                except Exception:
                    got_target = False

                if got_target:
                    self.TargetChopTileSafe(
                        targetX, targetY,
                        tree_z if tree_z is not None else originZ,
                        graphic=tree_graphic,
                        use_failover=use_failover,
                    )
                else:
                    self.target_failover_cache.add(tile_key)
                    break

                if use_failover:
                    self.target_failover_cache.discard(tile_key)

                API.Pause(0.8)

                wood_after = Functions.CountTypeInContainer(Functions.woodItemID, bp)
                if wood_after > wood_before:
                    continue                      # still yielding; keep chopping this tree
                self.no_wood_tile_cache.add(tile_key)   # depleted or bad target
                break

        if len(Functions.GetAggressiveMobs()) == 0 and not API.StopRequested:
            endingWoodCount = Functions.CountTypeInContainer(Functions.woodItemID, bp)
            if endingWoodCount <= startingWoodCount:
                API.SysMsg(f"Lumberjacking alert: spot at ({originX}, {originY}) yielded 0 wood (too close to previous spot).")
            self.PerformHomeUnloadAndRestock()

    def IsLumberjackReadyToLeave(self):
        bp = Functions.GetBackpack()
        if Functions.CountTypeInContainer(Functions.woodItemID, bp) > 0:
            return False
        if Functions.CountTypeInContainer(Functions.axeItemID, bp) < 1:
            return False
        hits_max = getattr(API.Player, "HitsMax", 100)
        stam, stam_max = Functions.GetPlayerStamina()
        if API.Player.Hits < hits_max or stam < stam_max:
            return False
        return True

    def PerformHomeUnloadAndRestock(self):
        self.state = "HOME_UNLOAD"
        bp = Functions.GetBackpack()
        self.saved_chopping_spot = None
        if not Functions.RecallHomeUsingBook():
            API.SysMsg("Lumberjack: Recall home failed - staying put, will retry next cycle.", 33)
            return   # state stays HOME_UNLOAD -> main loop retries the whole unload cycle
        self.ResetChoppingTileCaches()
        API.Pause(1.0)
        Functions.PathfindToHomeCoord(timeout_sec=25.0)
        API.Pause(1.0)
        if not Functions.AtHomeUnloadSpot():
            API.SysMsg("Lumberjack: NOT on the exact home unload spot - skipping unload/restock this cycle.", 33)
            return

        # Unload all wood into the home chest.
        self.UnloadWoodFromBackpack(bp, Functions.dropChestSerial, max_passes=4)

        # Meat & apples -> Fridge (home only).
        Functions.OffloadFoodToFridge(bp)
        Functions.FeedPetIfNeeded(self, at_home=True)   # feed the pet NOW - this unload blocks main_loop; fridge is only reachable here

        # Restock an axe from the supply bag if we're low.
        neededAxes = 1 - Functions.CountTypeInContainer(Functions.axeItemID, bp)
        if neededAxes > 0 and Functions.axeSupplyBagSerial:
            API.UseObject(Functions.axeSupplyBagSerial)
            API.Pause(1.0)
            if hasattr(API, "FindTypeAll"):
                bagAxe = API.FindTypeAll(Functions.axeItemID, Functions.axeSupplyBagSerial) or []
                for a in bagAxe[:neededAxes]:
                    API.MoveItem(a.Serial, bp, 1)
                    API.Pause(0.95)

        # Wait until fully unloaded and rested before heading to the next spot.
        if not self.IsLumberjackReadyToLeave():
            API.SysMsg("Lumberjack: Resting at base until HP & Stamina reach 100% and backpack is clear...", 65)
            while (not API.StopRequested and not self.IsLumberjackReadyToLeave()
                   and Functions.botActive and not API.Player.IsDead):
                if len(Functions.GetAggressiveMobs()) > 0:
                    self._try_defend()
                    continue
                API.Pause(0.5)

        # Advance to the next chop spot and head back out.
        self.current_rune_index += 1
        self.state = "IDLE"

    def UnloadWoodFromBackpack(self, bp, chest_serial, max_passes=4):
        if not chest_serial or chest_serial == 0x00000000:
            API.SysMsg("[Lumberjack] No drop chest serial set (Functions.dropChestSerial); skipping wood unload.")
            return False
        for _ in range(max_passes):
            moved_any = False
            try:
                woods = API.FindTypeAll(Functions.woodItemID, bp.Serial) or []
            except Exception:
                woods = []
            for w in woods:
                if w is None:
                    continue
                if API.MoveItem(w.Serial, chest_serial, 1):
                    moved_any = True
                    API.Pause(0.2)
            if not moved_any:
                break
        return Functions.CountTypeInContainer(Functions.woodItemID, bp) == 0
