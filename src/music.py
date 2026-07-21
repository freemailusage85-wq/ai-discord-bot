"""
Music cog - Play YouTube audio in voice channels using yt-dlp and FFmpeg.
"""

import asyncio
import logging
from typing import Optional

import discord
from discord import app_commands
from discord.ext import commands

from src.config import config

logger = logging.getLogger("discord_bot.music")


class SongQueue:
    """Simple FIFO queue for songs."""

    def __init__(self):
        self._queue = []
        self.current = None

    def add(self, entry: dict):
        self._queue.append(entry)

    def pop(self) -> Optional[dict]:
        if self._queue:
            self.current = self._queue.pop(0)
            return self.current
        self.current = None
        return None

    def remove(self, index: int) -> bool:
        if 0 <= index < len(self._queue):
            self._queue.pop(index)
            return True
        return False

    def clear(self):
        self._queue.clear()
        self.current = None

    @property
    def is_empty(self) -> bool:
        return len(self._queue) == 0

    @property
    def items(self) -> list:
        return list(self._queue)

    def __len__(self) -> int:
        return len(self._queue)


class MusicPlayer:
    """Manages a guild's voice state and queue."""

    def __init__(self, bot: commands.Bot, guild_id: int):
        self.bot = bot
        self.guild_id = guild_id
        self.queue = SongQueue()
        self.vc: Optional[discord.VoiceClient] = None
        self.now_playing = None
        self._volume = config.music_volume

    async def connect(self, channel: discord.VoiceChannel) -> bool:
        """Connect to a voice channel."""
        try:
            self.vc = await channel.connect()
            return True
        except Exception as e:
            logger.error(f"Failed to connect to voice: {e}")
            return False

    async def disconnect(self):
        """Disconnect from voice."""
        if self.vc and self.vc.is_connected():
            await self.vc.disconnect()
        self.vc = None
        self.queue.clear()
        self.now_playing = None

    async def play_next(self):
        """Play the next song in the queue."""
        if not self.vc or not self.vc.is_connected():
            return

        entry = self.queue.pop()
        if not entry:
            self.now_playing = None
            return

        self.now_playing = entry

        # yt-dlp options
        ytdl_opts = {
            "format": "bestaudio/best",
            "quiet": True,
            "no_warnings": True,
            "extract_flat": False,
            "skip_download": True,
            "default_search": "ytsearch",
            "source_address": "0.0.0.0",
        }

        ffmpeg_opts = {
            "before_options": "-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5",
            "options": f"-volume {int(self._volume * 100)}",
        }

        try:
            import yt_dlp
            with yt_dlp.YoutubeDL(ytdl_opts) as ydl:
                info = ydl.extract_info(entry["url"], download=False)

                if "entries" in info:
                    info = info["entries"][0]

                url = info.get("url")
                if not url:
                    raise Exception("Could not extract audio URL")

                source = await discord.FFmpegOpusAudio.from_probe(
                    url, **ffmpeg_opts
                )

                def after_playing(error):
                    if error:
                        logger.error(f"Playback error: {error}")
                    coro = self.play_next()
                    fut = asyncio.run_coroutine_threadsafe(coro, self.bot.loop)
                    try:
                        fut.result()
                    except Exception as e:
                        logger.error(f"After playback error: {e}")

                self.vc.play(source, after=after_playing)

        except Exception as e:
            logger.error(f"Failed to play {entry['url']}: {e}")
            coro = self.play_next()
            asyncio.run_coroutine_threadsafe(coro, self.bot.loop)

    async def skip(self) -> bool:
        """Skip the current song."""
        if self.vc and self.vc.is_playing():
            self.vc.stop()
            return True
        return False

    async def stop_playback(self):
        """Stop playback and clear queue."""
        self.queue.clear()
        if self.vc and self.vc.is_playing():
            self.vc.stop()
        self.now_playing = None


