from _Classes.Class_Miner import Class_Miner
from _Classes.Class_Blacksmith import Class_Blacksmith
from _Classes.Class_Mage import Class_Mage
from _Classes.Class_Knight import Class_Knight
from _Classes.Class_ArcherTamer import Class_ArcherTamer
from _Classes.Class_DiscordMage import Class_DiscordMage
from _Classes.Class_Cook import Class_Cook
from _Classes.Class_Bowyer import Class_Bowyer
from _Functions.RailWalker import RailWalker
from _Classes.Class_Lumberjack import Class_Lumberjack
from _Classes.Class_Tamer import Class_Tamer
from _Classes.Class_Miner import Class_Miner  # Placeholder for others

class ClassFactory:
    @staticmethod
    def get_role(role_name, api, utils):
        """
        Factory method to return the appropriate Role object.
        """
        roles = {
            "Archer Tamer": Class_ArcherTamer,
            "Tamer": Class_Tamer,
            "Knight": Class_Knight,
            "Mage": Class_Mage,
            "Discord Mage": Class_DiscordMage,
            "Miner": Class_Miner,
            "Lumberjack": Class_Lumberjack,
            "Blacksmith": Class_Blacksmith,
            "Bowyer": Class_Bowyer,
            # Wraith Tamer / Treasure Hunter are still unimplemented stubs.
            # Never alias a stub to Class_Miner: the bot would look alive while
            # mining. Unmapped names fail loudly in Automation.py instead.
            "Cook": Class_Cook,
            "RailWalker": RailWalker
        }

        if role_name in roles:
            role_class = roles[role_name]
            return role_class(api)
        
        print(f"[Factory] Unknown role: {role_name}. Returning None.")
        return None
