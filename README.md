# Telegram Summarizer Bot

A Telegram bot that forwards messages from one channel to another and generates hourly AI-powered summaries using OpenAI.

## Features

- ✅ Forward messages from source channel to target channel
- ✅ Store all messages in SQLite database
- ✅ Generate summaries every hour using OpenAI GPT-4o-mini
- ✅ Multiple summary formats (bullet points, structured, brief, detailed)
- ✅ Comprehensive logging to console and file
- ✅ Clean, modular code structure

## Project Structure

```
telegram_summarizer_bot/
├── main.py              # Main bot application
├── database.py          # SQLite database operations
├── openai_client.py     # OpenAI API client
├── prompts.py           # Summary prompt templates
├── config.yaml          # Configuration file
├── requirements.txt     # Python dependencies
└── README.md           # This file
```

## Setup

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```
```bash
$env:PYTHONUTF8=1
```


### 2. Configure the Bot

Edit `config.yaml` and fill in your credentials:

```yaml
telegram:
  bot_token: "YOUR_BOT_TOKEN_HERE"        # Get from @BotFather
  source_channel_id: -1001234567890       # Source channel ID
  target_channel_id: -1009876543210       # Target channel ID

openai:
  api_key: "YOUR_OPENAI_API_KEY_HERE"     # Get from OpenAI
```

### 3. Add Bot to Channels

1. Add your bot to **both** channels as an administrator
2. Give it permission to:
   - Read messages (source channel)
   - Post messages (target channel)

### 4. Run the Bot

```bash
python main.py
```

## Configuration Options

### Summary Formats

Change `summary.format` in `config.yaml`:

- `bullet_points` - Simple bullet point list
- `structured` - Organized with headers (Top Stories, Key Points, etc.)
- `brief` - 2-3 sentence summary
- `detailed` - Comprehensive paragraphs with context

### Summary Interval

Change `summary.interval_hours` in `config.yaml` (default: 1 hour)

### Logging

- **Level**: Change `logging.level` (DEBUG, INFO, WARNING, ERROR)
- **File**: Logs are saved to `bot.log` with rotation (10MB max, 3 backups)

## Database

The bot uses SQLite (`bot_data.db`) with two tables:

- `messages` - Stores all received messages
- `summaries` - Stores generated summaries

## How It Works

1. Bot receives message from source channel
2. Message is forwarded to target channel
3. Message is saved to database
4. Every hour, bot:
   - Retrieves all unsummarized messages
   - Sends them to OpenAI for summarization
   - Posts summary to target channel
   - Marks messages as summarized

## Logs

Logs are written to:
- **Console**: INFO level and above
- **File** (`bot.log`): Configured level (default: INFO)

Example log output:
```
2026-01-24 22:40:25 | INFO | __main__ | Bot is running...
2026-01-24 22:41:10 | INFO | __main__ | Received post from Channel ID: -1003809198718
2026-01-24 22:41:10 | INFO | __main__ | [OK] Message forwarded successfully
2026-01-24 23:40:25 | INFO | __main__ | Starting summary generation...
2026-01-24 23:40:30 | INFO | __main__ | [OK] Summary sent successfully
```

## Troubleshooting

**Bot not receiving messages:**
- Ensure bot is admin in source channel
- Check channel ID is correct (negative number)

**Summaries not sending:**
- Verify OpenAI API key is valid
- Check bot has permission to post in target channel
- Look at logs for detailed error messages

**Database errors:**
- Delete `bot_data.db` to recreate fresh database
- Check file permissions

## License

MIT
