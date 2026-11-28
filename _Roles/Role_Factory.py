from _Roles.Role_Miner import Role_Miner

class RoleFactory:
    @staticmethod
    def get_role(role_name, api, utils):
        """
        Factory method to return the appropriate Role object.
        """
        # Mapping roles to their classes. 
        # Most are placeholders (returning Role_Miner) until the specific logic is extracted.
        
        roles = {
            "Archer Tamer": Role_Miner,
            "Knight": Role_Miner,
            "Mage": Role_Miner,
            "Discord Mage": Role_Miner,
            "Wraith Tamer": Role_Miner,
            "Miner": Role_Miner,
            "Lumberjack": Role_Miner,
            "Blacksmith": Role_Miner,
            "Bowyer": Role_Miner,
            "Treasure Hunter": Role_Miner,
            "Cook": Role_Miner
        }

        if role_name in roles:
            role_class = roles[role_name]
            return role_class(api)
        
        print(f"[Factory] Unknown role: {role_name}. Returning None.")
        return None
