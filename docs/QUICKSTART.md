# Quick Start Guide

## 🚀 Get Started in 3 Steps

### Step 1: Install Dependencies
```bash
cd telegram_summarizer_bot
pip install -r requirements.txt
```

### Step 2: Configure
Open `config.yaml` and update:
```yaml
telegram:
  bot_token: "YOUR_BOT_TOKEN"           # From @BotFather
  source_channel_id: -1003809198718     # Your source channel
  target_channel_id: -1003585684447     # Your target channel

openai:
  api_key: "YOUR_OPENAI_KEY"            # From OpenAI
```

### Step 3: Run
```bash
python main.py
```

## 📊Summary Formats

You can change the summary style in `config.yaml`:

### Option 1: `bullet_points` (Default)
```
• Main topic 1
• Main topic 2
• Main topic 3
```

### Option 2: `structured`
```
📰 Top Stories:
- Story 1
- Story 2

💡 Key Points:
- Point 1
- Point 2
```

### Option 3: `brief`
```
A concise 2-3 sentence summary of the main news.
```

### Option 4: `detailed`
```
Comprehensive summary with multiple paragraphs covering:
1. Main stories with context
2. Important developments
3. Key takeaways
```

## 📝 What Gets Logged

**Console Output:**
```
2026-01-24 22:40:25 | INFO | Bot is running...
2026-01-24 22:41:10 | INFO | Received post from Channel ID: -1003809198718
2026-01-24 22:41:10 | INFO | [OK] Message forwarded successfully
```

**File Output (`bot.log`):**
- All INFO level events
- Errors with full stack traces
- Auto-rotates at 10MB (keeps 3 backups)

## 🎯 Typical Workflow

```
User posts in source channel
         ↓
Bot receives message
         ↓
Message saved to database
         ↓
Message forwarded to target channel
         ↓
[After 1 hour]
         ↓
Bot collects all new messages
         ↓
Sends to OpenAI for summary
         ↓
Posts summary to target channel
         ↓
Marks messages as summarized
```

## ⚙️ Customization Tips

**Change summary frequency:**
```yaml
summary:
  interval_hours: 2  # in hours
```

**Enable debug logging:**
```yaml
logging:
  level: "DEBUG"  # See everything
```

**Change OpenAI model:**
```yaml
openai:
  model: "gpt-4o"  # Use GPT-4o instead of mini
  max_tokens: 2000  # Longer summaries
```


## 📂 File Overview

| File | Purpose |
|------|---------|
| `main.py` | Bot logic, message handling, scheduling |
| `database.py` | SQLite operations (save/retrieve messages) |
| `openai_client.py` | OpenAI API calls |
| `prompts.py` | Summary format templates |
| `config.yaml` | All settings and credentials |

## 🎓 Understanding the Code

**Message Flow:**
1. `main.py` → `forward_channel_post()` receives message
2. `database.py` → `add_message()` saves to SQLite
3. Bot forwards to target channel

**Summary Flow:**
1. `main.py` → `generate_and_send_summary()` runs every hour
2. `database.py` → `get_unsummarized_messages()` retrieves new messages
3. `prompts.py` → `get_summary_prompt()` formats the prompt
4. `openai_client.py` → `generate_summary()` calls OpenAI
5. Bot posts summary to target channel
6. `database.py` → `mark_messages_as_summarized()` updates DB

Clean and simple! 🎉
