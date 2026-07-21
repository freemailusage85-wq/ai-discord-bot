"""
Economy cog - Coins, daily rewards, gambling, and leaderboard.
"""

import logging
import random
from datetime import datetime, timezone

import discord
from discord import app_commands
from discord.ext import commands

from src.config import config
from src import database as db

logger = logging.getLogger("discord_bot.economy")


class Economy(commands.Cog):
    """Economy system with coins, daily rewards, and gambling."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    def _coin_name(self) -> str:
        return config.coin_name

    # ── Commands ──

    @app_commands.command(name="balance", description="Check your coin balance")
    @app_commands.describe(user="The user to check (defaults to yourself)")
    async def balance(self, interaction: discord.Interaction, user: discord.User = None):
        """Check your or another user's coin balance."""
        if not interaction.guild:
            return await interaction.response.send_message("This command can only be used in a server.", ephemeral=True)

        target = user or interaction.user
        balance = db.get_balance(target.id, interaction.guild.id)

        embed = discord.Embed(
            title=f"💰 Balance — {target.display_name}",
            description=f"**{balance}** {self._coin_name()}",
            color=discord.Color.gold(),
        )
        embed.set_thumbnail(url=target.display_avatar.url)
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="daily", description="Claim your daily reward")
    async def daily(self, interaction: discord.Interaction):
        """Claim daily coins."""
        if not interaction.guild:
            return await interaction.response.send_message("This command can only be used in a server.", ephemeral=True)

        last_daily = db.get_last_daily(interaction.user.id, interaction.guild.id)
        now = datetime.now(timezone.utc)

        if last_daily:
            last_time = datetime.fromisoformat(last_daily)
            # 24 hours cooldown
            if (now - last_time).total_seconds() < 86400:
                remaining = 86400 - (now - last_time).total_seconds()
                hours = int(remaining // 3600)
                minutes = int((remaining % 3600) // 60)
                return await interaction.response.send_message(
                    f"⏳ You already claimed your daily! Come back in **{hours}h {minutes}m**.",
                    ephemeral=True,
                )

        reward = config.daily_coins
        # Bonus for streaks (if claimed within last 25-48 hours, it's a streak)
        streak_bonus = 0
        if last_daily:
            last_time = datetime.fromisoformat(last_daily)
            hours_since = (now - last_time).total_seconds() / 3600
            if 0 < hours_since < 48:
                streak_bonus = 25

        total = reward + streak_bonus
        new_balance = db.add_coins(interaction.user.id, interaction.guild.id, total)
        db.set_last_daily(interaction.user.id, interaction.guild.id, now.isoformat())

        embed = discord.Embed(
            title="🎁 Daily Reward",
            description=f"You received **{total}** {self._coin_name()}!",
            color=discord.Color.green(),
        )
        embed.add_field(name="Base", value=str(reward))
        if streak_bonus:
            embed.add_field(name="Streak Bonus", value=f"+{streak_bonus}")
        embed.add_field(name="New Balance", value=str(new_balance))

        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="gamble", description="Gamble your coins")
    @app_commands.describe(amount="Amount of coins to gamble")
    async def gamble(self, interaction: discord.Interaction, amount: int):
        """Gamble coins on a 50/50 chance."""
        if not interaction.guild:
            return await interaction.response.send_message("This command can only be used in a server.", ephemeral=True)

        if amount < 1:
            return await interaction.response.send_message(
                "❌ Minimum bet is 1 coin.", ephemeral=True
            )

        balance = db.get_balance(interaction.user.id, interaction.guild.id)
        if amount > balance:
            return await interaction.response.send_message(
                f"❌ You only have **{balance}** {self._coin_name()}!", ephemeral=True
            )

        # 50/50 chance
        win = random.random() < 0.5

        if win:
            winnings = amount
            new_balance = db.add_coins(interaction.user.id, interaction.guild.id, winnings)
            embed = discord.Embed(
                title="🎉 You Won!",
                description=f"You gambled **{amount}** {self._coin_name()} and won **{winnings}**!",
                color=discord.Color.green(),
            )
        else:
            new_balance = db.remove_coins(interaction.user.id, interaction.guild.id, amount)
            embed = discord.Embed(
                title="😢 You Lost!",
                description=f"You gambled **{amount}** {self._coin_name()} and lost it all.",
                color=discord.Color.red(),
            )

        embed.add_field(name="New Balance", value=str(new_balance))
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="slots", description="Play the slot machine")
    @app_commands.describe(amount="Amount of coins to bet")
    async def slots(self, interaction: discord.Interaction, amount: int):
        """Play a three-reel slot machine."""
        if not interaction.guild:
            return await interaction.response.send_message("This command can only be used in a server.", ephemeral=True)

        if amount < 1:
            return await interaction.response.send_message(
                "❌ Minimum bet is 1 coin.", ephemeral=True
            )

        balance = db.get_balance(interaction.user.id, interaction.guild.id)
        if amount > balance:
            return await interaction.response.send_message(
                f"❌ You only have **{balance}** {self._coin_name()}!", ephemeral=True
            )

        # Slot symbols
        symbols = ["🍒", "🍋", "🍊", "🍇", "💎", "7️⃣", "⭐", "🔔"]
        weights = [30, 20, 20, 10, 8, 5, 4, 3]  # 7️⃣ is rare, 💎 rarer

        reels = random.choices(symbols, weights=weights, k=3)
        result = " | ".join(reels)

        # Determine winnings
        multiplier = 0
        if reels[0] == reels[1] == reels[2]:
            # Three of a kind
            symbol_multipliers = {
                "🍒": 3, "🍋": 4, "🍊": 5, "🍇": 6,
                "💎": 15, "7️⃣": 20, "⭐": 10, "🔔": 8,
            }
            multiplier = symbol_multipliers.get(reels[0], 3)
            outcome = f"🎰 **JACKPOT!** Three {reels[0]}!"
        elif reels[0] == reels[1] or reels[1] == reels[2] or reels[0] == reels[2]:
            # Two of a kind
            multiplier = 2
            outcome = "🎰 **Nice!** Two of a kind!"
        else:
            outcome = "🎰 No luck this time!"

        winnings = amount * multiplier
        if winnings > 0:
            new_balance = db.add_coins(interaction.user.id, interaction.guild.id, winnings - amount)
        else:
            new_balance = db.remove_coins(interaction.user.id, interaction.guild.id, amount)
            winnings = -amount

        embed = discord.Embed(
            title="🎰 Slot Machine",
            description=f"`{result}`\n\n{outcome}",
            color=discord.Color.gold() if multiplier > 0 else discord.Color.dark_gray(),
        )
        embed.add_field(name="Bet", value=str(amount))
        embed.add_field(name=("+" if multiplier > 0 else "") + "Result", value=f"{'+' if winnings > 0 else ''}{winnings}")
        embed.add_field(name="Balance", value=str(new_balance))

        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="transfer", description="Send coins to another user")
    @app_commands.describe(user="The user to send coins to", amount="Amount of coins to send")
    async def transfer(self, interaction: discord.Interaction, user: discord.User, amount: int):
        """Transfer coins to another user."""
        if not interaction.guild:
            return await interaction.response.send_message("This command can only be used in a server.", ephemeral=True)

        if user.id == interaction.user.id:
            return await interaction.response.send_message(
                "❌ You can't transfer coins to yourself!", ephemeral=True
            )

        if amount < 1:
            return await interaction.response.send_message(
                "❌ Minimum transfer is 1 coin.", ephemeral=True
            )

        balance = db.get_balance(interaction.user.id, interaction.guild.id)
        if amount > balance:
            return await interaction.response.send_message(
                f"❌ You only have **{balance}** {self._coin_name()}!", ephemeral=True
            )

        db.remove_coins(interaction.user.id, interaction.guild.id, amount)
        db.add_coins(user.id, interaction.guild.id, amount)

        embed = discord.Embed(
            title="💸 Transfer Complete",
            description=f"Sent **{amount}** {self._coin_name()} to {user.mention}",
            color=discord.Color.green(),
        )
        embed.add_field(
            name="Your Balance",
            value=str(db.get_balance(interaction.user.id, interaction.guild.id)),
        )
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="leaderboard", description="Show the richest users")
    @app_commands.describe(limit="Number of users to show (default: 10, max: 25)")
    async def leaderboard(self, interaction: discord.Interaction, limit: int = 10):
        """Display the coin leaderboard."""
        if not interaction.guild:
            return await interaction.response.send_message("This command can only be used in a server.", ephemeral=True)

        limit = min(max(limit, 1), 25)
        entries = db.get_leaderboard(interaction.guild.id, limit)

        if not entries:
            return await interaction.response.send_message(
                "No one has any coins yet! Start earning with `/daily`.", ephemeral=True
            )

        embed = discord.Embed(
            title=f"🏆 {interaction.guild.name} Leaderboard",
            color=discord.Color.gold(),
        )

        medals = ["🥇", "🥈", "🥉"]
        lines = []
        for i, entry in enumerate(entries):
            try:
                member = interaction.guild.get_member(entry["user_id"])
                name = member.display_name if member else f"Unknown ({entry['user_id']})"
            except:
                name = f"User {entry['user_id']}"
            medal = medals[i] if i < 3 else f"`{i+1}.`"
            lines.append(f"{medal} **{name}** — {entry['balance']} {self._coin_name()}")

        embed.description = "\n".join(lines)
        await interaction.response.send_message(embed=embed)


async def setup(bot: commands.Bot):
    await bot.add_cog(Economy(bot))
