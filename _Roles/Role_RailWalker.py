from _Roles.Role_Base import RoleBase
import _Utils.Utils as Utils
import _Data.Data_Minable as Data_Minable
import API
import os

FACETS = {0: "felucca", 1: "trammel", 2: "ilshenar", 3: "malas", 4: "tokuno", 5: "termur"}

class Role_RailWalker(RoleBase):
    def __init__(self, api):
        super().__init__(api)
        self.name = "RailWalker"
        # State Variables
        self.mining_state = "STATE_IDLE"
        self.saved_mining_spot = None
        self.current_mining_rune_index = 1
        self.current_mining_spot_label = ""
        self.no_ore_tile_cache = set()
        self.non_mineable_tile_cache = set()
        self.target_failover_cache = set()
        
        # Rail Walking State
        self.allFacetAreas = {}
        self.activeWaypoints = []
        self.activeAreaName = ""
        self.currentWaypointIndex = -1
        self.WAYPOINT_DETECT_RANGE = 500
        self.stuckPosCounter = 0
        self.last_map = -1

    def on_start(self):
        print("[RailWalker] Starting operations...")

    def _GetRobustMap(self):
        try:
            m = self.api.GetMap()
            if m == 0:
                p_map = getattr(self.api.Player, "Map", 0)
                if p_map != 0: return p_map
                p_facet = getattr(self.api.Player, "Facet", 0)
                if p_facet != 0: return p_facet
            return m
        except:
            try:
                return self.api.GetMap()
            except:
                return 0

    def main_loop(self):
        current_map = self._GetRobustMap()
        if current_map != self.last_map:
            self.api.SysMsg(f"Rail Walker: Map change detected ({self.last_map} -> {current_map}). Reloading waypoints...", 65)
            self.LoadFacetWaypoints()
            self.last_map = current_map
        
        self.HandleRailWalking()

    def HandleRailWalking(self):
    
        if not self.allFacetAreas:
            return False
    
        if self.currentWaypointIndex == -1 or not self.activeWaypoints:
            matchedArea, matchedList, matchedIdx = self.FindNearbyAreaAndWaypoint(max_range=self.WAYPOINT_DETECT_RANGE)
            if matchedIdx != -1:
                self.activeAreaName = matchedArea
                self.activeWaypoints = matchedList
                self.currentWaypointIndex = matchedIdx
                self.api.SysMsg(f"Rail Walker: Triggered '{self.activeAreaName}' at WP #{self.currentWaypointIndex + 1}/{len(self.activeWaypoints)}!", 65)
            else:
                return False
    
        if self.currentWaypointIndex >= len(self.activeWaypoints):
            self.activeWaypoints = []
            self.activeAreaName = ""
            self.currentWaypointIndex = -1
            return False
    
        targetWp = self.activeWaypoints[self.currentWaypointIndex]
        isLast = (self.currentWaypointIndex == len(self.activeWaypoints) - 1)
        isHome = self.IsHomeArea(self.activeAreaName)
    
        if self.HasArrivedAtWaypoint(targetWp['X'], targetWp['Y'], isLastWaypoint=isLast, isHomeRoute=isHome):
            self.currentWaypointIndex += 1
            if self.currentWaypointIndex >= len(self.activeWaypoints):
                self.activeWaypoints = []
                self.activeAreaName = ""
                self.currentWaypointIndex = -1
                return False
            return True
    
        self.api.RunToTile(targetWp['X'], targetWp['Y'])
        return True
    

    def LoadFacetWaypoints(self):
        map_val = self._GetRobustMap()
        facet_name = FACETS.get(map_val, "unknown")
    
        if facet_name == "unknown":
            self.api.SysMsg("Rail Walker: Unknown facet detected. Rail walking standby.", 33)
            return
    
        filename = f"Rail_{facet_name}.txt"
        candidate_paths = [
            os.path.join("_Rail", filename),
            os.path.join("LegionScripts", "_Rail", filename),
            os.path.join(os.path.dirname(os.path.abspath(__file__)), "_Rail", filename)
        ]
    
        resolved_path = None
        for p in candidate_paths:
            if os.path.exists(p):
                resolved_path = p
                break
    
        if resolved_path:
            try:
                new_areas = {}
                current_area = None
                with open(resolved_path, 'r') as f:
                    for line in f:
                        line = line.strip()
                        if not line: continue
                        if line.startswith('[') and line.endswith(']'):
                            current_area = line[1:-1]
                            new_areas[current_area] = []
                        elif current_area:
                            num_str = line
                            if len(num_str) >= 6:
                                x = int(num_str[:5])
                                y = int(num_str[5:])
                                new_areas[current_area].append({'X': x, 'Y': y})
                
                if new_areas:
                    self.allFacetAreas = new_areas
                    self.activeWaypoints = []
                    self.activeAreaName = ""
                    self.currentWaypointIndex = -1
                    area_names = ", ".join(list(self.allFacetAreas.keys()))
                    self.api.SysMsg(f"Rail Walker: Loaded {len(self.allFacetAreas)} area sets [{area_names}] from {resolved_path}.", 65)
            except Exception as e:
                self.api.SysMsg(f"Rail Walker Error loading {resolved_path}: {str(e)}", 33)
        else:
            self.api.SysMsg(f"Rail Walker: File {filename} not found. Rail walking standby.", 33)

    def FindNearbyAreaAndWaypoint(self, max_range=None, preferred_keyword=None):
        if max_range is None:
            max_range = self.WAYPOINT_DETECT_RANGE
        best_area = None
        best_list = None
        best_idx = -1
        best_dist = max_range + 1
    
        for area_name, wp_list in self.allFacetAreas.items():
            if not wp_list:
                continue
            if preferred_keyword and preferred_keyword.lower() not in area_name.lower():
                continue
            for idx, wp in enumerate(wp_list):
                dist = self.api.Distance(self.api.Player.X, self.api.Player.Y, wp['X'], wp['Y'])
                if dist <= max_range and dist < best_dist:
                    best_dist = dist
                    best_area = area_name
                    best_list = wp_list
                    best_idx = idx
    
        return best_area, best_list, best_idx

    def IsHomeArea(self, areaName):
        return "bleu" in areaName.lower()

    def HasArrivedAtWaypoint(self, targetX, targetY, isLastWaypoint, isHomeRoute):
        distX = abs(self.api.Player.X - targetX)
        distY = abs(self.api.Player.Y - targetY)
    
        if distX == 0 and distY == 0:
            return True
    
        if isHomeRoute and not isLastWaypoint and distX <= 1 and distY <= 1:
            return True
    
        map_val = self._GetRobustMap()
        if map_val == 0 and distX <= 1 and distY <= 1:
            if self.stuckPosCounter >= 2:
                self.api.SysMsg("Rail Walker (Felucca): Waypoint tile occupied! Proceeding from 3x3 position.", 48)
                return True
    
        return False

