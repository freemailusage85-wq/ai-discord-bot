"""
AI Discord Bot - Main entry point.
Loads all cogs and starts the bot.
"""

import logging
import sys

import discord
from discord.ext import commands

from src.config import config
from src.database import init_db

# ── Logging Setup ──
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("discord_bot")


class AIBot(commands.Bot):
    """Custom bot class with startup logic."""

    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True
        intents.members = True
        intents.voice_states = True

        super().__init__(
            command_prefix=commands.when_mentioned_or(config.prefix),
            intents=intents,
            description="AI Discord Bot - Chat, Moderation, Music, Economy & More!",
        )

    async def setup_hook(self):
        """Load all cogs and sync commands."""
        # Load all cogs
        cogs = [
            "src.ai_chat",
            "src.moderation",
            "src.music",
            "src.economy",
            "src.admin",
            "src.custom_commands",
            "src.welcome",
        ]
        for cog in cogs:
            try:
                await self.load_extension(cog)
                logger.info(f"Loaded cog: {cog}")
            except Exception as e:
                logger.error(f"Failed to load cog {cog}: {e}")

        # Sync slash commands
        await self.tree.sync()
        logger.info("Slash commands synced")

    async def on_ready(self):
        logger.info(f"Logged in as {self.user} (ID: {self.user.id})")
        logger.info(f"Invite URL: https://discord.com/oauth2/authorize?client_id={self.user.id}&scope=bot+applications.commands&permissions=8")
        await self.change_presence(
            activity=discord.Activity(
                type=discord.ActivityType.watching,
                name=f"/help | {len(self.guilds)} servers",
            )
        )


def main():
    """Entry point."""
    # Validate token
    token = config.discord_token
    if not token:
        logger.error(
            "No Discord token found! "
            "Set DISCORD_TOKEN in your .env file or config.json"
        )
        sys.exit(1)

    # Initialize database
    init_db()
    logger.info("Database initialized")

    # Start bot
    bot = AIBot()
    bot.run(token, log_handler=None)


if __name__ == "__main__":
    main()
