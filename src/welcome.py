"""
Welcome cog - Customizable welcome and goodbye messages.
"""

import logging

import discord
from discord import app_commands
from discord.ext import commands

from src import database as db
from src.config import config

logger = logging.getLogger("discord_bot.welcome")

DEFAULT_WELCOME = "Welcome to the server, {user}! We hope you enjoy your stay."
DEFAULT_LEAVE = "{username} has left the server. Goodbye!"


class Welcome(commands.Cog):
    """Send welcome messages when members join/leave."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def _get_welcome_channel(self, guild: discord.Guild) -> discord.TextChannel | None:
        """Get the configured welcome channel for this guild."""
        settings = db.get_welcome_settings(guild.id)

        if settings and settings.get("channel_id"):
            channel = guild.get_channel(settings["channel_id"])
            if channel:
                return channel

        # Fallback to channel named "welcome"
        for channel in guild.text_channels:
            if channel.name == config.welcome_channel_name:
                return channel
        return None

    # ── Events ──

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        """Send welcome message when a member joins."""
        if member.bot:
            return

        settings = db.get_welcome_settings(member.guild.id)
        if settings and not settings.get("enabled", 1):
            return
        if not config.welcome_enabled:
            return

        channel = await self._get_welcome_channel(member.guild)
        if not channel:
            return

        message = DEFAULT_WELCOME
        if settings and settings.get("welcome_message"):
            message = settings["welcome_message"]

        # Replace variables
        message = message.replace("{user}", member.mention)
        message = message.replace("{username}", member.display_name)
        message = message.replace("{server}", member.guild.name)
        message = message.replace("{count}", str(member.guild.member_count))

        embed = discord.Embed(
            title=f"👋 Welcome to {member.guild.name}!",
            description=message,
            color=discord.Color.green(),
        )
        embed.set_thumbnail(url=member.display_avatar.url)
        embed.set_footer(text=f"Member #{member.guild.member_count}")

        try:
            await channel.send(embed=embed)
        except discord.Forbidden:
            logger.warning(f"Missing permissions to send welcome in {member.guild.id}")

    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member):
        """Send goodbye message when a member leaves."""
        if member.bot:
            return

        settings = db.get_welcome_settings(member.guild.id)
        if settings and not settings.get("enabled", 1):
            return
        if not config.welcome_enabled:
            return

        channel = await self._get_welcome_channel(member.guild)
        if not channel:
            return

        message = DEFAULT_LEAVE
        if settings and settings.get("leave_message"):
            message = settings["leave_message"]

        # Replace variables
        message = message.replace("{user}", member.mention)
        message = message.replace("{username}", member.display_name)
        message = message.replace("{server}", member.guild.name)
        message = message.replace("{count}", str(member.guild.member_count))

        embed = discord.Embed(
            title="👋 Goodbye!",
            description=message,
            color=discord.Color.orange(),
        )
        embed.set_thumbnail(url=member.display_avatar.url)
        embed.set_footer(text=f"Member count: {member.guild.member_count}")

        try:
            await channel.send(embed=embed)
        except discord.Forbidden:
            logger.warning(f"Missing permissions to send goodbye in {member.guild.id}")

    # ── Slash Commands ──

    @app_commands.command(name="welcome-setup", description="Configure welcome messages")
    @app_commands.describe(
        channel="The channel for welcome messages",
        welcome_message="Custom welcome message (use {user}, {username}, {server}, {count})",
        leave_message="Custom leave message (use {user}, {username}, {server}, {count})",
    )
    @app_commands.default_permissions(administrator=True)
    async def welcome_setup(
        self,
        interaction: discord.Interaction,
        channel: discord.TextChannel = None,
        welcome_message: str = None,
        leave_message: str = None,
    ):
        """Configure welcome and goodbye messages for this server."""
        if not interaction.guild:
            return await interaction.response.send_message(
                "This command can only be used in a server.", ephemeral=True
            )

        db.set_welcome_settings(
            guild_id=interaction.guild.id,
            enabled=True,
            channel_id=channel.id if channel else None,
            welcome_message=welcome_message,
            leave_message=leave_message,
        )

        embed = discord.Embed(
            title="✅ Welcome Settings Updated",
            color=discord.Color.green(),
        )
        if channel:
            embed.add_field(name="Channel", value=channel.mention)
        if welcome_message:
            embed.add_field(name="Welcome Message", value=welcome_message[:100], inline=False)
        if leave_message:
            embed.add_field(name="Leave Message", value=leave_message[:100], inline=False)

        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="welcome-toggle", description="Enable or disable welcome messages")
    @app_commands.default_permissions(administrator=True)
    async def welcome_toggle(self, interaction: discord.Interaction):
        """Toggle welcome messages on/off."""
        if not interaction.guild:
            return await interaction.response.send_message(
                "This command can only be used in a server.", ephemeral=True
            )

        settings = db.get_welcome_settings(interaction.guild.id)
        current = settings.get("enabled", 1) if settings else 1
        new_value = not current

        db.set_welcome_settings(
            guild_id=interaction.guild.id,
            enabled=new_value,
        )

        status = "enabled" if new_value else "disabled"
        await interaction.response.send_message(
            f"✅ Welcome messages are now **{status}**.", ephemeral=True
        )


async def setup(bot: commands.Bot):
    await bot.add_cog(Welcome(bot))