# Guild -> MusicPlayer map
_players: dict[int, MusicPlayer] = {}


def get_player(bot: commands.Bot, guild_id: int) -> MusicPlayer:
    """Get or create a MusicPlayer for a guild."""
    if guild_id not in _players:
        _players[guild_id] = MusicPlayer(bot, guild_id)
    return _players[guild_id]


class Music(commands.Cog):
    """Music playback commands."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def _ensure_voice(self, interaction: discord.Interaction) -> bool:
        """Ensure user and bot are in the right voice state."""
        if not interaction.user.voice or not interaction.user.voice.channel:
            await interaction.response.send_message(
                "❌ You need to be in a voice channel first!", ephemeral=True
            )
            return False
        return True

    @app_commands.command(name="play", description="Play a song from YouTube")
    @app_commands.describe(query="Song name or YouTube URL")
    async def play(self, interaction: discord.Interaction, query: str):
        """Search and play a song from YouTube."""
        if not await self._ensure_voice(interaction):
            return

        await interaction.response.defer(thinking=True)

        guild = interaction.guild
        player = get_player(self.bot, guild.id)
        channel = interaction.user.voice.channel

        # Connect if not connected
        if not player.vc or not player.vc.is_connected():
            success = await player.connect(channel)
            if not success:
                return await interaction.followup.send(
                    "❌ Failed to connect to voice channel."
                )

        # Move to user's channel if in different channel
        if player.vc.channel != channel:
            await player.vc.move_to(channel)

        # Resolve the query
        import yt_dlp
        ytdl_opts = {
            "format": "bestaudio/best",
            "quiet": True,
            "no_warnings": True,
            "default_search": "ytsearch",
            "source_address": "0.0.0.0",
        }

        try:
            with yt_dlp.YoutubeDL(ytdl_opts) as ydl:
                info = ydl.extract_info(query, download=False)

                if "entries" in info:
                    info = info["entries"][0]

                entry = {
                    "url": info.get("webpage_url", query),
                    "title": info.get("title", "Unknown"),
                    "duration": info.get("duration", 0),
                    "thumbnail": info.get("thumbnail", ""),
                    "requester": interaction.user.id,
                }
        except Exception as e:
            logger.error(f"yt-dlp error: {e}")
            return await interaction.followup.send(
                f"❌ Could not find or process that track: {e}"
            )

        player.queue.add(entry)
        position = len(player.queue)

        embed = discord.Embed(
            title="🎵 Added to Queue",
            description=f"[{entry['title']}]({entry['url']})",
            color=discord.Color.blurple(),
        )
        if entry["thumbnail"]:
            embed.set_thumbnail(url=entry["thumbnail"])
        embed.add_field(name="Position", value=f"#{position}" if position > 0 else "Now Playing")
        embed.add_field(name="Requested by", value=interaction.user.mention)

        await interaction.followup.send(embed=embed)

        # Start playback if nothing is playing
        if not player.vc.is_playing():
            await player.play_next()

    @app_commands.command(name="skip", description="Skip the current song")
    async def skip(self, interaction: discord.Interaction):
        """Skip the currently playing song."""
        if not await self._ensure_voice(interaction):
            return

        player = get_player(interaction.guild.id)
        if not player.vc or not player.vc.is_playing():
            return await interaction.response.send_message(
                "❌ Nothing is playing right now.", ephemeral=True
            )

        await player.skip()
        await interaction.response.send_message("⏭️ Skipped!", ephemeral=True)

    @app_commands.command(name="stop", description="Stop playback and clear the queue")
    async def stop_music(self, interaction: discord.Interaction):
        """Stop music and clear queue."""
        if not await self._ensure_voice(interaction):
            return

        player = get_player(interaction.guild.id)
        if not player.vc or not player.vc.is_connected():
            return await interaction.response.send_message(
                "❌ Not connected to a voice channel.", ephemeral=True
            )

        await player.stop_playback()
        await interaction.response.send_message("⏹️ Stopped playback and cleared queue.", ephemeral=True)

    @app_commands.command(name="queue", description="Show the current song queue")
    async def queue(self, interaction: discord.Interaction):
        """Display the current music queue."""
        player = get_player(interaction.guild.id)

        embed = discord.Embed(
            title="🎶 Music Queue",
            color=discord.Color.blurple(),
        )

        if player.now_playing:
            embed.add_field(
                name="▶️ Now Playing",
                value=f"[{player.now_playing['title']}]({player.now_playing['url']})",
                inline=False,
            )

        if player.queue.is_empty:
            embed.description = "Queue is empty."
        else:
            lines = []
            for i, item in enumerate(player.queue.items[:10], 1):
                lines.append(f"`{i}.` [{item['title']}]({item['url']})")
            embed.add_field(name="Up Next", value="\n".join(lines), inline=False)

            if len(player.queue) > 10:
                embed.set_footer(text=f"And {len(player.queue) - 10} more...")

        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="pause", description="Pause the current song")
    async def pause(self, interaction: discord.Interaction):
        """Pause playback."""
        if not await self._ensure_voice(interaction):
            return

        player = get_player(interaction.guild.id)
        if player.vc and player.vc.is_playing():
            player.vc.pause()
            await interaction.response.send_message("⏸️ Paused.", ephemeral=True)
        else:
            await interaction.response.send_message("❌ Nothing is playing.", ephemeral=True)

    @app_commands.command(name="resume", description="Resume the current song")
    async def resume(self, interaction: discord.Interaction):
        """Resume playback."""
        if not await self._ensure_voice(interaction):
            return

        player = get_player(interaction.guild.id)
        if player.vc and player.vc.is_paused():
            player.vc.resume()
            await interaction.response.send_message("▶️ Resumed.", ephemeral=True)
        else:
            await interaction.response.send_message(
                "❌ Nothing is paused.", ephemeral=True
            )

    @app_commands.command(name="volume", description="Set the music volume (0-100)")
    @app_commands.describe(volume="Volume level from 0 to 100")
    async def volume(self, interaction: discord.Interaction, volume: int):
        """Set playback volume."""
        if not await self._ensure_voice(interaction):
            return

        if volume < 0 or volume > 100:
            return await interaction.response.send_message(
                "❌ Volume must be between 0 and 100.", ephemeral=True
            )

        player = get_player(interaction.guild.id)
        player._volume = volume / 100
        await interaction.response.send_message(
            f"🔊 Volume set to **{volume}%**.", ephemeral=True
        )

    @app_commands.command(name="nowplaying", description="Show what's currently playing")
    async def nowplaying(self, interaction: discord.Interaction):
        """Show currently playing song."""
        player = get_player(interaction.guild.id)

        if not player.now_playing:
            return await interaction.response.send_message(
                "❌ Nothing is playing.", ephemeral=True
            )

        embed = discord.Embed(
            title="▶️ Now Playing",
            description=f"[{player.now_playing['title']}]({player.now_playing['url']})",
            color=discord.Color.green(),
        )
        if player.now_playing.get("thumbnail"):
            embed.set_thumbnail(url=player.now_playing["thumbnail"])
        embed.add_field(
            name="Requested by",
            value=f"<@{player.now_playing['requester']}>",
        )
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="disconnect", description="Disconnect the bot from voice")
    async def disconnect_cmd(self, interaction: discord.Interaction):
        """Disconnect the bot from voice channel."""
        player = get_player(interaction.guild.id)
        if player.vc and player.vc.is_connected():
            await player.disconnect()
            await interaction.response.send_message("👋 Disconnected.", ephemeral=True)
        else:
            await interaction.response.send_message(
                "❌ Not connected to a voice channel.", ephemeral=True
            )


async def setup(bot: commands.Bot):
    await bot.add_cog(Music(bot))
