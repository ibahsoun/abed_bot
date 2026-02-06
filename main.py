"""
Telegram bot that generates hourly summaries using OpenAI.
"""
import os
import re
import sys

import asyncio
from collections import defaultdict

from utils.database import Database
from utils.openai_client import OpenAIClient
from utils.gemini_client import GeminiClient
from utils.prompts import get_summary_prompt
from utils.helpers import load_config, get_database_config, setup_logging, categorizer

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

# Initialize components (DATABASE_URL env overrides config.yaml)
db = Database(get_database_config())
if not config.get("gemini"):
    llm_client = OpenAIClient(
        api_key=config["openai"]["api_key"],
        model=config["openai"]["model"],
        max_tokens=config["openai"]["max_tokens"],
        temperature=config["openai"]["temperature"]
    )
else:
    llm_client = GeminiClient(
        api_key=config["gemini"]["api_key"],
        model=config["gemini"].get("model"))

# Telegram settings
BOT_TOKEN = config["telegram"]["bot_token"]
SOURCE_CHANNEL_IDs = config["telegram"]["source_channel_ids"]
TARGET_CHANNEL_ID = config["telegram"]["target_channel_id"]
SCHEDULER = None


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
        
        # Load latest config and respect runtime toggle and channel settings
        current_cfg = load_config()
        # if not current_cfg.get("runtime", {}).get("bot_enabled", True):
        #     logger.debug("Bot disabled in runtime config — skipping message processing")
        #     return

        # Determine matching bot profiles for this incoming channel
        bots_cfg = current_cfg.get('bots')
        matching_bots = []
        if bots_cfg:
            for bname, bcfg in bots_cfg.items():
                src_ids = bcfg.get('source_channel_ids', [])
                if channel_id in src_ids:
                    matching_bots.append(bname)
        else:
            # legacy single-bot config
            legacy_src = current_cfg.get("telegram", {}).get("source_channel_ids", SOURCE_CHANNEL_IDs)
            if channel_id in legacy_src:
                matching_bots.append('default')

        if not matching_bots:
            logger.debug(f"Skipping - not from source channel \n(received:{channel_id} , expected any of configured sources)")
            return
        
        # Extract text
        text = update.channel_post.text if update.channel_post.text else update.channel_post.caption
        
        if not text:
            logger.warning("No text found in channel post - skipping")
            return

        # Apply Message Rules (remove/replace) before categorization
        original_text = text
        rules = current_cfg.get('rules', {}) or {}

        # Remove rules: discard message if any remove keyword matches
        for kw in rules.get('remove', []):
            try:
                if re.search(rf"\b{re.escape(kw)}\b", text, re.IGNORECASE):
                    logger.info(f"Message discarded by remove rule: {kw}")
                    return
            except re.error:
                # fallback simple contains
                if kw in text:
                    logger.info(f"Message discarded by remove rule (contains): {kw}")
                    return

        # Replace rules: apply replacements to text
        replaced_text = text
        for rule in rules.get('replace', []):
            match = rule.get('match')
            repl = rule.get('replace_with', '')
            if not match:
                continue
            try:
                replaced_text = re.sub(rf"\b{re.escape(match)}\b", repl, replaced_text, flags=re.IGNORECASE)
            except re.error:
                replaced_text = replaced_text.replace(match, repl)

        # Categorization should use the replaced text (so summaries reflect replacements)
        countries, regions, keywords = categorizer(replaced_text)

        # ===== TEMP DEBUG =====
        # logger.info(f"[DEBUG] matching_bots: {matching_bots}")
        # logger.info(f"[DEBUG] extracted text: {text[:100]}")
        # logger.info(f"[DEBUG] rules: {rules}")
        # logger.info(f"[DEBUG] replaced_text: {replaced_text[:100]}")
        # logger.info(f"[DEBUG] categorizer result — countries: {countries}, regions: {regions}, keywords: {keywords}")
        # ===== END DEBUG =====

        # Save to database once per matching bot (so each bot has its own message rows)
        for bot_name in matching_bots:
            message_id = db.add_message(
                channel_id=channel_id,
                text=replaced_text,
                countries=countries,
                regions=regions,
                keywords=keywords,
                bot_name=bot_name,
                original_text=original_text,
                replaced_text=replaced_text
            )
            logger.info(f"[INFO] Message saved to DB for bot '{bot_name}' (ID: {message_id})")
        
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
    # context.job.data is expected to be a dict: { 'schedule_type': str, 'bot_name': str }
    job_data = context.job.data if hasattr(context.job, 'data') else context.job.data
    if isinstance(job_data, dict):
        schedule_type = job_data.get('schedule_type')
        bot_name = job_data.get('bot_name')
    else:
        schedule_type = job_data
        bot_name = None

    try:
        config = load_config()

        messages = db.get_messages_for_schedule(schedule_type, bot_name)
        if not messages or len(messages) < config['settings']['min_messages_to_summarize']:
            logger.info(f"No messages to summarize for {schedule_type} (bot={bot_name})")
            return

        # Merge countries + regions
        all_configs = {**config['categories']['countries'], **config['categories']['regions']}
        active_entities = {
            k: v for k, v in all_configs.items()
            if v['enabled'] and v['schedule']['type'] == schedule_type
        }

        # If this job is for a specific bot, restrict entities to bot's categories if configured
        if bot_name:
            bot_cfg = config.get('bots', {}).get(bot_name, {})
            bot_cats = bot_cfg.get('categories') if bot_cfg else None
            if bot_cats:
                allowed = set((bot_cats.get('countries') or []) + (bot_cats.get('regions') or []))
                active_entities = {k: v for k, v in active_entities.items() if k in allowed}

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

        # Collect all message IDs to mark as summarized at the end
        all_summarized_msg_ids = set()

        # Determine target channel for this bot (used for all summaries)
        bot_cfg = config.get('bots', {}).get(bot_name, {}) if bot_name else {}
        target_chat = bot_cfg.get('target_channel_id') or TARGET_CHANNEL_ID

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
            summary_part = llm_client.generate_summary(prompt)

            # Create emoji + header from first entity
            emoji = "📍" if entities[0] in config['categories']['countries'] else "🌍"
            header_text = active_entities[entities[0]].get("header") or f"{emoji} **{group_name.upper()}** ({entity_format})"
            await context.bot.send_message(
                chat_id=target_chat,
                text=f"{header_text}\n{'—'*20}\n\n{summary_part}",
                parse_mode="Markdown"
            )
            # Collect message IDs from this group
            group_msg_ids = [m['id'] for entity in entities for m in entity_messages[entity]]
            all_summarized_msg_ids.update(group_msg_ids)
            logger.info(f"Combined summary sent for group '{group_name}'")

        # ================= Send individual summaries =================
        for entity in individual_entities:
            texts = [m['text'] for m in entity_messages[entity]]
            if not texts:
                continue
            entity_format = active_entities[entity].get("format", "bullet_points")
            prompt = get_summary_prompt(texts, entity_format)
            summary_part = llm_client.generate_summary(prompt)
            emoji = "📍" if entity in config['categories']['countries'] else "🌍"
            header_text = active_entities[entity].get("header") or f"{emoji} **{entity.upper()}** ({entity_format})"
            await context.bot.send_message(
                chat_id=target_chat,
                text=f"{header_text}\n{'—'*20}\n\n{summary_part}",
                parse_mode="Markdown"
            )
            # Collect message IDs from this entity
            entity_msg_ids = [m['id'] for m in entity_messages[entity]]
            all_summarized_msg_ids.update(entity_msg_ids)
            logger.info(f"Summary sent for '{entity}' (individual)")

        # Mark all messages as summarized once at the end
        if all_summarized_msg_ids:
            db.mark_as_summarized(list(all_summarized_msg_ids), schedule_type)

    except Exception as e:
        logger.error(f"Critical error in {schedule_type} summary: {e}", exc_info=True)

