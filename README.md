# 🤖 AI Discord Bot

**A feature-packed Discord bot with AI chat, moderation, music playback, economy, and more.**

Perfect for server owners who want an all-in-one bot with AI-powered conversations powered by OpenAI (or any compatible provider).

---

## ✨ Features

| Feature | Description |
|---------|-------------|
| 🧠 **AI Chat** | Chat with AI using `/ask` or by mentioning the bot. Supports OpenAI and any OpenAI-compatible API. |
| 🛡️ **Moderation** | Auto-delete bad words, warn users, log actions to a dedicated channel. |
| 🎵 **Music** | Play YouTube audio in voice channels. Queue, skip, pause, resume, volume control. |
| 💰 **Economy** | Coins, daily rewards, gambling, slot machine, user transfers, leaderboard. |
| 👑 **Admin** | Kick, ban, unban, mute (timeout), unmute, purge messages, nuke channels. |
| 📝 **Custom Commands** | Create your own `!command` responses for your server. |
| 👋 **Welcome Messages** | Customizable join/leave messages with variables. |

---

## 🚀 Quick Start

### Prerequisites

- Python 3.10+
- A Discord Bot Token ([create one here](https://discord.com/developers/applications))
- An OpenAI API key (or any OpenAI-compatible provider)
- FFmpeg (for music)

### 1. Clone & Setup

```bash
git clone <your-repo-url>
cd ai-discord-bot
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure

Copy the example env file and fill in your tokens:

```bash
cp .env.example .env
```

Edit `.env`:

```
DISCORD_TOKEN=your_discord_bot_token_here
OPENAI_API_KEY=sk-your_openai_api_key_here
```

### 3. Setup FFmpeg (for Music)

**macOS:**
```bash
brew install ffmpeg
```

**Ubuntu/Debian:**
```bash
sudo apt install ffmpeg
```

**Windows:**
Download from https://ffmpeg.org/download.html and add to PATH.

### 4. Run

```bash
python -m src.main
```

### 5. Invite the Bot

Generate an invite URL with the required permissions:
```
https://discord.com/oauth2/authorize?client_id=YOUR_CLIENT_ID&scope=bot+applications.commands&permissions=8
```

> Replace `YOUR_CLIENT_ID` with your bot's application ID.

---

## 🐳 Docker Deployment

```bash
# Build the image
docker build -t ai-discord-bot .

# Run with your .env file
docker run -d --name ai-bot --env-file .env ai-discord-bot
```

Or using Docker Compose (create `docker-compose.yml`):

```yaml
version: '3.8'
services:
  bot:
    build: .
    env_file: .env
    restart: unless-stopped
    volumes:
      - ./data:/app/data
```

```bash
docker-compose up -d
```

---

## 📖 Commands

### AI Chat
| Command | Description |
|---------|-------------|
| `/ask <question>` | Ask the AI a question directly |
| `@Bot mention` | Mention the bot and it will respond with AI |

### Moderation
| Command | Description |
|---------|-------------|
| `/warn add <user> [reason]` | Warn a user |
| `/warn list <user>` | List warnings for a user |
| `/warn clear <user>` | Clear all warnings for a user |
| `/set-log-channel <channel>` | Set the moderation log channel |
| `/toggle-auto-mod` | Toggle automatic bad word deletion |

### Music
| Command | Description |
|---------|-------------|
| `/play <query>` | Play a song from YouTube |
| `/skip` | Skip the current song |
| `/stop` | Stop playback and clear queue |
| `/queue` | Show the current queue |
| `/pause` | Pause playback |
| `/resume` | Resume playback |
| `/volume <0-100>` | Set volume |
| `/nowplaying` | Show current song |
| `/disconnect` | Disconnect from voice |

### Economy
| Command | Description |
|---------|-------------|
| `/balance [user]` | Check your or another's balance |
| `/daily` | Claim daily reward |
| `/gamble <amount>` | Gamble coins (50/50) |
| `/slots <amount>` | Play the slot machine |
| `/transfer <user> <amount>` | Send coins to another user |
| `/leaderboard [limit]` | Show richest users |

### Admin
| Command | Description |
|---------|-------------|
| `/kick <user> [reason]` | Kick a user |
| `/ban <user> [reason] [delete_days]` | Ban a user |
| `/unban <user_id> [reason]` | Unban a user by ID |
| `/mute <user> [duration] [reason]` | Timeout/mute a user |
| `/unmute <user>` | Remove timeout |
| `/purge <amount> [user]` | Delete messages |
| `/nuke` | Clone and delete the channel |

### Custom Commands
| Command | Description |
|---------|-------------|
| `/command action:create name:<name> response:<text>` | Create a custom command |
| `/command action:delete name:<name>` | Delete a custom command |
| `/command action:list` | List all custom commands |
| `!<commandname>` | Use a custom command |

### Welcome
| Command | Description |
|---------|-------------|
| `/welcome-setup [channel] [welcome_message] [leave_message]` | Configure welcome messages |
| `/welcome-toggle` | Enable/disable welcome messages |

---

## 🔧 Configuration

### config.json (optional)

Copy `config.json.example` to `config.json` and customize:

```json
{
  "daily_coins": 100,
  "coin_name": "🪙 Coins",
  "bad_words": ["badword1", "badword2"],
  "music_volume": 0.5
}
```

### Environment Variables (.env)

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `DISCORD_TOKEN` | ✅ | — | Your Discord bot token |
| `OPENAI_API_KEY` | ✅ | — | OpenAI or compatible API key |
| `OPENAI_BASE_URL` | ❌ | `https://api.openai.com/v1` | API base URL |
| `OPENAI_MODEL` | ❌ | `gpt-3.5-turbo` | AI model to use |
| `AI_SYSTEM_PROMPT` | ❌ | (friendly assistant) | System prompt for AI |

---

## 📁 Project Structure

```
ai-discord-bot/
├── src/
│   ├── __init__.py
│   ├── main.py           # Bot entry point
│   ├── config.py         # Configuration loader
│   ├── database.py       # SQLite database manager
│   ├── ai_chat.py        # AI chat module
│   ├── moderation.py     # Moderation & warnings
│   ├── music.py          # Music playback
│   ├── economy.py        # Economy system
│   ├── admin.py          # Admin commands
│   ├── custom_commands.py # Custom commands
│   └── welcome.py        # Welcome messages
├── data/                 # SQLite database (auto-created)
├── .env.example
├── config.json.example
├── requirements.txt
├── Dockerfile
├── LICENSE
└── README.md
```

---

## 🔒 Required Bot Permissions

When inviting the bot, enable these permissions:

- `Send Messages`
- `Manage Messages` (for purge, auto-delete)
- `Read Message History`
- `Use Slash Commands`
- `Connect` & `Speak` (for music)
- `Kick Members`, `Ban Members`, `Moderate Members`
- `Manage Channels`
- `Administrator` (alternative — easier but broader)

---

## 🤝 Support

For support, feature requests, or bug reports, please open an issue on the GitHub repository.

---

## 📜 License

MIT License — see [LICENSE](LICENSE) for details.

---

## 💰 Gumroad

This bot is available for purchase on Gumroad for **$4.99**.

**What you get:**
- ✅ Full source code
- ✅ Unlimited servers
- ✅ Lifetime updates
- ✅ MIT license — modify and sell your own version
- ✅ Discord support
