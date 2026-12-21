from _Classes.Class_Base import ClassBase
import _Functions.Functions as Functions

class Class_Bowyer(ClassBase):
    def __init__(self, api):
        super().__init__(api)
        self.name = "Bowyer"

    def on_start(self):
        print("[Bowyer] Starting operations...")

    def main_loop(self):
        # Logic to be extracted from Automation.py
        pass
