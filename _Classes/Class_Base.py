class ClassBase:
    def __init__(self, api):
        self.api = api
        self.name = "Base"

    def on_start(self):
        """Called when the role starts."""
        pass

    def main_loop(self):
        """The main execution loop for the role."""
        pass
