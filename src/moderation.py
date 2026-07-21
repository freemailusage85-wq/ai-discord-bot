"""
Moderation cog - Auto-deletes bad messages, warns users, and logs to a channel.
"""

import re
import logging
from datetime import datetime, timedelta

import discord
from discord import app_commands
from discord.ext import commands

from src.config import config
from src import database as db

logger = logging.getLogger("discord_bot.moderation")


class Moderation(commands.Cog):
    """Auto-moderation and message filtering."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    # ── Helpers ──

    async def _get_log_channel(self, guild: discord.Guild) -> discord.TextChannel | None:
        """Get the configured mod-log channel for this guild."""
        settings = db.get_mod_settings(guild.id)
        if settings and settings.get("log_channel_id"):
            channel = guild.get_channel(settings["log_channel_id"])
            if channel:
                return channel

        # Fallback: find channel named mod-logs
        for channel in guild.text_channels:
            if channel.name == config.log_channel_name:
                return channel
        return None

    async def _log_action(
        self,
        guild: discord.Guild,
        title: str,
        description: str,
        color: discord.Color = discord.Color.orange(),
        target: discord.User = None,
        moderator: discord.User = None,
    ):
        """Log a moderation action to the log channel."""
        channel = await self._get_log_channel(guild)
        if not channel:
            return

        embed = discord.Embed(
            title=title,
            description=description,
            color=color,
            timestamp=datetime.utcnow(),
        )
        if target:
            embed.set_thumbnail(url=target.display_avatar.url)
            embed.add_field(name="User", value=f"{target.mention} ({target.id})", inline=False)
        if moderator:
            embed.add_field(name="Moderator", value=moderator.mention, inline=False)

        await channel.send(embed=embed)

    def _contains_bad_word(self, content: str) -> str | None:
        """Check if content contains any bad words. Returns the matched word or None."""
        content_lower = content.lower()
        for word in config.bad_words:
            if re.search(rf"\b{re.escape(word)}\b", content_lower):
                return word
        return None

    # ── Events ──

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        """Auto-delete messages with bad words."""
        if message.author.bot:
            return
        if not message.guild:
            return
        if not config.auto_delete_bad_words:
            return

        # Check per-guild setting
        settings = db.get_mod_settings(message.guild.id)
        if settings and not settings.get("auto_delete_bad_words", 1):
            return

        bad_word = self._contains_bad_word(message.content)
        if bad_word:
            try:
                await message.delete()
                await self._log_action(
                    guild=message.guild,
                    title="🚫 Message Auto-Deleted",
                    description=f"**Bad word detected:** `{bad_word}`\n**Content:** {message.content[:500]}",
                    color=discord.Color.red(),
                    target=message.author,
                )
                # Warn the user
                db.add_warning(
                    user_id=message.author.id,
                    guild_id=message.guild.id,
                    moderator_id=self.bot.user.id,
                    reason=f"Auto-detected bad word: {bad_word}",
                )
                # DM the user
                try:
                    await message.author.send(
                        f"⚠️ Your message in {message.guild.name} was deleted because "
                        f"it contained a prohibited word: `{bad_word}`. "
                        f"This has been logged as a warning."
                    )
                except discord.Forbidden:
                    pass
            except discord.Forbidden:
                logger.warning(f"Missing permissions to delete message in {message.guild.id}")

    # ── Slash Commands ──

    warn_group = app_commands.Group(name="warn", description="Warning management commands")

    @warn_group.command(name="add", description="Warn a user")
    @app_commands.describe(user="The user to warn", reason="Reason for the warning")
    @app_commands.default_permissions(moderate_members=True)
    async def warn_add(self, interaction: discord.Interaction, user: discord.User, reason: str = "No reason provided"):
        """Warn a user and log it."""
        if not interaction.guild:
            return await interaction.response.send_message("This command can only be used in a server.", ephemeral=True)

        warning_id = db.add_warning(user.id, interaction.guild.id, interaction.user.id, reason)
        warnings = db.get_warnings(user.id, interaction.guild.id)

        await self._log_action(
            guild=interaction.guild,
            title="⚠️ User Warned",
            description=f"**Reason:** {reason}",
            color=discord.Color.gold(),
            target=user,
            moderator=interaction.user,
        )

        embed = discord.Embed(
            title="⚠️ Warning Issued",
            description=f"{user.mention} has been warned.",
            color=discord.Color.gold(),
        )
        embed.add_field(name="Reason", value=reason, inline=False)
        embed.add_field(name="Total Warnings", value=str(len(warnings)), inline=True)
        await interaction.response.send_message(embed=embed, ephemeral=True)

        # DM the warned user
        try:
            await user.send(
                f"⚠️ You have received a warning in {interaction.guild.name}.\n"
                f"**Reason:** {reason}\n"
                f"You now have {len(warnings)} warning(s)."
            )
        except discord.Forbidden:
            pass

    @warn_group.command(name="list", description="List warnings for a user")
    @app_commands.describe(user="The user to check warnings for")
    @app_commands.default_permissions(moderate_members=True)
    async def warn_list(self, interaction: discord.Interaction, user: discord.User):
        """List all warnings for a user."""
        if not interaction.guild:
            return await interaction.response.send_message("This command can only be used in a server.", ephemeral=True)

        warnings = db.get_warnings(user.id, interaction.guild.id)

        if not warnings:
            embed = discord.Embed(
                title="✅ Clean Record",
                description=f"{user.mention} has no warnings.",
                color=discord.Color.green(),
            )
            return await interaction.response.send_message(embed=embed, ephemeral=True)

        embed = discord.Embed(
            title=f"⚠️ Warnings for {user.display_name}",
            description=f"Total: {len(warnings)}",
            color=discord.Color.gold(),
        )
        for i, w in enumerate(warnings[:10], 1):
            embed.add_field(
                name=f"#{i} — {w['timestamp'][:10] if w['timestamp'] else 'Unknown'}",
                value=f"Reason: {w['reason']}\nModerator: <@{w['moderator_id']}>",
                inline=False,
            )

        await interaction.response.send_message(embed=embed, ephemeral=True)

    @warn_group.command(name="clear", description="Clear all warnings for a user")
    @app_commands.describe(user="The user to clear warnings for")
    @app_commands.default_permissions(moderate_members=True)
    async def warn_clear(self, interaction: discord.Interaction, user: discord.User):
        """Clear all warnings for a user."""
        if not interaction.guild:
            return await interaction.response.send_message("This command can only be used in a server.", ephemeral=True)

        db.clear_warnings(user.id, interaction.guild.id)

        await self._log_action(
            guild=interaction.guild,
            title="🗑️ Warnings Cleared",
            description=f"All warnings for {user} have been cleared.",
            color=discord.Color.green(),
            target=user,
            moderator=interaction.user,
        )

        await interaction.response.send_message(
            f"✅ Cleared all warnings for {user.mention}.", ephemeral=True
        )

    # ── Mod Settings ──

    @app_commands.command(name="set-log-channel", description="Set the moderation log channel")
    @app_commands.describe(channel="The channel for moderation logs")
    @app_commands.default_permissions(administrator=True)
    async def set_log_channel(self, interaction: discord.Interaction, channel: discord.TextChannel):
        """Set the log channel for moderation actions."""
        if not interaction.guild:
            return await interaction.response.send_message("This command can only be used in a server.", ephemeral=True)

        db.set_mod_settings(interaction.guild.id, log_channel_id=channel.id)
        await interaction.response.send_message(
            f"✅ Moderation logs will be sent to {channel.mention}.", ephemeral=True
        )

    @app_commands.command(name="toggle-auto-mod", description="Toggle automatic bad word deletion")
    @app_commands.default_permissions(administrator=True)
    async def toggle_auto_mod(self, interaction: discord.Interaction):
        """Toggle auto-deletion of bad words."""
        if not interaction.guild:
            return await interaction.response.send_message("This command can only be used in a server.", ephemeral=True)

        settings = db.get_mod_settings(interaction.guild.id)
        current = settings.get("auto_delete_bad_words", 1) if settings else 1
        new_value = not current
        db.set_mod_settings(interaction.guild.id, auto_delete=new_value)

        status = "enabled" if new_value else "disabled"
        await interaction.response.send_message(
            f"✅ Auto-moderation is now **{status}**.", ephemeral=True
        )


async def setup(bot: commands.Bot):
    await bot.add_cog(Moderation(bot))
