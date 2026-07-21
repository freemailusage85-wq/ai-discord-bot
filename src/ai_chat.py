"""
AI Chat cog - Provides AI-powered chat using OpenAI-compatible API.
Users can chat with the AI in any channel using /ask.
"""

import logging

import discord
from discord import app_commands
from discord.ext import commands
from openai import OpenAI

from src.config import config

logger = logging.getLogger("discord_bot.ai_chat")


class AIChat(commands.Cog):
    """AI-powered chat commands using OpenAI-compatible API."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.client = None
        self._init_client()

    def _init_client(self):
        """Initialize OpenAI client if API key is set."""
        api_key = config.openai_api_key
        if api_key:
            self.client = OpenAI(
                api_key=api_key,
                base_url=config.openai_base_url,
            )
            logger.info("AI Chat client initialized")
        else:
            self.client = None
            logger.warning("No OpenAI API key set — AI chat will be disabled")

    # ── Helpers ──

    async def _build_history(self, message: discord.Message) -> list:
        """Build conversation history from recent messages in the channel."""
        history = [{"role": "system", "content": config.ai_system_prompt}]
        count = 0

        async for msg in message.channel.history(limit=config.ai_max_history):
            if msg.author == self.bot.user:
                continue
            if msg.content.startswith((f"<@{self.bot.user.id}>", "/ask")):
                continue
            role = "assistant" if msg.author.bot else "user"
            history.append({"role": role, "content": msg.content[:1500]})
            count += 1
            if count >= config.ai_max_history:
                break

        history.append({"role": "user", "content": message.content})
        return history

    async def _generate_response(self, messages: list) -> str:
        """Get a response from the AI API."""
        if not self.client:
            return "⚠️ AI chat is not configured. Ask the server admin to set an API key."

        try:
            response = self.client.chat.completions.create(
                model=config.openai_model,
                messages=messages,
                max_tokens=1000,
                temperature=0.7,
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            logger.error(f"AI API error: {e}")
            return f"⚠️ Error contacting the AI: {e}"

    # ── Events ──

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        """Respond when the bot is mentioned."""
        if message.author.bot:
            return
        if not self.client:
            return
        if self.bot.user not in message.mentions:
            return

        async with message.channel.typing():
            history = await self._build_history(message)
            response = await self._generate_response(history)

        if len(response) > 1900:
            parts = [response[i:i + 1900] for i in range(0, len(response), 1900)]
            for part in parts:
                await message.reply(part)
        else:
            await message.reply(response)

    # ── Slash Commands ──

    @app_commands.command(name="ask", description="Ask the AI a question")
    @app_commands.describe(question="Your question for the AI")
    async def ask(self, interaction: discord.Interaction, question: str):
        """Ask the AI a direct question."""
        await interaction.response.defer(thinking=True)

        messages = [
            {"role": "system", "content": config.ai_system_prompt},
            {"role": "user", "content": question},
        ]
        response = await self._generate_response(messages)

        embed = discord.Embed(
            title="🤖 AI Response",
            description=response,
            color=discord.Color.blue(),
        )
        embed.set_footer(text=f"Asked by {interaction.user.display_name}")
        await interaction.followup.send(embed=embed)

    @ask.error
    async def ask_error(self, interaction: discord.Interaction, error):
        logger.error(f"Ask command error: {error}")
        await interaction.followup.send(
            f"⚠️ An error occurred: {error}", ephemeral=True
        )


async def setup(bot: commands.Bot):
    await bot.add_cog(AIChat(bot))
