import os
import re

from _Roles.Role_Base import RoleBase
from _Data.Data_Items import FACETS
import _Utils.Utils as Utils


class Role_RailWalker(RoleBase):
    """
    Rail Walker -- walks pre-saved waypoint "rails" for whatever facet the character is on.

    Waypoint data is stored in ONE .txt file per facet inside the _Rail/ folder:
        _Rail/rail_felucca.txt
        _Rail/rail_trammel.txt
        _Rail/rail_ilshenar.txt
        _Rail/rail_malas.txt
        _Rail/rail_tokuno.txt
        _Rail/rail_termur.txt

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

    A single facet file can hold MANY named rails. UO stores dungeons on the far side of
    the SAME map.mul as their surface world, so you cannot tell "Britain" from "Despise"
    by map id alone -- each route gets its own [Area] name instead.

    ACTIVATION: a rail only STARTS when your character walks into its BOX. This keeps
    the walker from pathfinding across the facet to some far-away waypoint. Once active,
    the rail is NOT dropped if you walk outside the box -- waypoints may sit just beyond
    it (e.g. the last WP past a gate). The rail ends when its final waypoint is reached.

    Movement reuses the shared Utils.RunToTile() helper, so it paths exactly like your
    Miner/Mage/Knight do (TazUO client pathfinder with built-in stuck recovery).
    """

    # --- tuning knobs ------------------------------------------------- #
    ARRIVE_RADIUS_EXACT = 0    # other facets: must stand on the exact WP tile
    ARRIVE_RADIUS_FELUCCA = 1  # Felucca only: 3x3 around the WP is fine (Chebyshev)
    WP_TIMEOUT_TICKS = 75      # ~15s; skip a waypoint we cannot reach after this long
    LOOP_RAIL = False      # True = restart the rail from WP#0 when it ends; False = stop

    def __init__(self, api):
        super().__init__(api)
        self.name = "RailWalker"

        # Waypoint data for the current facet: {area_name: [ {"X":..,"Y":..}, ... ]}
        self.facet_areas = {}
        self.facet_name = ""

        # The rail we are currently walking.
        self.active_area = ""
        self.active_waypoints = []
        self.wp_index = -1

        # Loop / state tracking.
        self.last_map = -1          # forces a load on the very first tick
        self._wp_wait = 0           # ticks spent waiting on the current waypoint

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
        # A facet change voids any in-progress rail.
        self.active_area = ""
        self.active_waypoints = []
        self.wp_index = -1
        self._wp_wait = 0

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
        """On-disk path for a facet's rail file; tries lowercase then the legacy capital name."""
        base = os.path.dirname(os.path.abspath(__file__))          # .../_Roles
        rail_dir = os.path.join(os.path.dirname(base), "_Rail")     # .../_Rail
        primary = f"rail_{facet_name.lower()}.txt"
        for name in (primary, f"Rail_{facet_name}.txt"):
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

        # Pick a rail to walk when we have no active one: only rails whose box contains us.
        if self.wp_index == -1 or not self.active_waypoints:
            area, wps, idx = self._find_rail_at_position()
            if idx != -1:
                self.active_area = area
                self.active_waypoints = wps
                self.wp_index = idx
                self._wp_wait = 0
                self.api.SysMsg(
                    f"Rail Walker: On [{self.facet_name}]. [{area}] "
                    f"(WP #{idx + 1}/{len(wps)})",
                    65
                )
            return

        # Reached the end of this rail.
        if self.wp_index >= len(self.active_waypoints):
            if self.LOOP_RAIL and self.active_area:
                self.api.SysMsg(f"Rail Walker: Looping [{self.active_area}] from start.", 48)
                self.wp_index = 0
                self._wp_wait = 0
            else:
                self.api.SysMsg(f"Rail Walker: Finished rail [{self.active_area}].", 48)
                self.active_area = ""
                self.active_waypoints = []
                self.wp_index = -1
            return

        target = self.active_waypoints[self.wp_index]
        tx, ty = int(target["X"]), int(target["Y"])
        tz = target.get("Z")          # None unless the waypoint line had a 3rd value
        px, py = self.api.Player.X, self.api.Player.Y

        # Arrived at this waypoint? Advance.
        # Felucca: a 3x3 around the WP is acceptable; every other facet requires
        # standing on the exact tile (radius 0).
        radius = self.ARRIVE_RADIUS_FELUCCA if self.facet_name == "Felucca" else self.ARRIVE_RADIUS_EXACT
        if Utils.Distance(px, py, tx, ty) <= radius:
            self.wp_index += 1
            self._wp_wait = 0
            return

        # Move toward it (RunToTile handles pathing + stuck recovery internally).
        # Non-Felucca: exact=True makes RunToTile walk onto the exact tile once it is
        # within 2 tiles, instead of trusting the client pathfinder's short stop.
        # tz is passed through only when the waypoint line gave an explicit Z floor.
        # Felucca: walk (guards aggro on running); everywhere else: run for speed.
        Utils.RunToTile(tx, ty, z=tz, exact=(self.facet_name != "Felucca"),
                        use_walk=(self.facet_name == "Felucca"))

        # Give up on an unreachable waypoint after a while and skip to the next.
        self._wp_wait += 1
        if self._wp_wait >= self.WP_TIMEOUT_TICKS:
            self.api.SysMsg(
                f"Rail Walker: Could not reach WP #{self.wp_index + 1} ({tx},{ty}); skipping.", 33
            )
            self.wp_index += 1
            self._wp_wait = 0

    def _find_rail_at_position(self):
        """Return (area, waypoint_list, nearest_index) for a rail whose BOX contains the
        player. If several boxes overlap here, take the one with the closest waypoint."""
        px, py = self.api.Player.X, self.api.Player.Y
        best_area, best_list, best_idx, best_dist = None, None, -1, float("inf")

        for area, data in self.facet_areas.items():
            box = data["box"]
            if box is None or not self._in_box(box, px, py):
                continue
            wps = data["wps"]
            for idx, wp in enumerate(wps):
                dist = Utils.Distance(px, py, int(wp["X"]), int(wp["Y"]))
                if dist < best_dist:
                    best_area, best_list, best_idx, best_dist = area, wps, idx, dist

        return best_area, best_list, best_idx
