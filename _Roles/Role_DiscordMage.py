from _Roles.Role_Mage import Role_Mage


class Role_DiscordMage(Role_Mage):
    """
    Discord Mage = full Mage behavior (kiting combat + rail walking) with the
    Discordance / Peacemaking debuff step enabled before the spell rotation.
    """

    is_discord_mage = True

    def __init__(self, api):
        super().__init__(api)
        self.name = "DiscordMage"

    def on_start(self):
        print("[DiscordMage] Starting operations...")
        self.api.SysMsg("Discord Mage: Kiting Combat + Rail Walking active.", 33)
