from _Roles.Role_Base import RoleBase
import _Utils.Utils as Utils
import _Data.Data_Minable as Data_Minable
import API

class Role_Blacksmith(RoleBase):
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

    def main_loop(self):
        # Logic to be extracted
        pass

    def HandleBodAutomation():
        """
        Runs Blacksmith & Tailor BOD automation:
        1. Every 31 minutes, checks both Blacksmith and Tailor vendors for new BOD offers.
        2. Fills any Small Blacksmith / Tailor BODs in backpack and turns them in to the vendor.
        """
        has_smith = GetBlacksmithSkill() >= 40.0
        has_tailor = GetTailoringSkill() >= 40.0
        if not has_smith and not has_tailor:
            return
    
        # 1. Poll Blacksmith & Tailor vendors every 31 minutes
        if CheckTimer('bodVendorCheckTimer'):
            API.SysMsg("BOD: Checking Blacksmith & Tailor vendors for new BOD offers...", 65)
            if has_smith:
                RequestBodFromVendor("blacksmith")
                API.Pause(0.8)
            if has_tailor:
                RequestBodFromVendor("tailor")
                API.Pause(0.8)
            SetTimer('bodVendorCheckTimer', bodCheckIntervalSec)
    
        # 2. Scan backpack for any BODs to fill and return
        bp = GetBackpack()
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
            CraftAndFillSingleBod(bod_item)
    

    def FindBodVendor(profession):
        """
        Returns the configured Blacksmith or Tailor vendor mobile, or auto-detects the nearest
        matching NPC vendor within 12 tiles if the configured serial is 0x00000000.
        """
        configured_serial = blacksmithVendorSerial if profession == "blacksmith" else tailorVendorSerial
        if configured_serial:
            vendor = FindObjectSafe(configured_serial)
            if vendor:
                return vendor
    
        keywords = (
            ("blacksmith", "weaponsmith", "armorer", "armourer")
            if profession == "blacksmith"
            else ("tailor", "weaver")
        )
    
        mobs = API.GetAllMobiles() or []
        best_vendor = None
        best_dist = 999
    
        for m in mobs:
            if not m or m.Serial == API.Player.Serial or getattr(m, "IsDead", False):
                continue
            dist = getattr(m, "Distance", 99)
            if dist > 12:
                continue
            name_lower = (getattr(m, "Name", "") or "").lower()
            title_lower = (getattr(m, "Title", "") or "").lower()
            full_id = f"{name_lower} {title_lower}"
            if any(kw in full_id for kw in keywords) and dist < best_dist:
                best_dist = dist
                best_vendor = m
    
        return best_vendor

    def CloseCraftingGump():
        if API.HasGump(craftingGumpID):
            API.CloseGump(craftingGumpID)
            API.Pause(0.3)

    def CloseAllBodGumps():
        for gid in SMALL_BOD_GUMP_IDS + LARGE_BOD_GUMP_IDS + BOD_OFFER_GUMP_IDS:
            if API.HasGump(gid):
                API.CloseGump(gid)
                API.Pause(0.25)

    def RequestBodFromVendor(profession):
        """Walks to the Blacksmith or Tailor vendor, requests a BOD offer via context menu, and accepts it."""
        vendor = FindBodVendor(profession)
        if not vendor:
            API.SysMsg(f"BOD: No {profession.capitalize()} vendor found nearby (set serial or stand within 12 tiles).", 48)
            return False
    
        if getattr(vendor, "Distance", 99) > 2:
            if not WalkToMobile(vendor, max_dist=2, timeout_sec=8.0):
                API.SysMsg(f"BOD: Could not reach {profession.capitalize()} vendor.", 33)
                return False
    
        # Try primary configured context menu index first, then standard adjacent indices if needed
        candidate_indices = [BOD_VENDOR_CONTEXT_INDEX]
        for fallback_idx in (1, 0, 2):
            if fallback_idx not in candidate_indices:
                candidate_indices.append(fallback_idx)
    
        for ctx_idx in candidate_indices:
            if API.StopRequested or not botActive or API.Player.IsDead:
                return False
    
            API.ClearJournal()
            API.CancelTarget()
            API.ContextMenu(vendor.Serial, ctx_idx)
            API.Pause(1.0)
    
            # Check Small BOD Offer Gump
            for gid in SMALL_BOD_GUMP_IDS:
                if API.HasGump(gid):
                    API.ReplyGump(1, gid)
                    API.Pause(0.8)
                    API.SysMsg(f"BOD: Accepted new Small {profession.capitalize()} BOD!", 65)
                    return True
    
            # Check Large BOD Offer Gump
            for gid in LARGE_BOD_GUMP_IDS:
                if API.HasGump(gid):
                    if ACCEPT_LARGE_BODS:
                        API.ReplyGump(1, gid)
                        API.Pause(0.8)
                        API.SysMsg(f"BOD: Accepted new Large {profession.capitalize()} BOD!", 65)
                    else:
                        API.CloseGump(gid)
                    return True
    
            if API.InJournal("offer may be available") or API.InJournal("not ready") or API.InJournal("try again"):
                API.SysMsg(f"BOD: {profession.capitalize()} vendor offer not ready yet.", 48)
                return False
    
        return False

    def ParseBodDeed(bod_item):
        """
        Parses a BOD item (0x2258) from its tooltip properties.
        Returns a dict with:
          serial, isLarge, profession ("blacksmith" / "tailor" / None),
          exceptional (bool), material (str), amount (int),
          items (list of {"name": str, "current": int, "spec": dict or None})
        """
        raw_text = GetItemFullText(bod_item, preserve_newlines=True)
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
        ignore_prefixes = (
            "a bulk order", "bulk order", "small bulk order", "large bulk order",
            "all items must", "amount to make", "weight:", "blessed", "insured"
        )
        for ln in lines:
            ln_low = ln.lower()
            if any(ln_low.startswith(pref) for pref in ignore_prefixes):
                continue
            m = re.match(r'^([a-z0-9\'\-\s]+?):\s*(\d+)$', ln_low)
            if m:
                item_name = m.group(1).strip()
                cur_count = int(m.group(2))
                spec = BLACKSMITH_BOD_ITEMS.get(item_name) or TAILOR_BOD_ITEMS.get(item_name)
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
            elif first_name in TAILOR_BOD_ITEMS:
                profession = "tailor"
    
        if not profession:
            if material in INGOT_MATERIALS and material != "iron":
                profession = "blacksmith"
            elif material in LEATHER_MATERIALS and material != "regular":
                profession = "tailor"
            elif GetItemHue(bod_item) == 0x044E:
                profession = "blacksmith"
            elif GetItemHue(bod_item) == 0x0483:
                profession = "tailor"
    
        # Normalize default material
        if not material:
            if profession == "blacksmith":
                material = "iron"
            elif parsed_items and parsed_items[0]["spec"] and parsed_items[0]["spec"]["res"] == "leather":
                material = "regular"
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

    def IsBodCompleted(bod_info):
        if not bod_info or bod_info["amount"] <= 0 or not bod_info["items"]:
            return False
        return all(entry["current"] >= bod_info["amount"] for entry in bod_info["items"])

    def EnsureCutTailoringStockInBag(res_type, hue):
        """
        If CRAFTING_RESOURCES_BAG only has uncut bolts of cloth or uncut hides of the needed hue,
        pulls a stack to backpack and cuts them with scissors (0x0F9E) so cut cloth/leather is available.
        """
        bp = GetBackpack()
        scissors = API.FindType(scissorsItemID, bp) or API.FindType(scissorsItemID, CRAFTING_RESOURCES_BAG)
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
                if GetItemHue(st) == hue:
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

    def PullCraftingResourceForBod(res_type, material_name, min_needed):
        """
        Ensures at least `min_needed` units of the required ingot/cloth/leather (matching hue)
        are in the player's backpack, pulling from CRAFTING_RESOURCES_BAG.
        """
        bp = GetBackpack()
        if res_type == "ingot":
            mat_info = INGOT_MATERIALS.get(material_name, INGOT_MATERIALS["iron"])
            hue = mat_info["hue"]
            candidate_ids = [ingotItemID]
        elif res_type == "leather":
            mat_info = LEATHER_MATERIALS.get(material_name, LEATHER_MATERIALS["regular"])
            hue = mat_info["hue"]
            candidate_ids = leatherItemIDs
        else:  # "cloth"
            hue = 0x0000
            candidate_ids = clothItemIDs
    
        # Check if backpack already has enough
        current_in_bp = sum(CountTypeInContainer(gid, bp, hue) for gid in candidate_ids)
        if current_in_bp >= min_needed:
            return True
    
        CloseCraftingGump()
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
                if GetItemHue(st) == hue:
                    avail = getattr(st, "Amount", 1) or 1
                    to_move = min(pull_target - current_in_bp, avail)
                    if to_move > 0:
                        API.MoveItem(st.Serial, bp, to_move)
                        API.Pause(0.85)
                        current_in_bp = sum(CountTypeInContainer(g, bp, hue) for g in candidate_ids)
                        if current_in_bp >= min_needed:
                            return True
    
        # If cloth/leather wasn't cut yet, try cutting bolts/hides from CRAFTING_RESOURCES_BAG
        if res_type in ("cloth", "leather"):
            if EnsureCutTailoringStockInBag(res_type, hue):
                current_in_bp = sum(CountTypeInContainer(g, bp, hue) for g in candidate_ids)
                if current_in_bp >= min_needed:
                    return True
    
        return current_in_bp >= min_needed

    def EnsureCraftToolInBackpack(profession):
        """Ensures at least 1 Tongs (for Blacksmithy) or Sewing Kit (for Tailoring) is in backpack."""
        bp = GetBackpack()
        if profession == "blacksmith":
            if CountTypeInContainer(tongsItemID, bp) < 1:
                EnsureTongsStock()
            return API.FindType(tongsItemID, bp)
        else:
            if CountTypeInContainer(sewingKitItemID, bp) < 1:
                EnsureSewingKitStock()
            return API.FindType(sewingKitItemID, bp)

    def IsCraftedItemExceptional(item):
        text = GetItemFullText(item).lower()
        return "exceptional" in text

    def CombineItemIntoBod(bod_serial, item_serial):
        """Opens the Small BOD gump, clicks Combine (button 2), and targets `item_serial`."""
        CloseCraftingGump()
        CloseAllBodGumps()
    
        API.CancelTarget()
        API.UseObject(bod_serial)
        API.Pause(0.75)
    
        active_gid = None
        for gid in SMALL_BOD_GUMP_IDS:
            if API.HasGump(gid):
                active_gid = gid
                break
    
        if not active_gid:
            API.SysMsg("BOD WARNING: Small BOD gump did not open to combine item.", 33)
            return False
    
        API.ReplyGump(2, active_gid)
        if API.WaitForTarget(timeout=2.5):
            API.Target(item_serial)
            API.Pause(0.75)
            CloseAllBodGumps()
            return True
    
        CloseAllBodGumps()
        return False

    def SelectCraftingMaterialIfNeeded(tool_serial, res_type, material_name):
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

    def TurnInCompletedBod(bod_serial, profession):
        """Walks to the Blacksmith or Tailor vendor and drops the completed BOD onto them."""
        vendor = FindBodVendor(profession)
        if not vendor:
            API.SysMsg(f"BOD: Cannot turn in completed {profession} BOD (vendor not found).", 33)
            return False
    
        if getattr(vendor, "Distance", 99) > 2:
            if not WalkToMobile(vendor, max_dist=2, timeout_sec=8.0):
                return False
    
        CloseCraftingGump()
        CloseAllBodGumps()
        API.CancelTarget()
        API.MoveItem(bod_serial, vendor.Serial, 0)
        API.Pause(1.0)
    
        # Close any reward/confirmation popup if the server displays one
        CloseAllBodGumps()
        API.SysMsg(f"BOD: Turned in completed {profession.capitalize()} BOD to vendor!", 65)
        return True

    def CraftAndFillSingleBod(bod_item):
        """Crafts all missing items for a Small Blacksmith or Tailor BOD and combines them into the deed."""
        bod_info = ParseBodDeed(bod_item)
        if not bod_info:
            return False
    
        profession = bod_info["profession"]
        if not profession:
            return False
    
        # Check if this character has the required craft skill
        if profession == "blacksmith" and GetBlacksmithSkill() < 40.0:
            return False
        if profession == "tailor" and GetTailoringSkill() < 40.0:
            return False
    
        # Handle Large BODs: turn in if complete, otherwise store in BOD book if configured
        if bod_info["isLarge"]:
            if IsBodCompleted(bod_info):
                return TurnInCompletedBod(bod_info["serial"], profession)
            if bodBookSerial and FindObjectSafe(bodBookSerial):
                API.MoveItem(bod_info["serial"], bodBookSerial, 0)
                API.Pause(0.8)
            return False
    
        # Turn in immediately if already complete
        if IsBodCompleted(bod_info):
            return TurnInCompletedBod(bod_info["serial"], profession)
    
        if not bod_info["items"]:
            return False
    
        entry = bod_info["items"][0]
        spec = entry["spec"]
        if not spec:
            API.SysMsg(f"BOD WARNING: Unknown BOD item '{entry['name']}', skipping.", 48)
            skippedBodSerials[bod_info["serial"]] = time.time() + 600.0
            return False
    
        bp = GetBackpack()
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
        max_attempts = (bod_info["amount"] - entry["current"]) * 8 + 10
    
        while not API.StopRequested and botActive and not API.Player.IsDead and safety_attempts < max_attempts:
            safety_attempts += 1
    
            # Refresh BOD progress from tooltip
            refreshed_item = FindObjectSafe(bod_info["serial"])
            if not refreshed_item:
                break
            bod_info = ParseBodDeed(refreshed_item)
            if not bod_info or IsBodCompleted(bod_info):
                break
    
            # First check if a matching valid item is already sitting loose in the backpack
            existing_items = API.FindTypeAll(item_graphic, bp) if hasattr(API, "FindTypeAll") else []
            combined_loose = False
            for loose in (existing_items or []):
                if GetItemHue(loose) == expected_hue:
                    if not need_exceptional or IsCraftedItemExceptional(loose):
                        if CombineItemIntoBod(bod_info["serial"], loose.Serial):
                            combined_loose = True
                            material_selected = False
                            break
            if combined_loose:
                continue
    
            # Ensure crafting resources are in the backpack
            if not PullCraftingResourceForBod(res_type, material_name, res_cost):
                API.SysMsg(f"BOD WARNING: Out of {material_name} {res_type} for '{entry['name']}'!", 33)
                if SKIP_MISSING_COLORED_MATS:
                    skippedBodSerials[bod_info["serial"]] = time.time() + 300.0
                CloseCraftingGump()
                return False
    
            # Ensure crafting tool (Tongs or Sewing Kit) is in the backpack
            tool = EnsureCraftToolInBackpack(profession)
            if not tool:
                API.SysMsg(f"BOD ERROR: No crafting tool available for {profession}!", 33)
                CloseCraftingGump()
                return False
    
            # Open crafting gump & select material (if colored ingot/leather)
            if not API.HasGump(craftingGumpID):
                API.CancelTarget()
                API.UseObject(tool.Serial)
                API.WaitForGump(craftingGumpID, 3.0)
                material_selected = False
    
            if not material_selected:
                SelectCraftingMaterialIfNeeded(tool.Serial, res_type, material_name)
                material_selected = True
    
            # Record existing item serials in backpack before crafting
            before_serials = {
                it.Serial for it in (API.FindTypeAll(item_graphic, bp) or [])
            } if hasattr(API, "FindTypeAll") else set()
    
            # Select category and craft item
            if API.HasGump(craftingGumpID):
                API.ReplyGump(spec["catBtn"], craftingGumpID)
                API.Pause(0.55)
            if API.HasGump(craftingGumpID):
                API.ReplyGump(spec["itemBtn"], craftingGumpID)
                API.Pause(1.8)
    
            # Locate the newly crafted item in backpack
            after_items = API.FindTypeAll(item_graphic, bp) if hasattr(API, "FindTypeAll") else []
            new_items = [it for it in (after_items or []) if it.Serial not in before_serials]
            if not new_items:
                continue
    
            crafted = new_items[0]
            if need_exceptional and not IsCraftedItemExceptional(crafted):
                API.SysMsg(f"BOD: Non-exceptional {entry['name']} -> disposing...", 48)
                DisposeNonExceptionalItem(crafted, profession)
                material_selected = False
                continue
    
            CombineItemIntoBod(bod_info["serial"], crafted.Serial)
            material_selected = False
    
        CloseCraftingGump()
    
        # Check if BOD is now finished and turn it in to the vendor
        final_item = FindObjectSafe(bod_info["serial"])
        if final_item:
            final_info = ParseBodDeed(final_item)
            if final_info and IsBodCompleted(final_info):
                return TurnInCompletedBod(final_info["serial"], profession)
    
        return False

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

    def DepositIngotsIfNeeded(bp, force=False):
        """Deposits ingots from backpack into CRAFTING_RESOURCES_BAG if forced or backpack weight exceeds 75%."""
        if CountTypeInContainer(ingotItemID, bp) <= 0:
            return True
        curWeight = getattr(API.Player, "Weight", 0) or 0
        maxWeight = getattr(API.Player, "WeightMax", getattr(API.Player, "MaxWeight", 400)) or 400
        if not force and curWeight < (maxWeight * 0.75):
            return True
        API.UseObject(CRAFTING_RESOURCES_BAG)
        API.Pause(0.6)
        return MoveAllTypeFromBackpackToContainer(ingotItemID, bp, CRAFTING_RESOURCES_BAG, "Ingot")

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

    def EnsureTinkerToolStock():
        if GetSkill('Tinkering') < 30.0:
            return
        bp = GetBackpack()
        API.UseObject(tinkerToolBagSerial)
        API.Pause(0.8)
    
        currentToolCount = CountTypeInContainer(tinkerToolItemID, tinkerToolBagSerial)
        if currentToolCount >= 10: 
            return
    
        API.SysMsg(f"Tinker: Auto-crafting Tinker Tools ({currentToolCount}/10)...", 65)
    
        while not API.StopRequested and currentToolCount < 10 and botActive and not API.Player.IsDead:
            backpackTools = CountTypeInContainer(tinkerToolItemID, bp)
            if backpackTools < 1:
                if API.HasGump(tinkeringGumpID):
                    API.CloseGump(tinkeringGumpID)
                    API.Pause(0.3)
    
                spareTool = API.FindType(tinkerToolItemID, tinkerToolBagSerial)
                if spareTool:
                    API.MoveItem(spareTool.Serial, bp, 1)
                    API.Pause(0.8)
                else:
                    API.SysMsg("Tinker ERROR: Out of Tinker Tools entirely!", 33)
                    break
    
            backpackIngots = CountTypeInContainer(ingotItemID, bp, ingotColor)
            if backpackIngots < 4:
                if API.HasGump(tinkeringGumpID):
                    API.CloseGump(tinkeringGumpID)
                    API.Pause(0.3)
                if not PullPlainIngotsToBackpack(bp, 50):
                    API.SysMsg("Tinker ERROR: Out of Plain Iron Ingots (0x0000) in Crafting Resources Bag!", 33)
                    break
    
            if not API.HasGump(tinkeringGumpID):
                tinkerTool = API.FindType(tinkerToolItemID, bp)
                if tinkerTool:
                    API.CancelTarget()
                    API.UseObject(tinkerTool.Serial)
                    API.WaitForGump(tinkeringGumpID, 3.0)
    
            if API.HasGump(tinkeringGumpID):
                API.ReplyGump(tinkerToolGumpButton, tinkeringGumpID)
                API.Pause(2.2)
    
            if hasattr(API, "FindTypeAll"):
                tools = API.FindTypeAll(tinkerToolItemID, bp) or []
                for idx in range(1, len(tools)):
                    API.MoveItem(tools[idx].Serial, tinkerToolBagSerial, 1)
                    API.Pause(0.6)
    
            currentToolCount = CountTypeInContainer(tinkerToolItemID, tinkerToolBagSerial)
            API.SysMsg(f"Tinker: Tool bag stock: {currentToolCount}/10", 65)
    
        if API.HasGump(tinkeringGumpID): API.CloseGump(tinkeringGumpID)

    def EnsureTinkeredItemStock(item_id, target_bag_serial, gump_button, target_count, ingots_per_craft, label, retain_in_backpack=0):
        """Generic Tinker restocker that crafts `item_id` via Tinkering until `target_bag_serial` holds `target_count`, while keeping `retain_in_backpack` in the backpack."""
        bp = GetBackpack()
        if GetSkill('Tinkering') < 30.0:
            if retain_in_backpack > 0:
                EnsureToolRetainedInBackpack(item_id, bp, target_bag_serial, label)
            return
    
        EnsureTinkerToolStock()
    
        API.UseObject(target_bag_serial)
        API.Pause(0.8)
    
        if CountTypeInContainer(item_id, bp) > retain_in_backpack:
            if not MoveAllTypeFromBackpackToContainer(item_id, bp, target_bag_serial, label, keep_count=retain_in_backpack):
                return
    
        currentCount = CountTypeInContainer(item_id, target_bag_serial)
        if currentCount >= target_count:
            if retain_in_backpack > 0:
                EnsureToolRetainedInBackpack(item_id, bp, target_bag_serial, label)
            return
    
        API.SysMsg(f"Blacksmith/Tinker: Auto-crafting {label}s ({currentCount}/{target_count})...", 65)
    
        while not API.StopRequested and currentCount < target_count and botActive and not API.Player.IsDead:
            backpackIngots = CountTypeInContainer(ingotItemID, bp, ingotColor)
            if backpackIngots < ingots_per_craft:
                if API.HasGump(tinkeringGumpID):
                    API.CloseGump(tinkeringGumpID)
                    API.Pause(0.3)
                if not PullPlainIngotsToBackpack(bp, 50):
                    API.SysMsg(f"Tinker ERROR: Out of Plain Iron Ingots (0x0000) in Crafting Resources Bag while crafting {label}s!", 33)
                    break
    
            backpackTools = CountTypeInContainer(tinkerToolItemID, bp)
            if backpackTools < 1:
                spareTool = API.FindType(tinkerToolItemID, tinkerToolBagSerial)
                if spareTool:
                    API.MoveItem(spareTool.Serial, bp, 1)
                    API.Pause(0.8)
                else:
                    API.SysMsg(f"Tinker ERROR: Out of Tinker Tools to craft {label}s!", 33)
                    break
    
            if not API.HasGump(tinkeringGumpID):
                tinkerTool = API.FindType(tinkerToolItemID, bp)
                if tinkerTool:
                    API.CancelTarget()
                    API.UseObject(tinkerTool.Serial)
                    API.WaitForGump(tinkeringGumpID, 3.0)
    
            if API.HasGump(tinkeringGumpID):
                API.ReplyGump(gump_button, tinkeringGumpID)
                API.Pause(1.5)
                wait_tries = 0
                while not API.StopRequested and not API.HasGump(tinkeringGumpID) and wait_tries < 20:
                    API.Pause(0.1)
                    wait_tries += 1
    
            if CountTypeInContainer(item_id, bp) > retain_in_backpack:
                if not MoveAllTypeFromBackpackToContainer(item_id, bp, target_bag_serial, label, keep_count=retain_in_backpack):
                    break
    
            currentCount = CountTypeInContainer(item_id, target_bag_serial)
            API.SysMsg(f"Tinker: {label} bag stock: {currentCount}/{target_count}", 65)
    
        if CountTypeInContainer(item_id, bp) > retain_in_backpack:
            MoveAllTypeFromBackpackToContainer(item_id, bp, target_bag_serial, label, keep_count=retain_in_backpack)
    
        if retain_in_backpack > 0:
            EnsureToolRetainedInBackpack(item_id, bp, target_bag_serial, label)
    
        if API.HasGump(tinkeringGumpID):
            API.CloseGump(tinkeringGumpID)

    def PullPlainIngotsToBackpack(bp, amount=50):
        """Opens the Crafting Resources Bag, locates plain iron ingots, and moves a stack to backpack."""
        API.UseObject(CRAFTING_RESOURCES_BAG)
        API.Pause(0.8)
        sourceIngots = FindPlainIngots(CRAFTING_RESOURCES_BAG)
        if not sourceIngots:
            return False
        pull_amt = min(amount, getattr(sourceIngots, "Amount", amount) or amount)
        API.MoveItem(sourceIngots.Serial, bp, pull_amt)
        API.Pause(0.8)
        return True

    def FindPlainIngots(container_serial):
        """Finds a stack of Plain Iron Ingots (0x1BF2, Hue 0x0000) inside container_serial."""
        if hasattr(API, "FindTypeAll"):
            items = API.FindTypeAll(ingotItemID, container_serial) or []
            for it in items:
                if GetItemHue(it) == ingotColor:
                    return it
        else:
            item = API.FindType(ingotItemID, container_serial)
            if item and GetItemHue(item) == ingotColor:
                return item
        return None

