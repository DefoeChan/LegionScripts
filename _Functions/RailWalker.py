import os
import re

from _Classes.Class_Base import ClassBase
from _Data.Data_Items import FACETS
import _Functions.Functions as Functions


class RailWalker(ClassBase):
    """
    Rail Walker -- walks pre-saved waypoint "rails" for whatever facet the character is on.

    Waypoint data is stored in ONE .txt file per facet inside the _Rail/ folder:
        _Rail/Rail_Felucca.txt
        _Rail/Rail_Trammel.txt
        _Rail/Rail_Ilshenar.txt
        _Rail/Rail_Malas.txt
        _Rail/Rail_Tokuno.txt
        _Rail/Rail_Termur.txt

    FILE FORMAT (plain text, easy to edit by hand):
        # comment line
        [Area Name]      <- starts a new NAMED rail (a route walked in order)
        BOX: nwX,nwY seX,seY   <- the square that activates this rail:
                                  nwX,nwY = your NORTHWEST-most point (smallest x,y)
                                  seX,seY = your SOUTHEAST-most point (biggest x,y)
        X,Y or X,Y,Z     <- one waypoint per line (integers; negatives allowed).
                            Z is optional -- OMIT it for normal ground-level rails.
                            Only give a Z when the waypoint really sits on another
                            floor (e.g. 894,1093,26 = Bleu Castle's upper level).
        Home / Repeat / Unload   <- OPTIONAL: put one of these words on the LAST line
                            of a rail to say what to do when that rail finishes:
                              Home    recall home (Bleu Bases book -> Bleu Castle)
                              Repeat  restart this same rail from WP #1
                              Unload  unload loot at home, then recall to a dungeon
                                      farming spot (a "Hunting ..." runebook)
                            Omit it to keep the old behavior (stop / LOOP_RAIL).

    A single facet file can hold MANY named rails. UO stores dungeons on the far side of
    the SAME map.mul as their surface world, so you cannot tell "Britain" from "Despise"
    by map id alone -- each route gets its own [Area] name instead.

    ACTIVATION: a rail only STARTS when your character walks into its BOX, and it ALWAYS
    begins at the FIRST waypoint and is walked in order (1 -> 2 -> 3 ...), no matter where
    inside the box you are standing -- so put the BOX near WP #1 and the route runs forward
    from where you start. This keeps the walker from pathfinding across the facet to a
    far-away waypoint before it has begun. Once active, the rail is NOT dropped if you walk
    outside the box -- waypoints may sit just beyond it (e.g. the last WP past a gate). The
    rail ends when its final waypoint is reached. Combat pauses the walk; when no hostile
    mobs remain (unreachable ones are temp-ignored) the walker resumes toward the SAME
    waypoint it was heading for.

    Movement reuses the shared Functions.RunToTile() helper, so it paths exactly like your
    Miner/Mage/Knight do (TazUO client pathfinder with built-in stuck recovery).
    """

    # --- tuning knobs ------------------------------------------------- #
    ARRIVE_RADIUS_EXACT = 0    # other facets: must stand on the exact WP tile
    ARRIVE_RADIUS_FELUCCA = 1  # Felucca only: 3x3 around the WP is fine (Chebyshev)
    WP_TIMEOUT_TICKS = 75      # ~15s WITHOUT progress; skip a waypoint only when stuck this long
    RAIL_TELEPORT_JUMP_TILES = 100  # one-tick position jump beyond this = recall/gate teleport (drop stale rail)
    LOOP_RAIL = False      # True = restart the rail from WP#0 when it ends; False = stop

    def __init__(self, api, owner=None):
        super().__init__(api)
        self.name = "RailWalker"
        self.owner_role = owner   # parent role (e.g. Knight) - used for pet food selection at unload

        # Waypoint data for the current facet: {area_name: [ {"X":..,"Y":..}, ... ]}
        self.facet_areas = {}
        self.facet_name = ""

        # The rail we are currently walking.
        self.active_area = ""
        self.active_waypoints = []
        self.wp_index = -1
        self.active_after = None    # trailing keyword of the active rail (home/repeat/unload)

        # Loop / state tracking.
        self.last_map = -1          # forces a load on the very first tick
        # _wp_wait counts ticks WITHOUT progress toward the current waypoint (a truly
        # stuck path), NOT total time -- so a long leg to a far waypoint may keep walking.
        self._wp_wait = 0
        self._wp_target = None      # (tx, ty) we are currently walking to
        self._wp_last_dist = None   # distance to that target last tick (progress check)
        self.deploy_rune_index = 0  # use-count for the rotating "Hunting ..." deploy spot (Unload action)
        self._last_seen_pos = None  # player (X,Y) last tick -- teleport / area-change detection

    # ------------------------------------------------------------------ #
    #  Lifecycle
    # ------------------------------------------------------------------ #
    def on_start(self):
        print("[RailWalker] Starting rail walker...")
        self.api.SysMsg("Rail Walker: ON. Waiting for facet...", 65)

    def main_loop(self):
        if not self.api.Player:
            return

        current_map = self.api.GetMap()

        # (Re)load waypoint data whenever the character changes facet.
        if current_map != self.last_map:
            self._on_facet_change(current_map)
            self.last_map = current_map

        self.HandleRailWalking()

    def _on_facet_change(self, map_val):
        self.facet_name = FACETS.get(map_val, "unknown")
        self._last_seen_pos = None   # new facet -> restart position tracking (coords not comparable across facets)
        # A facet change voids any in-progress rail.
        self.active_area = ""
        self.active_waypoints = []
        self.wp_index = -1
        self._wp_wait = 0
        self._wp_target = None
        self._wp_last_dist = None
        self.active_after = None

        if self.facet_name == "unknown":
            self.api.SysMsg("Rail Walker: Unknown facet, standing by.", 33)
            self.facet_areas = {}
            return

        # No journal message here on purpose: we only announce a rail when the
        # character actually walks into one of its boxes (see HandleRailWalking).
        self.facet_areas = self.LoadFacetWaypoints(self.facet_name)

    # ------------------------------------------------------------------ #
    #  Data loading / parsing
    # ------------------------------------------------------------------ #
    def _rail_file_path(self, facet_name):
        """On-disk path for a facet's rail file; tries capital Rail_ first, lowercase fallback."""
        base = os.path.dirname(os.path.abspath(__file__))          # .../_Classes
        rail_dir = os.path.join(os.path.dirname(base), "_Rail")     # .../_Rail
        primary = f"Rail_{facet_name}.txt"
        for name in (primary, f"rail_{facet_name.lower()}.txt"):
            path = os.path.join(rail_dir, name)
            if os.path.exists(path):
                return path
        return os.path.join(rail_dir, primary)

    def LoadFacetWaypoints(self, facet_name):
        """Parse the facet's rail file into {area: [ {"X":..,"Y":..}, ... ]}."""
        areas = {}
        path = self._rail_file_path(facet_name)

        if not os.path.exists(path):
            self.api.SysMsg(f"Rail Walker: No rail file for [{facet_name}] -> {path}", 33)
            return areas

        # areas[area] = {"box": (nwX, nwY, seX, seY) or None, "wps": [ {"X":..,"Y":..}, ... ]}
        areas = {}
        try:
            with open(path, "r", encoding="utf-8") as f:
                for raw in f:
                    line = raw.strip()
                    if not line or line.startswith("#"):
                        continue
                    if line.startswith("[") and line.endswith("]"):
                        current_area = line[1:-1].strip()
                        areas.setdefault(current_area, {"box": None, "wps": []})
                        continue
                    if current_area is None:
                        continue  # stray lines before any [Area] header -> ignore
                    if line.upper().startswith("BOX:"):
                        box = self._parse_box(line[4:])
                        if box is not None:
                            areas[current_area]["box"] = box
                        else:
                            self.api.SysMsg(f"Rail Walker: Bad BOX line in [{current_area}]: {line}", 33)
                        continue
                    after_kw = self._parse_after(line)
                    if after_kw is not None:
                        areas[current_area]["after"] = after_kw
                        continue
                    x, y, z = self._parse_waypoint(line)
                    if x is not None:
                        wp = {"X": x, "Y": y}
                        if z is not None:
                            wp["Z"] = z
                        areas[current_area]["wps"].append(wp)
        except Exception as e:
            self.api.SysMsg(f"Rail Walker: Error reading {path}: {e}", 33)

        # Drop rails with no waypoints; warn about rails without a box.
        result = {}
        for name, data in areas.items():
            if not data["wps"]:
                continue
            if data["box"] is None:
                self.api.SysMsg(f"Rail Walker: [{name}] has no BOX line -- it will never activate.", 33)
            result[name] = data
        return result

    @staticmethod
    def _parse_waypoint(line):
        """Parse 'X,Y' or 'X,Y,Z' (also accepts ';' and an inline '# comment').

        Returns (x, y, z) -- z is None when the line has no third value.
        Returns (None, None, None) on bad input.
        """
        line = line.split("#", 1)[0].strip()
        parts = [p.strip() for p in line.replace(";", ",").split(",")]
        if len(parts) < 2:
            return None, None, None
        try:
            x, y = int(float(parts[0])), int(float(parts[1]))
            z = int(float(parts[2])) if len(parts) > 2 else None
            return x, y, z
        except ValueError:
            return None, None, None

    @staticmethod
    def _parse_after(line):
        """Parse an optional trailing keyword line: Home / Repeat / Unload.

        Accepts a bare word or 'AFTER: <word>', case-insensitive. Returns the
        normalised keyword ('home'/'repeat'/'unload'), or None if the line is not
        one of them (so numeric waypoint lines fall through untouched).
        """
        text = line.split("#", 1)[0].strip()
        if text.upper().startswith("AFTER:"):
            text = text[6:].strip()
        key = text.lower()
        if key in ("home", "recall_home", "recall"):
            return "home"
        if key in ("repeat", "loop"):
            return "repeat"
        if key in ("unload", "deploy"):
            return "unload"
        return None

    @staticmethod
    def _parse_box(text):
        """Parse 'nwX,nwY seX,seY' -> (min_x, min_y, max_x, max_y) or None.

        Corners may be given in any order; we normalise so index 0/1 are always the
        smallest (NW-most) and 2/3 the biggest (SE-most).
        """
        text = text.split("#", 1)[0].strip()
        parts = [p.strip() for p in re.split(r"[;,]", text.replace(" ", ",")) if p]
        try:
            nums = [int(float(p)) for p in parts]
        except ValueError:
            return None
        if len(nums) != 4:
            return None
        x1, y1, x2, y2 = nums
        return (min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2))

    @staticmethod
    def _in_box(box, px, py):
        """True if (px, py) is inside the box (inclusive)."""
        nw_x, nw_y, se_x, se_y = box
        return nw_x <= px <= se_x and nw_y <= py <= se_y

    # ------------------------------------------------------------------ #
    #  Rail selection + walking
    # ------------------------------------------------------------------ #
    def HandleRailWalking(self):
        if not self.facet_areas:
            return

        px, py = self.api.Player.X, self.api.Player.Y

        # NOTE: an active rail is NOT dropped when you walk outside its box -- the box
        # only decides where a rail STARTS. Waypoints may lie just outside it (e.g. the
        # final WP past a gate/bridge); we keep walking until the last WP is reached.

        # --- Adapt to area changes (recall / gate / walking into another rail) ---
        # A rail is normally kept while you walk just outside its box (a waypoint may sit
        # past a gate). But if the character is MOVED to a different area (recalled/gated)
        # or walks into another rail's box, the stale rail must be dropped so the walker
        # adapts to the new area's waypoints instead of pathfinding back across the facet.
        if self.wp_index != -1 and self.active_area:
            # (a) Teleport: position jumped an implausible distance within a single tick.
            if self._last_seen_pos is not None:
                jump = Functions.Distance(px, py, self._last_seen_pos[0], self._last_seen_pos[1])
                if jump > self.RAIL_TELEPORT_JUMP_TILES:
                    self.api.SysMsg(
                        f"Rail Walker: Jumped ~{jump} tiles (recall/gate); "
                        f"dropping stale rail [{self.active_area}].",
                        48
                    )
                    self._clear_active_rail()
            # (b) Now standing inside a DIFFERENT rail's box -> switch to that rail.
            if self.wp_index != -1:
                area, wps = self._find_rail_at_position()
                if wps and area != self.active_area:
                    self.api.SysMsg(
                        f"Rail Walker: Now in [{area}] -- switching from [{self.active_area}].",
                        65
                    )
                    self._clear_active_rail()

        self._last_seen_pos = (px, py)

        # Pick a rail to walk when we have no active one: only rails whose box contains us.
        # A rail ALWAYS starts at its FIRST waypoint and is walked in order (1 -> 2 -> 3 ...),
        # regardless of where inside the box we happen to be standing.
        if self.wp_index == -1 or not self.active_waypoints:
            area, wps = self._find_rail_at_position()
            if wps:
                self.active_area = area
                self.active_waypoints = wps
                self.wp_index = 0          # always start from the first waypoint
                self._wp_wait = 0
                self._wp_target = None
                self._wp_last_dist = None
                self.active_after = self.facet_areas.get(area, {}).get("after")
                self.api.SysMsg(
                    f"Rail Walker: On [{self.facet_name}]. [{area}] "
                    f"(WP #1/{len(wps)})",
                    65
                )
            return

        # Reached the end of this rail -- do whatever its trailing keyword says.
        if self.wp_index >= len(self.active_waypoints):
            self._handle_rail_finished()
            return

        target = self.active_waypoints[self.wp_index]
        tx, ty = int(target["X"]), int(target["Y"])
        tz = target.get("Z")          # None unless the waypoint line had a 3rd value
        px, py = self.api.Player.X, self.api.Player.Y

        # Arrived at this waypoint? Advance.
        # Felucca: a 3x3 around the WP is acceptable; every other facet requires
        # standing on the exact tile (radius 0).
        radius = self.ARRIVE_RADIUS_FELUCCA if self.facet_name == "Felucca" else self.ARRIVE_RADIUS_EXACT
        if Functions.Distance(px, py, tx, ty) <= radius:
            self.wp_index += 1
            self._wp_wait = 0
            return

        # Move toward it (RunToTile handles pathing + stuck recovery internally).
        # Non-Felucca: exact=True makes RunToTile walk onto the exact tile once it is
        # within 2 tiles, instead of trusting the client pathfinder's short stop.
        # tz is passed through only when the waypoint line gave an explicit Z floor.
        # Felucca: walk (guards aggro on running); everywhere else: run for speed.
        Functions.RunToTile(tx, ty, z=tz, exact=(self.facet_name != "Felucca"),
                        use_walk=(self.facet_name == "Felucca"))

        # Give up ONLY when we are genuinely stuck, never on a fixed wall-clock timer.
        # We keep the SAME target across combat interruptions -- the Knight only calls us
        # once no hostile mobs remain (unreachable ones are temp-ignored), so a fight just
        # pauses the walk and we resume toward this same waypoint afterwards:
        #   new target  -> fresh baseline | closer  -> progress, reset
        #   farther     -> combat detour, re-baseline (do NOT count as stuck)
        #   flat dist   -> no movement this tick -> count toward "stuck"
        cur_dist = Functions.Distance(px, py, tx, ty)
        if self._wp_target != (tx, ty):
            self._wp_target = (tx, ty)
            self._wp_last_dist = cur_dist
            self._wp_wait = 0
        elif cur_dist < self._wp_last_dist:
            self._wp_last_dist = cur_dist
            self._wp_wait = 0          # moving closer -> not stuck
        elif cur_dist > self._wp_last_dist:
            self._wp_last_dist = cur_dist
            self._wp_wait = 0          # pushed back by combat -> re-baseline, keep target
        else:
            self._wp_wait += 1         # flat distance == no progress this tick

        if self._wp_wait >= self.WP_TIMEOUT_TICKS:
            # Stuck: fall back to the LAST COMPLETED waypoint (the one we actually
            # reached) and retry the blocked leg from there -- instead of skipping
            # the unreachable waypoint and walking on. On the rail's FIRST waypoint
            # there is nothing completed to fall back to, so just retry in place.
            if self.wp_index > 0:
                self.api.SysMsg(
                    f"Rail Walker: Stuck at WP #{self.wp_index + 1} ({tx},{ty}); "
                    f"falling back to last completed WP #{self.wp_index}.", 33
                )
                self.wp_index -= 1
            else:
                self.api.SysMsg(
                    f"Rail Walker: Stuck at WP #1 ({tx},{ty}); retrying.", 33
                )
            self._wp_wait = 0
            self._wp_target = None
            self._wp_last_dist = None

    # ------------------------------------------------------------------ #
    #  Post-rail actions (the trailing Home / Repeat / Unload keyword)
    # ------------------------------------------------------------------ #
    def _handle_rail_finished(self):
        """Decide what to do once the active rail's last waypoint is reached,
        based on the keyword written at the end of that rail in its file."""
        action = (self.active_after or "").lower()

        if action == "repeat":
            # Restart this same rail from the first waypoint.
            self.api.SysMsg(f"Rail Walker: [{self.active_area}] -> REPEAT from WP #1.", 48)
            self.wp_index = 0
            self._wp_wait = 0
            return

        if action == "home":
            self.api.SysMsg(f"Rail Walker: [{self.active_area}] finished -> recalling HOME (Bleu Castle).", 65)
            self._clear_active_rail()
            self._recall_home()
            return

        if action == "unload":
            self.api.SysMsg(f"Rail Walker: [{self.active_area}] finished -> UNLOAD + deploy to a dungeon farming spot.", 65)
            self._clear_active_rail()
            self._unload_and_deploy()
            return

        # No keyword: legacy behavior (loop if LOOP_RAIL, else stop).
        if self.LOOP_RAIL and self.active_area:
            self.api.SysMsg(f"Rail Walker: Looping [{self.active_area}] from start.", 48)
            self.wp_index = 0
            self._wp_wait = 0
        else:
            self.api.SysMsg(f"Rail Walker: Finished rail [{self.active_area}].", 48)
            self._clear_active_rail()

    def _clear_active_rail(self):
        """Drop the active rail so the walker stands by until a new box is entered."""
        self.active_area = ""
        self.active_waypoints = []
        self.wp_index = -1
        self._wp_wait = 0
        self._wp_target = None
        self._wp_last_dist = None
        self.active_after = None

    def _recall_home(self):
        """Recall home (Bleu book) and walk to the Bleu Castle drop-off."""
        if Functions.RecallHomeUsingBook():
            Functions.PathfindToHomeCoord(timeout_sec=25.0)
            self.api.SysMsg("Rail Walker: At home (Bleu Castle). Standing by.", 65)

    def _unload_and_deploy(self):
        """Recall home, unload combat loot, then recall to a dungeon farming spot."""
        bp = Functions.GetBackpack()
        if not Functions.AtHomeUnloadSpot():
            if not Functions.RecallHomeUsingBook():
                self.api.SysMsg("Rail Walker: UNLOAD could not recall home; will retry on the next rail.", 33)
                return
            Functions.PathfindToHomeCoord(timeout_sec=25.0)
        if not Functions.AtHomeUnloadSpot():
            self.api.SysMsg("Rail Walker: NOT on the exact home unload spot - nothing unloaded; will retry next rail.", 33)
            return

        # Unload combat loot (gold + rare gems).
        if Functions.GetTotalGoldCountInBackpack(bp) > 0:
            Functions.UnloadGoldFromBackpack(bp, Functions.GoldBag, max_passes=4)
        if Functions.GetTotalRareGemCountInBackpack(bp) > 0:
            Functions.UnloadGemsFromBackpack(bp, Functions.CraftingResourcesBag, max_passes=3)
        Functions.UnloadAutoLoot(bp)                        # AutoLoot.json Default list -> ears/scales/maps/gear/ammo bags

        # Cut every hide looted from mobs, then offload all cut leather (0x1081) to the secured Leather Bag at home.
        Functions.CutHidesToLeather(max_cuts=200, store=False)   # cut all hides; leave leather in pack
        Functions.OffloadLeatherToBag(bp)                        # move all 0x1081 into CraftingResourcesBag (secured bag at home)
        Functions.OffloadFoodToFridge(bp)                        # meat & apples -> Fridge (secured container at home)

        # Feed the pet NOW, while still at home: this whole unload runs synchronously inside
        # main_loop, so the orchestrator's per-tick feed check only runs again AFTER we've
        # recalled away. The fridge is reachable in this window and nowhere else.
        Functions.FeedPetIfNeeded(getattr(self, "owner_role", None) or self, at_home=True)

        # Deploy to a dungeon farming spot via the "Hunting ..." runebooks.
        huntingBooks = Functions.GetHuntingRunebooks() if Functions.ENABLE_HUNTING_RUNEBOOK_RECALL else []
        if huntingBooks:
            # use-count based rotation; HuntingSpotForUse scans the books for marked
            # runes (all 1-16) and never uses unmarked ones
            spot = Functions.HuntingSpotForUse(self.deploy_rune_index, huntingBooks)
            self.deploy_rune_index += 1
            self.api.SysMsg(f"Rail Walker: Deploying to dungeon farming spot #{spot}.", 65)
            Functions.RecallToHuntingSpot(self, spot, requiredMana=20)
        else:
            self.api.SysMsg(
                "Rail Walker: Unloaded at home. Deploy recall not active "
                "(set ENABLE_HUNTING_RUNEBOOK_RECALL=True and carry a 'Hunting ...' book).", 48
            )

    def _find_rail_at_position(self):
        """Return (area, waypoint_list) for a rail whose BOX contains the player.

        The nearest-waypoint distance is used ONLY to break ties when several boxes overlap
        here; the chosen rail ALWAYS starts at its first waypoint (see HandleRailWalking),
        not at the closest one."""
        px, py = self.api.Player.X, self.api.Player.Y
        best_area, best_list, best_dist = None, None, float("inf")

        for area, data in self.facet_areas.items():
            box = data["box"]
            if box is None or not self._in_box(box, px, py):
                continue
            wps = data["wps"]
            closest = min(Functions.Distance(px, py, int(wp["X"]), int(wp["Y"])) for wp in wps)
            if closest < best_dist:
                best_area, best_list, best_dist = area, wps, closest

        return best_area, best_list
