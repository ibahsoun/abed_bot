"""
Telegram bot that generates hourly summaries using OpenAI.
"""

import os
import sys

# Force UTF-8 encoding on Windows to handle Arabic/emoji text
if sys.platform == 'win32':
    os.environ['PYTHONIOENCODING'] = 'utf-8'
    # Reconfigure stdout/stderr to use UTF-8
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    if hasattr(sys.stderr, 'reconfigure'):
        sys.stderr.reconfigure(encoding='utf-8')

import yaml
import logging
import asyncio
from telegram import Update
from logging.handlers import RotatingFileHandler
from telegram.ext import CallbackContext, ApplicationBuilder, MessageHandler, filters, ContextTypes

from database import Database
from openai_client import OpenAIClient
from prompts import get_summary_prompt


# ==================== Configuration ====================
def load_config():
    """Load configuration from YAML file."""
    with open("config.yaml", "r", encoding="utf-8") as f:
        return yaml.safe_load(f)

def setup_logging(config):
    """Setup logging with file rotation."""
    log_config = config["logging"]
    
    # Create logger
    logger = logging.getLogger()
    logger.setLevel(getattr(logging, log_config["level"]))
    
    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_format = logging.Formatter(
        '%(asctime)s | %(levelname)s | %(name)s | %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    console_handler.setFormatter(console_format)
    
    # File handler with rotation
    file_handler = RotatingFileHandler(
        log_config["file"],
        maxBytes=log_config["max_file_size_mb"] * 1024 * 1024,
        backupCount=log_config["backup_count"]
    )
    file_handler.setLevel(getattr(logging, log_config["level"]))
    file_format = logging.Formatter(
        '%(asctime)s | %(levelname)s | %(name)s | %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    file_handler.setFormatter(file_format)
    
    # Add handlers
    logger.addHandler(console_handler)
    logger.addHandler(file_handler)
    
    return logger


# ==================== Global Variables ====================
config = load_config()
logger = setup_logging(config)

# Initialize components
db = Database(config["database"]["path"])
openai_client = OpenAIClient(
    api_key=config["openai"]["api_key"],
    model=config["openai"]["model"],
    max_tokens=config["openai"]["max_tokens"],
    temperature=config["openai"]["temperature"]
)

# Telegram settings
BOT_TOKEN = config["telegram"]["bot_token"]
SOURCE_CHANNEL_ID = config["telegram"]["source_channel_id"]
TARGET_CHANNEL_ID = config["telegram"]["target_channel_id"]

# Summary settings
SUMMARY_INTERVAL = config["summary"]["interval_hours"] * 3600  # Convert to seconds
SUMMARY_FORMAT = config["summary"]["format"]


# ==================== Message Handlers ====================
async def forward_channel_post(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Handle incoming channel posts: forward and save to database.
    """
    try:
        # Check if this is a channel post
        if not update.channel_post:
            logger.debug("Update is not a channel post, skipping")
            return
        
        channel_id = update.effective_chat.id
        channel_title = update.effective_chat.title
        
        logger.info(f"Received post from Channel ID: {channel_id} ({channel_title})")
        
        # Only process messages from source channel
        if channel_id != SOURCE_CHANNEL_ID:
            logger.debug(f"Skipping - not from source channel (expected {SOURCE_CHANNEL_ID})")
            return
        
        # Extract text
        text = update.channel_post.text if update.channel_post.text else update.channel_post.caption
        
        if not text:
            logger.warning("No text found in channel post - skipping")
            return
        
        # Safely truncate text for logging (handle Arabic/emoji characters)
        try:
            preview = text[:50] + "..." if len(text) > 50 else text
            logger.info(f"Processing message: {preview}")
        except Exception:
            logger.info("Processing message (contains special characters)")
        
        # Save to database
        message_id = db.add_message(channel_id, text)
        logger.info(f"[INFO] Message saved to DB (ID: {message_id})")
        
        # Forward to target channel
        # try:
        #     await context.bot.send_message(chat_id=TARGET_CHANNEL_ID, text=text)
        #     logger.info("[INFO] Message forwarded successfully")
        # except Exception as e:
        #     logger.error(f"[ERROR] Error forwarding message: {e}")
    
    except Exception as e:
        logger.error(f"Error in forward_channel_post: {e}", exc_info=True)


# ==================== Summary Generation ====================
async def generate_and_send_summary(context: ContextTypes.DEFAULT_TYPE):
    """
    Generate summary of unsummarized messages and send to target channel.
    """
    try:
        logger.info("="*60)
        logger.info("Starting summary generation...")
        logger.info("="*60)
        
        # Get unsummarized messages
        messages = db.get_unsummarized_messages()
        
        if not messages:
            logger.info("No new messages to summarize - skipping")
            return
        
        logger.info(f"Found {len(messages)} messages to summarize")
        
        # Extract text from messages
        message_texts = [msg["text"] for msg in messages]
        message_ids = [msg["id"] for msg in messages]
        
        # Generate prompt
        prompt = get_summary_prompt(message_texts, SUMMARY_FORMAT)
        logger.debug(f"Prompt length: {len(prompt)} characters")
        
        # Get summary from OpenAI
        logger.info("Requesting summary from OpenAI...")
        summary = openai_client.generate_summary(prompt)
        
        # Send summary to target channel
        header = f"📊 ملخص آخر ساعة ({len(messages)} رسالة) \n{'—' * 30}\n\n"
        full_message = header + summary
        
        await context.bot.send_message(chat_id=TARGET_CHANNEL_ID, text=full_message)
        logger.info("Summary sent successfully")
        
        # Mark messages as summarized
        db.mark_messages_as_summarized(message_ids)
        
        # Save summary to database
        db.save_summary(summary, len(messages))
        
        logger.info("="*60)
        logger.info("Summary generation complete!")
        logger.info("="*60)
        
    except Exception as e:
        logger.error(f"Error generating summary: {e}", exc_info=True)

async def schedule_summaries(application):
    """
    Schedule periodic summary generation.
    """
    logger.info(f"Summary scheduler started (interval: {SUMMARY_INTERVAL/3600} hours)")
    
    while True:
        await asyncio.sleep(SUMMARY_INTERVAL)
        logger.debug("Timer triggered - generating summary")
        # Create a mock context for the summary generation
        context = CallbackContext(application)
        await generate_and_send_summary(context)



# ==============================================
# ==================== Main ====================
# ==============================================
async def post_init(application):
    """
    Called after the application is initialized.
    Start the summary scheduler.
    """
    asyncio.create_task(schedule_summaries(application))

def main():
    """Main entry point for the bot."""
    logger.info("="*60)
    logger.info("Starting Telegram Summarizer Bot")
    logger.info("="*60)
    logger.info(f"Source Channel: {SOURCE_CHANNEL_ID}")
    logger.info(f"Target Channel: {TARGET_CHANNEL_ID}")
    logger.info(f"Summary Format: {SUMMARY_FORMAT}")
    logger.info(f"Summary Interval: {SUMMARY_INTERVAL/3600} hours")
    logger.info("="*60)
    
    try:
        # Build application
        app = ApplicationBuilder().token(BOT_TOKEN).post_init(post_init).build()
        
        # Add message handler
        app.add_handler(MessageHandler(filters.ChatType.CHANNEL, forward_channel_post))
        
        logger.info("Bot is running... Press Ctrl+C to stop")
        
        # Run bot
        app.run_polling()
        
    except KeyboardInterrupt:
        logger.info("Bot stopped by user")
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
    finally:
        db.close()
        logger.info("Bot shutdown complete")


if __name__ == "__main__":
    main()