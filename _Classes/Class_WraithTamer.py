from _Classes.Class_Base import ClassBase
import _Functions.Functions as Functions

class Class_WraithTamer(ClassBase):
    def __init__(self, api):
        super().__init__(api)
        self.name = "WraithTamer"

    def on_start(self):
        print("[WraithTamer] Starting operations...")

    def main_loop(self):
        # Logic to be extracted from Automation.py
        pass