async def trigger_summary(application, schedule_type, bot_name=None):
    logger.info(f"APScheduler triggering {schedule_type} summary for bot={bot_name}...")
    context = CallbackContext(application)
    context.job = type('obj', (object,), {'data': {'schedule_type': schedule_type, 'bot_name': bot_name}})()
    await generate_and_send_summary(context)

async def schedule_summaries(application):
    global SCHEDULER
    if SCHEDULER and SCHEDULER.running:
        SCHEDULER.remove_all_jobs()
    else:
        SCHEDULER = AsyncIOScheduler()
        SCHEDULER.start()
        logger.info(f"[DEBUG] Scheduled jobs: {SCHEDULER.get_jobs()}")

    config = load_config()

    bots_cfg = config.get('bots')
    logger.info(f"[DEBUG] bots_cfg: {bots_cfg}")
    if not bots_cfg:
        bots_cfg = {
            'default': {
                'enabled': True,
                'source_channel_ids': config.get('telegram', {}).get('source_channel_ids', SOURCE_CHANNEL_IDs),
                'target_channel_id': config.get('telegram', {}).get('target_channel_id', TARGET_CHANNEL_ID)
            }
        }

    for bot_name, bot in bots_cfg.items():
        if not bot.get('enabled', True):
            continue

        for group in ("countries", "regions"):
            for name, cfg in config["categories"][group].items():
                if not cfg["enabled"]:
                    continue
                bot_categories = bot.get('categories')
                if bot_categories and group in bot_categories:
                    allowed_names = bot_categories.get(group) or []
                    if allowed_names and name not in allowed_names:
                        continue

                schedule_config = cfg["schedule"].copy()
                summary_type = schedule_config.pop("type", "daily")

                try:
                    # Build appropriate trigger based on schedule type
                    if summary_type == "minute":
                        # Run every minute at second 0
                        trigger = CronTrigger(second=0)
                    elif summary_type == "hourly":
                        # Run hourly at the specified minute
                        minute = schedule_config.get("minute", 0)
                        trigger = CronTrigger(minute=minute)
                    elif summary_type == "daily":
                        # Run daily at specified hour and minute
                        hour = schedule_config.get("hour", 0)
                        minute = schedule_config.get("minute", 0)
                        trigger = CronTrigger(hour=hour, minute=minute)
                    else:
                        logger.error(f"Unknown schedule type: {summary_type}")
                        continue

                    SCHEDULER.add_job(
                        trigger_summary,
                        trigger,
                        args=[application, summary_type, bot_name],
                        name=f"{bot_name}:{group}:{name}"
                    )
                    logger.info(f"Scheduled {summary_type} summary for {bot_name}:{group}:{name}")
                except Exception as e:
                    logger.error(f"Failed to schedule {name} for bot {bot_name}: {e}", exc_info=True)   

