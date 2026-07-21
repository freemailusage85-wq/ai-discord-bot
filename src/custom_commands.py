"""
Custom Commands cog - Server admins can create their own response commands.
"""

import logging

import discord
from discord import app_commands
from discord.ext import commands

from src import database as db

logger = logging.getLogger("discord_bot.custom_commands")


class CustomCommands(commands.Cog):
    """Server-specific custom commands that admins can create."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    # ── Events ──

    @commands.Cog.listener()
    async def on_ready(self):
        """Register guild-specific custom commands on startup."""
        # This is done per-guild and we can't pre-register dynamic commands
        # in the app command tree. Instead, we use a hybrid approach:
        # A single /command dispatcher, plus on_message listener for prefix-style usage.
        logger.info("Custom commands system ready")

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        """Handle prefix-style custom commands (!commandname)."""
        if message.author.bot or not message.guild:
            return

        # Check for custom command prefix (!)
        if not message.content.startswith("!"):
            return

        cmd_name = message.content.split()[0][1:].lower()
        command = db.get_custom_command(message.guild.id, cmd_name)
        if command:
            # Replace variables
            response = command["response"]
            response = response.replace("{user}", message.author.mention)
            response = response.replace("{username}", message.author.display_name)

            await message.channel.send(response)

    # ── Slash Commands ──

    @app_commands.command(name="command", description="Create or manage custom commands")
    @app_commands.describe(
        action="Action: create, delete, or list",
        name="Command name (without prefix)",
        response="Response text (for create action)"
    )
    @app_commands.default_permissions(administrator=True)
    async def command(
        self,
        interaction: discord.Interaction,
        action: str,
        name: str = None,
        response: str = None,
    ):
        """Manage custom commands for this server."""
        if not interaction.guild:
            return await interaction.response.send_message(
                "This command can only be used in a server.", ephemeral=True
            )

        action = action.lower()

        if action == "create":
            if not name or not response:
                return await interaction.response.send_message(
                    "❌ You must provide a name and response to create a command.",
                    ephemeral=True,
                )

            name = name.lower()
            if not name.isalnum() and "_" not in name:
                return await interaction.response.send_message(
                    "❌ Command name can only contain letters, numbers, and underscores.",
                    ephemeral=True,
                )

            db.set_custom_command(interaction.guild.id, name, response, interaction.user.id)
            embed = discord.Embed(
                title="✅ Command Created",
                description=f"Custom command `!{name}` has been created.",
                color=discord.Color.green(),
            )
            embed.add_field(name="Response", value=response[:1024], inline=False)
            await interaction.response.send_message(embed=embed)

        elif action == "delete":
            if not name:
                return await interaction.response.send_message(
                    "❌ You must provide a name to delete.", ephemeral=True
                )

            name = name.lower()
            deleted = db.delete_custom_command(interaction.guild.id, name)
            if deleted:
                await interaction.response.send_message(
                    f"✅ Deleted custom command `!{name}`.", ephemeral=True
                )
            else:
                await interaction.response.send_message(
                    f"❌ Command `!{name}` not found.", ephemeral=True
                )

        elif action == "list":
            commands_list = db.get_all_custom_commands(interaction.guild.id)
            if not commands_list:
                return await interaction.response.send_message(
                    "This server has no custom commands yet. "
                    "Create one with `/command action:create name:hello response:Hi there!`",
                    ephemeral=True,
                )

            embed = discord.Embed(
                title=f"📋 Custom Commands — {interaction.guild.name}",
                color=discord.Color.blurple(),
            )
            lines = []
            for cmd in commands_list:
                short_response = cmd["response"][:50] + "..." if len(cmd["response"]) > 50 else cmd["response"]
                lines.append(f"`!{cmd['name']}` — {short_response}")

            embed.description = "\n".join(lines)
            await interaction.response.send_message(embed=embed, ephemeral=True)

        else:
            await interaction.response.send_message(
                "❌ Invalid action. Use `create`, `delete`, or `list`.", ephemeral=True
            )


async def setup(bot: commands.Bot):
    await bot.add_cog(CustomCommands(bot))
