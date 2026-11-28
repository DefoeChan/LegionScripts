from _Roles.Role_Base import RoleBase
import _Utils.Utils as Utils

class Role_TreasureHunter(RoleBase):
    def __init__(self, api):
        super().__init__(api)
        self.name = "TreasureHunter"

    def on_start(self):
        print("[TreasureHunter] Starting operations...")

    def main_loop(self):
        # Logic to be extracted from Automation.py
        pass
