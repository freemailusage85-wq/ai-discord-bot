"""
Configuration loader for the AI Discord Bot.
Loads settings from .env file and config.json with sensible defaults.
"""

import os
import json
import logging
from pathlib import Path

logger = logging.getLogger("discord_bot.config")


class Config:
    """Configuration manager for the bot."""

    def __init__(self):
        self._config = {}
        self._load_env()
        self._load_config_file()

    def _load_env(self):
        """Load environment variables from .env file."""
        env_path = Path(__file__).parent.parent / ".env"
        if env_path.exists():
            logger.info("Loading .env file")
            with open(env_path) as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    key, _, value = line.partition("=")
                    os.environ[key.strip()] = value.strip().strip("\"'")

    def _load_config_file(self):
        """Load config.json if it exists."""
        config_path = Path(__file__).parent.parent / "config.json"
        if config_path.exists():
            logger.info("Loading config.json")
            with open(config_path) as f:
                self._config = json.load(f)

    # ── Discord ──
    @property
    def discord_token(self) -> str:
        return os.getenv("DISCORD_TOKEN", self._config.get("discord_token", ""))

    # ── AI / OpenAI ──
    @property
    def openai_api_key(self) -> str:
        return os.getenv("OPENAI_API_KEY", self._config.get("openai_api_key", ""))

    @property
    def openai_base_url(self) -> str:
        return os.getenv(
            "OPENAI_BASE_URL",
            self._config.get("openai_base_url", "https://api.openai.com/v1"),
        )

    @property
    def openai_model(self) -> str:
        return os.getenv(
            "OPENAI_MODEL", self._config.get("openai_model", "gpt-3.5-turbo")
        )

    @property
    def ai_system_prompt(self) -> str:
        return os.getenv(
            "AI_SYSTEM_PROMPT",
            self._config.get(
                "ai_system_prompt",
                "You are a helpful assistant on a Discord server. "
                "Keep responses concise, friendly, and appropriate for all ages.",
            ),
        )

    @property
    def ai_max_history(self) -> int:
        return int(
            os.getenv("AI_MAX_HISTORY", self._config.get("ai_max_history", 10))
        )

    # ── Moderation ──
    @property
    def bad_words(self) -> list:
        return self._config.get("bad_words", [
            "badword1", "badword2", "spamlink"
        ])

    @property
    def auto_delete_bad_words(self) -> bool:
        return self._config.get("auto_delete_bad_words", True)

    # ── Economy ──
    @property
    def daily_coins(self) -> int:
        return int(self._config.get("daily_coins", 100))

    @property
    def coin_name(self) -> str:
        return self._config.get("coin_name", "🪙 Coins")

    # ── Music ──
    @property
    def music_volume(self) -> float:
        return float(self._config.get("music_volume", 0.5))

    # ── Welcome ──
    @property
    def welcome_enabled(self) -> bool:
        return self._config.get("welcome_enabled", True)

    @property
    def welcome_channel_name(self) -> str:
        return self._config.get("welcome_channel_name", "welcome")

    # ── Logging ──
    @property
    def log_channel_name(self) -> str:
        return self._config.get("log_channel_name", "mod-logs")

    # ── General ──
    @property
    def prefix(self) -> str:
        return self._config.get("prefix", "/")

    @property
    def owner_ids(self) -> list:
        return self._config.get("owner_ids", [])


config = Config()
