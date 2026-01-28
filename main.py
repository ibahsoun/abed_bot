"""
Telegram bot that generates hourly summaries using OpenAI.
"""
import os
import sys

import asyncio, yaml
from collections import defaultdict

from utils.database import Database
from utils.openai_client import OpenAIClient
from utils.prompts import get_summary_prompt
from utils.helpers import load_config, setup_logging, categorizer

from apscheduler.triggers.cron import CronTrigger
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from telegram import Update
from telegram.ext import CallbackContext, ApplicationBuilder, MessageHandler, filters, ContextTypes


# ==================== UTF-8 Config ====================
# Force UTF-8 encoding on Windows to handle Arabic/emoji text
if sys.platform == 'win32':
    os.environ['PYTHONIOENCODING'] = 'utf-8'
    # Reconfigure stdout/stderr to use UTF-8
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    if hasattr(sys.stderr, 'reconfigure'):
        sys.stderr.reconfigure(encoding='utf-8')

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


# ==================== Message Handler ====================
async def read_channel_messages(update: Update, context: ContextTypes.DEFAULT_TYPE):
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
        
        # Categorization Logic
        countries, regions, keywords = categorizer(text)

        # Save to database 
        message_id = db.add_message(
            channel_id=channel_id, 
            text=text, 
            countries=countries, 
            regions=regions, 
            keywords=keywords
        )
        logger.info(f"[INFO] Message saved to DB (ID: {message_id})")
        
        # Forward to target channel
        # try:
        #     await context.bot.send_message(chat_id=TARGET_CHANNEL_ID, text=text)
        #     logger.info("[INFO] Message forwarded successfully")
        # except Exception as e:
        #     logger.error(f"[ERROR] Error forwarding message: {e}")
    
    except Exception as e:
        logger.error(f"Error in read_channel_messages: {e}", exc_info=True)

# ==================== Summary Handler ====================
async def generate_and_send_summary(context: ContextTypes.DEFAULT_TYPE):
    schedule_type = context.job.data  # 'hourly' or 'daily'
    try:
        with open('config.yaml', 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)

        messages = db.get_messages_for_schedule(schedule_type)
        if not messages:
            logger.info(f"No messages to summarize for {schedule_type}")
            return

        # Merge countries + regions
        all_configs = {**config['categories']['countries'], **config['categories']['regions']}
        active_entities = {
            k: v for k, v in all_configs.items()
            if v['enabled'] and v['schedule']['type'] == schedule_type
        }

        # Categorize messages by entity
        entity_messages = defaultdict(list)
        for msg in messages:
            msg_tags = []
            if msg['countries']:
                msg_tags.extend(msg['countries'].split(','))
            if msg['regions']:
                msg_tags.extend(msg['regions'].split(','))
            for tag in msg_tags:
                if tag in active_entities:
                    entity_messages[tag].append(msg)

        if not entity_messages:
            logger.info(f"No messages matched active entities for {schedule_type}")
            return

        # Group entities by combine_with
        combined_groups = defaultdict(list)
        individual_entities = []

        for entity, msgs in entity_messages.items():
            combine_group = active_entities[entity].get("combine_with")
            if combine_group:
                # Ensure schedule time matches across combined group
                combined_groups[combine_group].append(entity)
            else:
                individual_entities.append(entity)

        # ================= Send combined summaries =================
        for group_name, entities in combined_groups.items():
            combined_texts = []
            for entity in entities:
                combined_texts.extend([m['text'] for m in entity_messages[entity]])
            if not combined_texts:
                continue

            # Use the format of the first entity in the group
            entity_format = active_entities[entities[0]].get("format", "bullet_points")
            prompt = get_summary_prompt(combined_texts, entity_format)
            summary_part = openai_client.generate_summary(prompt)

            # Create emoji + header from first entity
            emoji = "📍" if entities[0] in config['categories']['countries'] else "🌍"
            header_text = f"{emoji} **{group_name.upper()}** ({entity_format})"
            await context.bot.send_message(
                chat_id=TARGET_CHANNEL_ID,
                text=f"{header_text}\n{'—'*20}\n\n{summary_part}",
                parse_mode="Markdown"
            )
            # Mark all messages in this group as summarized
            group_msg_ids = [m['id'] for entity in entities for m in entity_messages[entity]]
            db.mark_as_summarized(group_msg_ids, schedule_type)
            logger.info(f"Combined summary sent for group '{group_name}'")

        # ================= Send individual summaries =================
        for entity in individual_entities:
            texts = [m['text'] for m in entity_messages[entity]]
            if not texts:
                continue
            entity_format = active_entities[entity].get("format", "bullet_points")
            prompt = get_summary_prompt(texts, entity_format)
            summary_part = openai_client.generate_summary(prompt)
            emoji = "📍" if entity in config['categories']['countries'] else "🌍"
            header_text = f"{emoji} **{entity.upper()}** ({entity_format})"
            await context.bot.send_message(
                chat_id=TARGET_CHANNEL_ID,
                text=f"{header_text}\n{'—'*20}\n\n{summary_part}",
                parse_mode="Markdown"
            )
            entity_msg_ids = [m['id'] for m in entity_messages[entity]]
            db.mark_as_summarized(entity_msg_ids, schedule_type)
            logger.info(f"Summary sent for '{entity}' (individual)")

    except Exception as e:
        logger.error(f"Critical error in {schedule_type} summary: {e}", exc_info=True)

async def trigger_summary(application, schedule_type):
    logger.info(f"APScheduler triggering {schedule_type} summary...")
    context = CallbackContext(application)
    context.job = type('obj', (object,), {'data': schedule_type})()
    await generate_and_send_summary(context)

async def schedule_summaries(application):
    """
    Production-ready scheduler using APScheduler.
    """
    scheduler = AsyncIOScheduler()  

    jobs = [
        # ("hourly", CronTrigger(minute=0)),
        # ("daily", CronTrigger(hour=0, minute=5)),
        ("minute", CronTrigger(minute="*")),  # testing
    ]

    for schedule_type, trigger in jobs:
        scheduler.add_job(
            trigger_summary,
            trigger,
            args=[application, schedule_type],
            name=f"{schedule_type}_job"
        )

    scheduler.start()
    logger.info("APScheduler initialized and running.")

async def start_summarization(application):
    """
    Called after the application is initialized.
    Start the summary scheduler.
    """
    asyncio.create_task(schedule_summaries(application))

# ==============================================
# ================= Main =======================
# ==============================================
def main():
    """Main entry point for the bot."""
    logger.info("="*60)
    logger.info("Starting Telegram Summarizer Bot")
    logger.info("="*60)
    logger.info(f"Source Channel: {SOURCE_CHANNEL_ID}")
    logger.info(f"Target Channel: {TARGET_CHANNEL_ID}")
    logger.info("="*60)
    
    try:
        # Build application: post_init is what to do after initiliazation
        app = ApplicationBuilder().token(BOT_TOKEN).post_init(start_summarization).build()
        
        # Add message handler: tells bot what to do when a message arrives (in case we want from group not channel we change here)
        app.add_handler(MessageHandler(filters.ChatType.CHANNEL, read_channel_messages))
        
        logger.info("Bot is running... Press Ctrl+C to stop")
        
        # Run bot: starts the bot, listening for updates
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