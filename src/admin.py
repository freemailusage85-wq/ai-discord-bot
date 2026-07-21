"""
Admin cog - Kick, ban, mute, purge, and other moderation/admin commands.
"""

import logging
from datetime import timedelta, datetime

import discord
from discord import app_commands
from discord.ext import commands

from src.moderation import Moderation

logger = logging.getLogger("discord_bot.admin")


def is_admin():
    """Check if user has administrator permission."""
    async def predicate(interaction: discord.Interaction) -> bool:
        if not interaction.guild:
            return False
        if interaction.user.guild_permissions.administrator:
            return True
        raise app_commands.MissingPermissions(["administrator"])
    return app_commands.check(predicate)


class Admin(commands.Cog):
    """Server administration commands."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self._mod_cog: Moderation | None = None

    @property
    def mod_cog(self) -> Moderation:
        if self._mod_cog is None:
            self._mod_cog = self.bot.get_cog("Moderation")
        return self._mod_cog

    # ── Kick ──

    @app_commands.command(name="kick", description="Kick a user from the server")
    @app_commands.describe(
        user="The user to kick",
        reason="Reason for the kick"
    )
    @app_commands.default_permissions(kick_members=True)
    async def kick(self, interaction: discord.Interaction, user: discord.User, reason: str = "No reason provided"):
        """Kick a user from the server."""
        if not interaction.guild:
            return await interaction.response.send_message("This command can only be used in a server.", ephemeral=True)

        if user.id == interaction.user.id:
            return await interaction.response.send_message("❌ You can't kick yourself!", ephemeral=True)

        try:
            member = await interaction.guild.fetch_member(user.id)
            await member.kick(reason=reason)

            if self.mod_cog:
                await self.mod_cog._log_action(
                    guild=interaction.guild,
                    title="👢 Member Kicked",
                    description=f"**Reason:** {reason}",
                    color=discord.Color.orange(),
                    target=user,
                    moderator=interaction.user,
                )

            embed = discord.Embed(
                title="👢 User Kicked",
                description=f"{user.mention} has been kicked.",
                color=discord.Color.orange(),
            )
            embed.add_field(name="Reason", value=reason)
            await interaction.response.send_message(embed=embed)

        except discord.Forbidden:
            await interaction.response.send_message(
                "❌ I don't have permission to kick that user.", ephemeral=True
            )
        except discord.HTTPException as e:
            await interaction.response.send_message(
                f"❌ Failed to kick user: {e}", ephemeral=True
            )

    # ── Ban ──

    @app_commands.command(name="ban", description="Ban a user from the server")
    @app_commands.describe(
        user="The user to ban",
        reason="Reason for the ban",
        delete_days="Delete messages from the last N days (0-7)"
    )
    @app_commands.default_permissions(ban_members=True)
    async def ban(
        self,
        interaction: discord.Interaction,
        user: discord.User,
        reason: str = "No reason provided",
        delete_days: int = 0,
    ):
        """Ban a user from the server."""
        if not interaction.guild:
            return await interaction.response.send_message("This command can only be used in a server.", ephemeral=True)

        if user.id == interaction.user.id:
            return await interaction.response.send_message("❌ You can't ban yourself!", ephemeral=True)

        delete_days = max(0, min(delete_days, 7))

        try:
            await interaction.guild.ban(user, reason=reason, delete_message_days=delete_days)

            if self.mod_cog:
                await self.mod_cog._log_action(
                    guild=interaction.guild,
                    title="🔨 Member Banned",
                    description=f"**Reason:** {reason}\n**Messages Deleted:** {delete_days}d",
                    color=discord.Color.red(),
                    target=user,
                    moderator=interaction.user,
                )

            embed = discord.Embed(
                title="🔨 User Banned",
                description=f"{user.mention} has been banned.",
                color=discord.Color.red(),
            )
            embed.add_field(name="Reason", value=reason)
            embed.add_field(name="Messages Deleted", value=f"Last {delete_days} day(s)")
            await interaction.response.send_message(embed=embed)

        except discord.Forbidden:
            await interaction.response.send_message(
                "❌ I don't have permission to ban that user.", ephemeral=True
            )
        except discord.HTTPException as e:
            await interaction.response.send_message(
                f"❌ Failed to ban user: {e}", ephemeral=True
            )

    # ── Unban ──

    @app_commands.command(name="unban", description="Unban a user from the server")
    @app_commands.describe(
        user_id="The ID of the user to unban",
        reason="Reason for the unban"
    )
    @app_commands.default_permissions(ban_members=True)
    async def unban(
        self,
        interaction: discord.Interaction,
        user_id: str,
        reason: str = "No reason provided",
    ):
        """Unban a user by ID."""
        if not interaction.guild:
            return await interaction.response.send_message("This command can only be used in a server.", ephemeral=True)

        try:
            user = await self.bot.fetch_user(int(user_id))
            await interaction.guild.unban(user, reason=reason)

            embed = discord.Embed(
                title="🔓 User Unbanned",
                description=f"{user.mention} has been unbanned.",
                color=discord.Color.green(),
            )
            embed.add_field(name="Reason", value=reason)
            await interaction.response.send_message(embed=embed)

        except ValueError:
            await interaction.response.send_message("❌ Invalid user ID.", ephemeral=True)
        except discord.NotFound:
            await interaction.response.send_message("❌ User not found or not banned.", ephemeral=True)
        except discord.HTTPException as e:
            await interaction.response.send_message(
                f"❌ Failed to unban user: {e}", ephemeral=True
            )

    # ── Timeout / Mute ──

    @app_commands.command(name="mute", description="Timeout/mute a user")
    @app_commands.describe(
        user="The user to mute",
        duration="Duration in minutes (max 40320 = 28 days)",
        reason="Reason for the mute"
    )
    @app_commands.default_permissions(moderate_members=True)
    async def mute(
        self,
        interaction: discord.Interaction,
        user: discord.User,
        duration: int = 60,
        reason: str = "No reason provided",
    ):
        """Timeout a user for a specified duration."""
        if not interaction.guild:
            return await interaction.response.send_message("This command can only be used in a server.", ephemeral=True)

        if user.id == interaction.user.id:
            return await interaction.response.send_message("❌ You can't mute yourself!", ephemeral=True)

        try:
            member = await interaction.guild.fetch_member(user.id)
            duration_seconds = min(duration * 60, 40320 * 60)  # Max 28 days
            timeout_until = discord.utils.utcnow() + timedelta(seconds=duration_seconds)

            await member.timeout(timeout_until, reason=reason)

            if self.mod_cog:
                await self.mod_cog._log_action(
                    guild=interaction.guild,
                    title="🔇 Member Muted",
                    description=f"**Duration:** {duration} minutes\n**Reason:** {reason}",
                    color=discord.Color.dark_gray(),
                    target=user,
                    moderator=interaction.user,
                )

            embed = discord.Embed(
                title="🔇 User Muted",
                description=f"{user.mention} has been muted for **{duration}** minutes.",
                color=discord.Color.dark_gray(),
            )
            embed.add_field(name="Reason", value=reason)
            embed.add_field(name="Expires", value=f"<t:{int(timeout_until.timestamp())}:R>")
            await interaction.response.send_message(embed=embed)

        except discord.Forbidden:
            await interaction.response.send_message(
                "❌ I don't have permission to mute that user.", ephemeral=True
            )
        except discord.HTTPException as e:
            await interaction.response.send_message(
                f"❌ Failed to mute user: {e}", ephemeral=True
            )

    @app_commands.command(name="unmute", description="Remove a timeout from a user")
    @app_commands.describe(user="The user to unmute")
    @app_commands.default_permissions(moderate_members=True)
    async def unmute(self, interaction: discord.Interaction, user: discord.User):
        """Remove timeout from a user."""
        if not interaction.guild:
            return await interaction.response.send_message("This command can only be used in a server.", ephemeral=True)

        try:
            member = await interaction.guild.fetch_member(user.id)
            await member.timeout(None)

            embed = discord.Embed(
                title="🔊 User Unmuted",
                description=f"{user.mention} has been unmuted.",
                color=discord.Color.green(),
            )
            await interaction.response.send_message(embed=embed)

        except discord.Forbidden:
            await interaction.response.send_message(
                "❌ I don't have permission to unmute that user.", ephemeral=True
            )

    # ── Purge ──

    @app_commands.command(name="purge", description="Delete a number of messages from the current channel")
    @app_commands.describe(
        amount="Number of messages to delete (1-100)",
        user="Only delete messages from this user (optional)"
    )
    @app_commands.default_permissions(manage_messages=True)
    async def purge(
        self,
        interaction: discord.Interaction,
        amount: int,
        user: discord.User = None,
    ):
        """Delete messages from the current channel."""
        if not interaction.guild:
            return await interaction.response.send_message("This command can only be used in a server.", ephemeral=True)

        amount = min(max(amount, 1), 100)

        await interaction.response.defer(ephemeral=True)

        try:
            def check(msg):
                return user is None or msg.author.id == user.id

            deleted = await interaction.channel.purge(limit=amount, check=check)

            if self.mod_cog:
                await self.mod_cog._log_action(
                    guild=interaction.guild,
                    title="🧹 Messages Purged",
                    description=f"**Channel:** {interaction.channel.mention}\n**Deleted:** {len(deleted)} messages",
                    color=discord.Color.light_gray(),
                    moderator=interaction.user,
                )

            await interaction.followup.send(
                f"✅ Deleted **{len(deleted)}** message(s).", ephemeral=True
            )

        except discord.Forbidden:
            await interaction.followup.send(
                "❌ I don't have permission to manage messages.", ephemeral=True
            )
        except discord.HTTPException as e:
            await interaction.followup.send(
                f"❌ Failed to purge messages: {e}", ephemeral=True
            )

    # ── Nuke (purge all) ──

    @app_commands.command(name="nuke", description="Clone and delete the current channel (nuke)")
    @app_commands.default_permissions(administrator=True)
    async def nuke(self, interaction: discord.Interaction):
        """Nuke (clone + delete) the current channel."""
        if not interaction.guild:
            return await interaction.response.send_message("This command can only be used in a server.", ephemeral=True)

        channel = interaction.channel
        if not isinstance(channel, discord.TextChannel):
            return await interaction.response.send_message("This can only be used in a text channel.", ephemeral=True)

        await interaction.response.send_message("💣 Nuking channel...")

        try:
            new_channel = await channel.clone()
            await channel.delete()
            embed = discord.Embed(
                title="💣 Channel Nuked!",
                description=f"This channel has been nuked by {interaction.user.mention}",
                color=discord.Color.red(),
            )
            await new_channel.send(embed=embed)

        except discord.Forbidden:
            await interaction.followup.send(
                "❌ I don't have permission to manage channels.", ephemeral=True
            )


async def setup(bot: commands.Bot):
    await bot.add_cog(Admin(bot))
