import os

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
        # a line starting with # is a comment
        [Area Name]      <- starts a new NAMED rail (a route walked in order)
        X,Y              <- one waypoint per line (integers; negatives allowed)
        X,Y

    A single facet file can hold MANY named rails. UO stores dungeons on the far side of
    the SAME map.mul as their surface world, so you cannot tell "Britain" from "Despise"
    by map id alone -- each route gets its own [Area] name instead. When the character is
    within DETECT_RANGE of a waypoint we pick the rail whose waypoints are nearest and walk
    them in order.

    Movement reuses the shared Utils.RunToTile() helper, so it paths exactly like your
    Miner/Mage/Knight do (TazUO client pathfinder with built-in stuck recovery).
    """

    # --- tuning knobs ------------------------------------------------- #
    DETECT_RANGE = 500     # tiles; only grab a rail if a waypoint is this close
    ARRIVE_RADIUS = 2      # tiles (Chebyshev); within this of a WP counts as arrived
    WP_TIMEOUT_TICKS = 75  # ~15s; skip a waypoint we cannot reach after this long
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

        self.facet_areas = self.LoadFacetWaypoints(self.facet_name)
        names = ", ".join(self.facet_areas.keys()) if self.facet_areas else "(none)"
        self.api.SysMsg(
            f"Rail Walker: On [{self.facet_name}]. {len(self.facet_areas)} rail(s): {names}", 65
        )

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

        current_area = None
        try:
            with open(path, "r", encoding="utf-8") as f:
                for raw in f:
                    line = raw.strip()
                    if not line or line.startswith("#"):
                        continue
                    if line.startswith("[") and line.endswith("]"):
                        current_area = line[1:-1].strip()
                        areas.setdefault(current_area, [])
                        continue
                    if current_area is None:
                        continue  # stray waypoints before any [Area] header -> ignore
                    x, y = self._parse_waypoint(line)
                    if x is not None:
                        areas[current_area].append({"X": x, "Y": y})
        except Exception as e:
            self.api.SysMsg(f"Rail Walker: Error reading {path}: {e}", 33)

        return {k: v for k, v in areas.items() if v}   # drop empty rails

    @staticmethod
    def _parse_waypoint(line):
        """Parse 'X,Y' (also accepts ';' and an inline '# comment') -> (x, y) or (None, None)."""
        line = line.split("#", 1)[0].strip()
        parts = [p.strip() for p in line.replace(";", ",").split(",")]
        if len(parts) < 2:
            return None, None
        try:
            return int(float(parts[0])), int(float(parts[1]))
        except ValueError:
            return None, None

    # ------------------------------------------------------------------ #
    #  Rail selection + walking
    # ------------------------------------------------------------------ #
    def HandleRailWalking(self):
        if not self.facet_areas:
            return

        # Pick a rail to walk when we have no active one.
        if self.wp_index == -1 or not self.active_waypoints:
            area, wps, idx = self._find_nearest_rail(self.DETECT_RANGE)
            if idx != -1:
                self.active_area = area
                self.active_waypoints = wps
                self.wp_index = idx
                self._wp_wait = 0
                self.api.SysMsg(f"Rail Walker: Walking [{area}] from WP #{idx + 1}/{len(wps)}", 65)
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
        px, py = self.api.Player.X, self.api.Player.Y

        # Arrived at this waypoint? Advance.
        if Utils.Distance(px, py, tx, ty) <= self.ARRIVE_RADIUS:
            self.wp_index += 1
            self._wp_wait = 0
            return

        # Move toward it (RunToTile handles pathing + stuck recovery internally).
        Utils.RunToTile(tx, ty)

        # Give up on an unreachable waypoint after a while and skip to the next.
        self._wp_wait += 1
        if self._wp_wait >= self.WP_TIMEOUT_TICKS:
            self.api.SysMsg(
                f"Rail Walker: Could not reach WP #{self.wp_index + 1} ({tx},{ty}); skipping.", 33
            )
            self.wp_index += 1
            self._wp_wait = 0

    def _find_nearest_rail(self, max_range):
        """Return (area, waypoint_list, nearest_index) for the closest rail within max_range."""
        px, py = self.api.Player.X, self.api.Player.Y
        best_area, best_list, best_idx, best_dist = None, None, -1, max_range + 1

        for area, wps in self.facet_areas.items():
            for idx, wp in enumerate(wps):
                dist = Utils.Distance(px, py, int(wp["X"]), int(wp["Y"]))
                if dist <= max_range and dist < best_dist:
                    best_area, best_list, best_idx, best_dist = area, wps, idx, dist

        return best_area, best_list, best_idx
