from _Roles.Role_Miner import Role_Miner
from _Roles.Role_Blacksmith import Role_Blacksmith
from _Roles.Role_Mage import Role_Mage
from _Roles.Role_Knight import Role_Knight
from _Roles.Role_ArcherTamer import Role_ArcherTamer
from _Roles.Role_DiscordMage import Role_DiscordMage
from _Roles.Role_Cook import Role_Cook
from _Roles.Role_Bowyer import Role_Bowyer
from _Roles.Role_RailWalker import Role_RailWalker
from _Roles.Role_Lumberjack import Role_Lumberjack
from _Roles.Role_Tamer import Role_Tamer
from _Roles.Role_Miner import Role_Miner  # Placeholder for others

class RoleFactory:
    @staticmethod
    def get_role(role_name, api, utils):
        """
        Factory method to return the appropriate Role object.
        """
        roles = {
            "Archer Tamer": Role_ArcherTamer,
            "Tamer": Role_Tamer,
            "Knight": Role_Knight,
            "Mage": Role_Mage,
            "Discord Mage": Role_DiscordMage,
            "Miner": Role_Miner,
            "Lumberjack": Role_Lumberjack,
            "Blacksmith": Role_Blacksmith,
            "Bowyer": Role_Bowyer,
            # Wraith Tamer / Treasure Hunter are still unimplemented stubs.
            # Never alias a stub to Role_Miner: the bot would look alive while
            # mining. Unmapped names fail loudly in Automation.py instead.
            "Cook": Role_Cook,
            "RailWalker": Role_RailWalker
        }

        if role_name in roles:
            role_class = roles[role_name]
            return role_class(api)
        
        print(f"[Factory] Unknown role: {role_name}. Returning None.")
        return None
