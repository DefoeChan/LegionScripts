from _Roles.Role_Base import RoleBase
import _Utils.Utils as Utils

class Role_Lumberjack(RoleBase):
    def __init__(self, api):
        super().__init__(api)
        self.name = "Lumberjack"

    def on_start(self):
        print("[Lumberjack] Starting operations...")

    def main_loop(self):
        # Logic to be extracted from Automation.py
        pass
