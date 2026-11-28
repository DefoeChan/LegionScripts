from _Roles.Role_Base import RoleBase
import _Utils.Utils as Utils

class Role_WraithTamer(RoleBase):
    def __init__(self, api):
        super().__init__(api)
        self.name = "WraithTamer"

    def on_start(self):
        print("[WraithTamer] Starting operations...")

    def main_loop(self):
        # Logic to be extracted from Automation.py
        pass