async def scheduler_watcher(application):
    last_config = None
    while True:
        try:
            cfg = load_config()
            global SOURCE_CHANNEL_IDs, TARGET_CHANNEL_ID
            SOURCE_CHANNEL_IDs = cfg.get("telegram", {}).get("source_channel_ids", SOURCE_CHANNEL_IDs)
            TARGET_CHANNEL_ID = cfg.get("telegram", {}).get("target_channel_id", TARGET_CHANNEL_ID)

            # Only rebuild the scheduler if config actually changed
            if cfg != last_config:
                await schedule_summaries(application)
                last_config = cfg
                logger.info("Scheduler rebuilt — config change detected")
            
        except Exception:
            logger.exception("Failed to reload config during watcher")

        await asyncio.sleep(2)

async def start_summarization(application):
    """
    Called after the application is initialized.
    Start the summary scheduler.
    """
    # asyncio.create_task(schedule_summaries(application))
    asyncio.create_task(scheduler_watcher(application))


# ==============================================
# ================= Main =======================
# ==============================================
def start_summarizer_bot():
    """Main entry point for the bot."""
    logger.info("="*60)
    logger.info("Starting Telegram Summarizer Bot")
    logger.info("="*60)
    logger.info(f"Source Channels: {SOURCE_CHANNEL_IDs}")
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
    start_summarizer_bot()