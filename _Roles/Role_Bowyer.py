from _Roles.Role_Base import RoleBase
import _Utils.Utils as Utils

class Role_Bowyer(RoleBase):
    def __init__(self, api):
        super().__init__(api)
        self.name = "Bowyer"

    def on_start(self):
        print("[Bowyer] Starting operations...")

    def main_loop(self):
        # Logic to be extracted from Automation.py
        pass
