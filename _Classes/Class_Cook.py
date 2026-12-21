from _Classes.Class_Base import ClassBase
import _Functions.Functions as Functions

class Class_Cook(ClassBase):
    def __init__(self, api):
        super().__init__(api)
        self.name = "Cook"

    def on_start(self):
        print("[Cook] Starting operations...")

    def main_loop(self):
        # Logic to be extracted from Automation.py
        pass
