from _Classes.Class_Base import ClassBase
import _Functions.Functions as Functions
import _Data.Data_Minable as Data_Minable
from _Data.Data_Config import (blacksmithCheckIntervalSec,
                               SKIP_MISSING_COLORED_MATS, ACCEPT_LARGE_BODS)
from _Data.Data_Items import (bodItemID, ingotItemID, sewingKitItemID, tongsItemID,
                               scissorsItemID, craftingGumpID, bodBookSerial,
                               SMALL_BOD_GUMP_IDS,
                               LARGE_BOD_GUMP_IDS, BOD_OFFER_GUMP_IDS,
                               CRAFTING_RESOURCES_BAG,
                               clothItemIDs, boltOfClothItemIDs, leatherItemIDs,
                               hideItemIDs, CRAFT_MATERIAL_MENU_BUTTON)
from _Data.Data_Materials import INGOT_MATERIALS, LEATHER_MATERIALS
from _Data.Data_BOD import BLACKSMITH_BOD_ITEMS, TAILOR_BOD_ITEMS
import re
import time

# Runtime state (shared across the bot session)
botActive = True
skippedBodSerials = {}

class Class_Blacksmith(ClassBase):
    def __init__(self, api):
        super().__init__(api)
        self.name = "Blacksmith"
        # State Variables
        self.mining_state = "STATE_IDLE"
        self.saved_mining_spot = None
        self.current_mining_rune_index = 1
        self.current_mining_spot_label = ""
        self.no_ore_tile_cache = set()
        self.non_mineable_tile_cache = set()
        self.target_failover_cache = set()

    def on_start(self):
        print("[Blacksmith] Starting operations...")

    # Work position (Tokuno)
    WORK_X = 894
    WORK_Y = 1090
    WORK_Z = 26
    WORK_MAP = 4  # Tokuno

    def _at_work_position(self):
        return (API.GetMap() == self.WORK_MAP
                and API.Player.X == self.WORK_X
                and API.Player.Y == self.WORK_Y
                and API.Player.Z == self.WORK_Z)

    def main_loop(self):
        """
        Blacksmith main loop - only operates at the designated work position.
        1. Every 5 minutes: smelt ore & restock tool bags (priority task).
        2. In the gap between restocks: fill BODs if there is idle time.
        """
        while not API.StopRequested and botActive and not API.Player.IsDead:
            # --- Must be at work position to do anything ---
            if not self._at_work_position():
                API.Pause(1.0)
                continue

            # --- PRIORITY: Repair worn gear from the repair bag ---
            self.HandleRepairCycle()

            # --- PRIORITY: Restocking cycle every 5 minutes ---
            if Functions.CheckTimer('blacksmithStockTimer'):
                self.HandleRestockCycle()
                Functions.SetTimer('blacksmithStockTimer', blacksmithCheckIntervalSec)

            # --- Between restocks: fill BODs when free ---
            if not API.StopRequested and botActive and not API.Player.IsDead:
                self.HandleBodAutomation()

            API.Pause(0.2)

    def HandleRepairCycle(self):
        """Repairs every item in REPAIR_BAG_SERIAL: move it to the backpack,
        repair it with the correct tool (Functions.RepairItem), then file it in
        REFURBISHED_BAG_SERIAL for its owner to pick up."""
        from _Data.Data_Items import REPAIR_BAG_SERIAL, REFURBISHED_BAG_SERIAL
        items = Functions.GetAllContainerItems(REPAIR_BAG_SERIAL)
        if not items:
            return
        bp = Functions.GetBackpack()
        for it in items:
            if API.StopRequested or not botActive or API.Player.IsDead:
                break
            API.MoveItem(it.Serial, bp, 1)
            API.Pause(0.8)
            if Functions.RepairItem(it):
                API.MoveItem(it.Serial, REFURBISHED_BAG_SERIAL, 1)
                API.Pause(0.8)
                API.SysMsg(f"[Repair] {it.Serial} repaired -> refurbished bag", 65)

    def HandleRestockCycle(self):
        """
        Smelts raw ore from the ore bag and restocks all Tinker/Craft tool bags.
        Runs every blacksmithCheckIntervalSec (5 min). This is the priority task.
        """
        if Functions.GetBlacksmithSkill() >= 40.0:
            API.SysMsg("[Restock] Starting 5-min restock cycle...", 65)
            Functions.SmeltOreFromOreBag()
            Functions.EnsurePickaxeStock()
            Functions.EnsurePenStock()
            Functions.EnsureTongsStock()
            Functions.EnsureSkilletStock()
            Functions.EnsureSewingKitStock()
            Functions.EnsureFletchingToolStock()
            Functions.EnsureDrawKnifeStock()
        elif Functions.GetTailoringSkill() >= 40.0:
            Functions.EnsureSewingKitStock()

    def HandleBodAutomation(self):
        """
        Scans the backpack for BODs to fill. The Blacksmith stays home and never
        visits vendors — BODs are supplied by the player (purchased or received).
        Completed BODs remain in the backpack until the player moves them.
        """
        if Functions.GetBlacksmithSkill() < 40.0:
            return

        bp = Functions.GetBackpack()
        bods = API.FindTypeAll(bodItemID, bp) if hasattr(API, "FindTypeAll") else []
        if not bods:
            single = API.FindType(bodItemID, bp)
            bods = [single] if single else []

        now = time.time()
        for bod_item in bods:
            if API.StopRequested or not botActive or API.Player.IsDead:
                break
            if bod_item.Serial in skippedBodSerials and now < skippedBodSerials[bod_item.Serial]:
                continue
            self.CraftAndFillSingleBod(bod_item)



    def CloseCraftingGump(self):
        if API.HasGump(craftingGumpID):
            API.CloseGump(craftingGumpID)
            API.Pause(0.3)

    def CloseAllBodGumps(self):
        for gid in SMALL_BOD_GUMP_IDS + LARGE_BOD_GUMP_IDS + BOD_OFFER_GUMP_IDS:
            if API.HasGump(gid):
                API.CloseGump(gid)
                API.Pause(0.25)

    def _FindBodCombineGump(self):
        """Locate the open BOD gump by its 'Combine this deed' text (works for any gump ID),
        falling back to the known small/large BOD gump IDs."""
        candidates = []
        try:
            for g in (API.GetAllGumps() or []):
                gid = g.ID if hasattr(g, "ID") else int(g)
                candidates.append(gid)
        except Exception:
            pass
        for gid in SMALL_BOD_GUMP_IDS + LARGE_BOD_GUMP_IDS:
            if gid not in candidates and API.HasGump(gid):
                candidates.append(gid)
        for gid in candidates:
            try:
                if API.GumpContains("Combine this deed", gid):
                    return gid
            except Exception:
                pass
        for gid in SMALL_BOD_GUMP_IDS + LARGE_BOD_GUMP_IDS:
            if API.HasGump(gid):
                return gid
        return None

    def _GumpListsItem(self, gid, name):
        """True if the crafting gump currently displays `name` (handles case variants)."""
        variants = {name, " ".join(w.capitalize() for w in name.split())}
        for v in variants:
            try:
                if API.GumpContains(v, gid):
                    return True
            except Exception:
                pass
        return False



    def ParseBodDeed(self, bod_item):
        """
        Parses a BOD item (0x2258) from its tooltip properties.
        Returns a dict with:
            serial, isLarge, profession ("blacksmith" / None),
            exceptional (bool), material (str), amount (int),
            items (list of {"name": str, "current": int, "spec": dict or None})
        """
        raw_text = Functions.GetItemFullText(bod_item, preserve_newlines=True)
        if not raw_text:
            return None

        lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
        lower_all = raw_text.lower()

        is_large = "large bulk order" in lower_all
        exceptional = "must be exceptional" in lower_all

        # Parse required amount ("Amount to make: 15")
        amount_match = re.search(r'amount to make:\s*(\d+)', lower_all)
        target_amount = int(amount_match.group(1)) if amount_match else 0

        # Parse material requirement ("All items must be made with dull copper ingots." / "spined leather.")
        material = None
        mat_match = re.search(r'must be made with\s+([a-z\s]+?)\s+(ingots|leather)\b', lower_all)
        if mat_match:
            material = mat_match.group(1).strip()

        # Parse item lines ("platemail tunic: 0" or "fancy dress: 10")
        parsed_items = []
        ignore_prefixes = ("a bulk order", "bulk order", "small bulk order", "large bulk order", "all items must", "amount to make", "weight:", "blessed", "insured")
        for ln in lines:
            ln_low = ln.lower()
            if any(ln_low.startswith(pref) for pref in ignore_prefixes):
                continue
            m = re.match(r'^([a-z0-9\'()\-\s]+?):\s*(\d+)$', ln_low)
            if m:
                item_name = m.group(1).strip()
                cur_count = int(m.group(2))
                spec = BLACKSMITH_BOD_ITEMS.get(item_name)
                parsed_items.append({
                    "name": item_name,
                    "current": cur_count,
                    "spec": spec,
                })

        # Determine profession ("blacksmith" or "tailor")
        profession = None
        if parsed_items:
            first_name = parsed_items[0]["name"]
            if first_name in BLACKSMITH_BOD_ITEMS:
                profession = "blacksmith"

        if not profession:
            if material in INGOT_MATERIALS and material != "iron":
                profession = "blacksmith"
            elif Functions.GetItemHue(bod_item) == 0x044E:
                profession = "blacksmith"

        # Normalize default material
        if not material:
            if profession == "blacksmith":
                material = "iron"
            elif parsed_items and parsed_items[0]["spec"] and parsed_items[0]["spec"]["res"] == "leather":
                material = "cloth"
            else:
                material = "cloth"

        return {
            "serial": bod_item.Serial,
            "isLarge": is_large,
            "profession": profession,
            "exceptional": exceptional,
            "material": material,
            "amount": target_amount,
            "items": parsed_items,
        }

    def IsBodCompleted(self, bod_info):
        if not bod_info or bod_info["amount"] <= 0 or not bod_info["items"]:
            return False
        return all(entry["current"] >= bod_info["amount"] for entry in bod_info["items"])

    def EnsureCutTailoringStockInBag(self, res_type, hue):
        """
        If CRAFTING_RESOURCES_BAG only has uncut bolts of cloth or uncut hides of the needed hue,
        pulls a stack to backpack and cuts them with scissors (0x0F9E) so cut cloth/leather is available.
        """
        bp = Functions.GetBackpack()
        scissors = Functions.FindScissors(bp) or Functions.FindScissors(CRAFTING_RESOURCES_BAG)
        if not scissors:
            return False

        if scissors.Container != bp:
            API.MoveItem(scissors.Serial, bp, 1)
            API.Pause(0.75)

        raw_ids = boltOfClothItemIDs if res_type == "cloth" else hideItemIDs
        for raw_id in raw_ids:
            if hasattr(API, "FindTypeAll"):
                stacks = API.FindTypeAll(raw_id, CRAFTING_RESOURCES_BAG) or []
            else:
                single = API.FindType(raw_id, CRAFTING_RESOURCES_BAG)
                stacks = [single] if single else []

            for st in stacks:
                if Functions.GetItemHue(st) == hue:
                    pull_amt = min(10, getattr(st, "Amount", 1) or 1)
                    API.MoveItem(st.Serial, bp, pull_amt)
                    API.Pause(0.8)
                    bp_raw = API.FindType(raw_id, bp)
                    if bp_raw:
                        API.CancelTarget()
                        API.UseObject(scissors.Serial)
                        if API.WaitForTarget(timeout=2.0):
                            API.Target(bp_raw.Serial)
                            API.Pause(0.8)
                        return True
        return False

    def PullCraftingResourceForBod(self, res_type, material_name, min_needed):
        """
        Ensures at least `min_needed` units of the required ingot/cloth/leather (matching hue)
        are in the player's backpack, pulling from CRAFTING_RESOURCES_BAG.
        """
        bp = Functions.GetBackpack()
        if res_type == "ingot":
            mat_info = INGOT_MATERIALS.get(material_name, INGOT_MATERIALS["iron"])
            hue = mat_info["hue"]
            candidate_ids = [ingotItemID]
        elif res_type == "leather":
            mat_info = LEATHER_MATERIALS.get(material_name, LEATHER_MATERIALS["regular"])
            hue = mat_info["hue"]
            candidate_ids = leatherItemIDs
        else: # "cloth"
            hue = 0x0000
            candidate_ids = clothItemIDs

        # Check if backpack already has enough
        current_in_bp = sum(Functions.CountTypeInContainer(gid, bp, hue) for gid in candidate_ids)
        if current_in_bp >= min_needed:
            return True

        self.CloseCraftingGump()
        API.UseObject(CRAFTING_RESOURCES_BAG)
        API.Pause(0.8)

        pull_target = max(min_needed * 3, 40)
        for gid in candidate_ids:
            if hasattr(API, "FindTypeAll"):
                stacks = API.FindTypeAll(gid, CRAFTING_RESOURCES_BAG) or []
            else:
                single = API.FindType(gid, CRAFTING_RESOURCES_BAG)
                stacks = [single] if single else []

            for st in stacks:
                if Functions.GetItemHue(st) == hue:
                    avail = getattr(st, "Amount", 1) or 1
                    to_move = min(pull_target - current_in_bp, avail)
                    if to_move > 0:
                        API.MoveItem(st.Serial, bp, to_move)
                        API.Pause(0.85)
                        current_in_bp = sum(Functions.CountTypeInContainer(g, bp, hue) for g in candidate_ids)
                        if current_in_bp >= min_needed:
                            return True

        # If cloth/leather wasn't cut yet, try cutting bolts/hides from CRAFTING_RESOURCES_BAG
        if res_type in ("cloth", "leather"):
            if self.EnsureCutTailoringStockInBag(res_type, hue):
                current_in_bp = sum(Functions.CountTypeInContainer(g, bp, hue) for g in candidate_ids)
                if current_in_bp >= min_needed:
                    return True

        return current_in_bp >= min_needed

    def EnsureCraftToolInBackpack(self, profession):
        """Ensures at least 1 Tongs (for Blacksmithy) or Sewing Kit (for Tailoring) is in backpack."""
        bp = Functions.GetBackpack()
        if profession == "blacksmith":
            if Functions.CountTypeInContainer(tongsItemID, bp) < 1:
                Functions.EnsureTongsStock()
            return API.FindType(tongsItemID, bp)
        else:
            if Functions.CountTypeInContainer(sewingKitItemID, bp) < 1:
                Functions.EnsureSewingKitStock()
            return API.FindType(sewingKitItemID, bp)

    def IsCraftedItemExceptional(self, item):
        text = Functions.GetItemFullText(item).lower()
        return "exceptional" in text

    def CombineItemIntoBod(self, bod_serial, item_serial):
        """Opens the Small BOD gump, clicks Combine (button 2), and targets `item_serial`."""
        self.CloseCraftingGump()
        self.CloseAllBodGumps()

        API.CancelTarget()
        API.UseObject(bod_serial)
        API.Pause(0.75)

        active_gid = self._FindBodCombineGump()

        if not active_gid:
            API.SysMsg("BOD WARNING: Small BOD gump did not open to combine item.", 33)
            return False

        API.ReplyGump(2, active_gid)
        if API.WaitForTarget(timeout=2.5):
            API.Target(item_serial)
            API.Pause(0.75)
            self.CloseAllBodGumps()
            return True

        self.CloseAllBodGumps()
        return False

    def SelectCraftingMaterialIfNeeded(self, tool_serial, res_type, material_name):
        """Selects colored ingot or colored leather in the 0x38920ABD crafting gump."""
        if res_type == "cloth":
            return True
        if res_type == "ingot" and material_name == "iron":
            mat_btn = INGOT_MATERIALS["iron"]["btn"]
        elif res_type == "ingot":
            mat_btn = INGOT_MATERIALS.get(material_name, {}).get("btn")
        else:
            mat_btn = LEATHER_MATERIALS.get(material_name, {}).get("btn")

        if not mat_btn:
            return False

        if not API.HasGump(craftingGumpID):
            API.CancelTarget()
            API.UseObject(tool_serial)
            API.WaitForGump(craftingGumpID, 3.0)

        if API.HasGump(craftingGumpID):
            API.ReplyGump(CRAFT_MATERIAL_MENU_BUTTON, craftingGumpID)
            API.Pause(0.6)
            if API.HasGump(craftingGumpID):
                API.ReplyGump(mat_btn, craftingGumpID)
                API.Pause(0.6)
                return True
        return False



    def CraftAndFillSingleBod(self, bod_item):
        """Crafts all missing items for a Small Blacksmith or Tailor BOD and combines them into the deed."""
        bod_info = self.ParseBodDeed(bod_item)
        if not bod_info:
            return False

        profession = bod_info["profession"]
        if not profession:
            return False

        # Check if this character has the required craft skill
        if profession == "blacksmith" and Functions.GetBlacksmithSkill() < 40.0:
            return False
        if profession == "tailor" and Functions.GetTailoringSkill() < 40.0:
            return False

        # Handle Large BODs: leave in backpack/book, don't turn in
        if bod_info["isLarge"]:
            if self.IsBodCompleted(bod_info):
                skippedBodSerials[bod_info["serial"]] = time.time() + 999999.0
                API.SysMsg(f"BOD: Large {profession.capitalize()} BOD complete — left in backpack.", 65)
                return True
            if bodBookSerial and Functions.FindObjectSafe(bodBookSerial):
                API.MoveItem(bod_info["serial"], bodBookSerial, 0)
                API.Pause(0.8)
            return False

        # Already complete — mark done, leave in backpack for player to collect
        if self.IsBodCompleted(bod_info):
            skippedBodSerials[bod_info["serial"]] = time.time() + 999999.0
            API.SysMsg(f"BOD: {profession.capitalize()} BOD complete — left in backpack.", 65)
            return True

        if not bod_info["items"]:
            return False

        entry = bod_info["items"][0]
        spec = entry["spec"]
        if not spec:
            API.SysMsg(f"BOD WARNING: Unknown BOD item '{entry['name']}', skipping.", 48)
            skippedBodSerials[bod_info["serial"]] = time.time() + 600.0
            return False

        bp = Functions.GetBackpack()
        res_type = spec["res"]
        res_cost = spec["cost"]
        item_graphic = spec["itemID"]
        material_name = bod_info["material"]
        need_exceptional = bod_info["exceptional"]

        if res_type == "ingot":
            expected_hue = INGOT_MATERIALS.get(material_name, INGOT_MATERIALS["iron"])["hue"]
        elif res_type == "leather":
            expected_hue = LEATHER_MATERIALS.get(material_name, LEATHER_MATERIALS["regular"])["hue"]
        else:
            expected_hue = 0x0000

        API.SysMsg(
            f"BOD: Filling {profession.capitalize()} BOD -> {entry['name']} "
            f"({entry['current']}/{bod_info['amount']}, mat={material_name}, exc={need_exceptional})",
            65,
        )

        material_selected = False
        safety_attempts = 0
        mismatch_streak = 0
        max_mismatch = 3   # stop after N crafts that produce no matching item (prevents crafting the wrong goods in a loop)
        max_attempts = (bod_info["amount"] - entry["current"]) * 8 + 10

        while not API.StopRequested and botActive and not API.Player.IsDead and safety_attempts < max_attempts:
            safety_attempts += 1

            # Refresh BOD progress from tooltip
            refreshed_item = Functions.FindObjectSafe(bod_info["serial"])
            if not refreshed_item:
                break
            bod_info = self.ParseBodDeed(refreshed_item)
            if not bod_info or self.IsBodCompleted(bod_info):
                break

            # First check if a matching valid item is already sitting loose in the backpack
            existing_items = (API.FindTypeAll(item_graphic, bp) if hasattr(API, "FindTypeAll") else []) if item_graphic else []  # graphic 0: can't verify identity of loose items
            combined_loose = False
            for loose in (existing_items or []):
                if Functions.GetItemHue(loose) == expected_hue:
                    if not need_exceptional or self.IsCraftedItemExceptional(loose):
                        if self.CombineItemIntoBod(bod_info["serial"], loose.Serial):
                            combined_loose = True
                            material_selected = False
                            break
            if combined_loose:
                continue

            # Ensure crafting resources are in the backpack
            if not self.PullCraftingResourceForBod(res_type, material_name, res_cost):
                API.SysMsg(f"BOD WARNING: Out of {material_name} {res_type} for '{entry['name']}'!", 33)
                if SKIP_MISSING_COLORED_MATS:
                    skippedBodSerials[bod_info["serial"]] = time.time() + 300.0
                self.CloseCraftingGump()
                return False

            # Ensure crafting tool (Tongs or Sewing Kit) is in the backpack
            tool = self.EnsureCraftToolInBackpack(profession)
            if not tool:
                API.SysMsg(f"BOD ERROR: No crafting tool available for {profession}!", 33)
                self.CloseCraftingGump()
                return False

            # Open crafting gump & select material (if colored ingot/leather)
            if not API.HasGump(craftingGumpID):
                API.CancelTarget()
                API.UseObject(tool.Serial)
                API.WaitForGump(craftingGumpID, 3.0)
                material_selected = False

            if not material_selected:
                self.SelectCraftingMaterialIfNeeded(tool.Serial, res_type, material_name)
                material_selected = True

            # Record existing item serials in backpack before crafting
            # itemID 0 = graphic unknown (dump pending): diff all top-level bp items
            if item_graphic and hasattr(API, "FindTypeAll"):
                before_serials = {it.Serial for it in (API.FindTypeAll(item_graphic, bp) or [])}
            elif not item_graphic:
                before_serials = {it.Serial for it in (API.ItemsInContainer(bp) or [])}
            else:
                before_serials = set()

            # Switch to the correct category, then craft
            if API.HasGump(craftingGumpID):
                API.ReplyGump(spec["catBtn"], craftingGumpID)
                API.Pause(1.0)
            if API.HasGump(craftingGumpID):
                API.ReplyGump(spec["itemBtn"], craftingGumpID)
                API.Pause(1.8)

            # Locate the newly crafted item in backpack
            if item_graphic and hasattr(API, "FindTypeAll"):
                after_items = API.FindTypeAll(item_graphic, bp) or []
            elif not item_graphic:
                after_items = API.ItemsInContainer(bp) or []
            else:
                after_items = []
            new_items = [it for it in (after_items or []) if it.Serial not in before_serials]
            if not new_items:
                mismatch_streak += 1
                if mismatch_streak >= max_mismatch:
                    API.SysMsg(f"BOD ERROR: Crafted {mismatch_streak}x but never produced '{entry['name']}' (graphic 0x{item_graphic:04X}). The category/item button is probably wrong for this item - aborting to avoid crafting the wrong goods.", 48)
                    break
                continue
            mismatch_streak = 0

            crafted = new_items[0]
            if need_exceptional and not self.IsCraftedItemExceptional(crafted):
                API.SysMsg(f"BOD: Non-exceptional {entry['name']} -> disposing...", 48)
                Functions.DisposeNonExceptionalItem(crafted, profession)
                material_selected = False
                continue

            self.CombineItemIntoBod(bod_info["serial"], crafted.Serial)
            material_selected = False

        self.CloseCraftingGump()

        # Check if BOD is now finished — leave in backpack for player to collect
        final_item = Functions.FindObjectSafe(bod_info["serial"])
        if final_item:
            final_info = self.ParseBodDeed(final_item)
            if final_info and self.IsBodCompleted(final_info):
                skippedBodSerials[bod_info["serial"]] = time.time() + 999999.0
                API.SysMsg(f"BOD: {profession.capitalize()} BOD complete — left in backpack.", 65)
                return True

        return False


