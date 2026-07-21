# Use Python 3.11 slim as base
FROM python:3.11-slim

WORKDIR /app

# Install system dependencies for yt-dlp + ffmpeg
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install Python deps
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy bot source
COPY . .

# Create data directory for SQLite database
RUN mkdir -p data

# Run the bot
CMD ["python", "-m", "src.main"]
