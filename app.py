import os
import sys
import signal
import threading
import subprocess


from utils.helpers import load_config, save_config, get_database_config, load_prompts, save_prompts, stream_logs
from utils.database import Database

from fastapi import FastAPI, Body
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

PID_FILE = "bot.pid"
db = Database(get_database_config())
app = FastAPI(title="Telegram Bot Admin")
bot_process: subprocess.Popen | None = None
bot_lock = threading.Lock()  # Prevent race conditions

# Serve static HTML/JS/CSS
app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/")
def main_page():
    return FileResponse("static/index.html")

@app.get("/prompts")
def prompts_page():
    return FileResponse("static/prompts.html")

@app.get("/rules")
def rules_page():
    return FileResponse("static/message_rules.html")

@app.get("/data")
def data_page():
    return FileResponse("static/data.html")

# ------------------ API ------------------
@app.get("/api/data/counts")
def api_data_counts():
    return db.get_counts()

@app.get("/api/messages")
def api_messages(limit: int = 100, offset: int = 0):
    return db.get_recent_messages(limit=limit, offset=offset)

@app.get("/api/summaries")
def api_summaries(limit: int = 100, offset: int = 0):
    return db.get_recent_summaries(limit=limit, offset=offset)

# ------------------ API ------------------
@app.get("/api/config")
def get_config():
    return load_config()

@app.post("/api/bot/enable")
def enable_bot():
    global bot_process

    with bot_lock:
        if bot_process and bot_process.poll() is None:
            return {"status": "Bot already running"}

        try:
            bot_process = subprocess.Popen(
                [sys.executable, "main.py"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                bufsize=1,
                universal_newlines=True
            )

            threading.Thread(target=stream_logs, args=(bot_process.stdout, "OUT"), daemon=True).start()
            threading.Thread(target=stream_logs, args=(bot_process.stderr, "OUT"), daemon=True).start()

            return {"status": "Bot started"}

        except Exception as e:
            bot_process = None
            return {"status": "error", "message": str(e)}

@app.post("/api/bot/disable")
def disable_bot():
    global bot_process
    with bot_lock:
        if not bot_process or bot_process.poll() is not None:
            # Save runtime status
            cfg = load_config()
            cfg.setdefault("runtime", {})["bot_enabled"] = False
            save_config(cfg)
            return {"status": "Bot is not running"}

        try:
            if os.name == "nt":
                # Windows
                bot_process.terminate()
            else:
                # Unix/Linux
                os.killpg(os.getpgid(bot_process.pid), signal.SIGTERM)

            bot_process.wait(timeout=10)
            bot_process = None

            # Save runtime status
            cfg = load_config()
            cfg.setdefault("runtime", {})["bot_enabled"] = False
            save_config(cfg)

            return {"status": "Bot stopped"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

@app.post("/api/category/toggle")
def toggle_category(
    group: str = Body(...),
    name: str = Body(...),
    enabled: bool = Body(...)
):
    cfg = load_config()
    cfg["categories"][group][name]["enabled"] = enabled
    save_config(cfg)
    return {"status": "ok", "group": group, "name": name, "enabled": enabled}

@app.post("/api/category/schedule/update")
def update_schedule(data: dict = Body(...)):
    """Update category schedule"""
    group = data.get("group")
    name = data.get("name")
    schedule_type = data.get("type")
    minute = data.get("minute")
    hour = data.get("hour")
    
    cfg = load_config()

    sched = {"type": schedule_type}

    if schedule_type == "minute":
        sched["minute"] = minute if minute is not None else 0

    elif schedule_type == "hourly":
        sched["minute"] = minute if minute is not None else 0

    elif schedule_type == "daily":
        sched["hour"] = hour if hour is not None else 0
        sched["minute"] = minute if minute is not None else 0

    cfg["categories"][group][name]["schedule"] = sched
    save_config(cfg)

    return {"status": "updated", "schedule": sched}

@app.post("/api/scheduler/reload")
def reload_scheduler():
    # simple signal — bot already running
    with open("reload.flag", "w") as f:
        f.write("reload")
    return {"status": "scheduler_reload_requested"}


@app.post("/api/bot/reload")
def reload_bot():
    """Signal the running bot to reload configuration and scheduler."""
    with open("reload.flag", "w") as f:
        f.write("reload")
    return {"status": "bot_reload_requested"}

@app.post("/api/category/update")
def update_category(data: dict = Body(...)):
    """Update category keywords and format"""
    group = data.get("group")
    name = data.get("name")
    keywords = data.get("keywords", [])
    format_type = data.get("format")
    
    if not group or not name or format_type is None:
        return {"status": "error", "message": "Missing required fields"}
    
    cfg = load_config()
    
    # Check if category exists
    if group not in cfg["categories"] or name not in cfg["categories"][group]:
        return {"status": "error", "message": f"Category {group}/{name} not found"}
    
    # Update the category
    cfg["categories"][group][name]["keywords"] = keywords
    cfg["categories"][group][name]["format"] = format_type
    
    save_config(cfg)
    return {"status": "updated", "group": group, "name": name}

@app.post("/api/category/header/update")
def update_category_header(data: dict = Body(...)):
    """Update category summary header"""
    group = data.get("group")
    name = data.get("name")
    header = data.get("header", "")
    
    if not group or not name:
        return {"status": "error", "message": "Missing group or name"}
    
    cfg = load_config()
    
    # Check if category exists
    if group not in cfg["categories"] or name not in cfg["categories"][group]:
        return {"status": "error", "message": f"Category {group}/{name} not found"}
    
    # Update the header
    cfg["categories"][group][name]["header"] = header
    
    save_config(cfg)
    return {"status": "updated", "group": group, "name": name, "header": header}

@app.post("/api/category/add")
def add_category(data: dict = Body(...)):
    """Add a new country or region"""
    group = data["group"]  # "countries" or "regions"
    name = data["name"]
    
    cfg = load_config()
    
    # Check if already exists
    if name in cfg["categories"][group]:
        return {"status": "error", "message": "Category already exists"}
    
    # Create new category with defaults
    cfg["categories"][group][name] = {
        "enabled": False,  # Default to disabled
        "keywords": data.get("keywords", []),
        "format": data.get("format", "bullet_points"),
        "schedule": data.get("schedule", {
            "type": "hourly",
            "minute": 0
        })
    }
    
    save_config(cfg)
    return {"status": "ok", "name": name}

@app.post("/api/category/delete")
def delete_category(data: dict = Body(...)):
    """Delete a country or region"""
    group = data["group"]
    name = data["name"]
    
    cfg = load_config()
    
    if name in cfg["categories"][group]:
        del cfg["categories"][group][name]
        save_config(cfg)
        return {"status": "ok"}
    
    return {"status": "error", "message": "Category not found"}

@app.post("/api/category/rename")
def rename_category(data: dict = Body(...)):
    """Rename a country or region"""
    group = data["group"]
    old_name = data["old_name"]
    new_name = data["new_name"]
    
    cfg = load_config()
    
    # Check if old exists and new doesn't
    if old_name not in cfg["categories"][group]:
        return {"status": "error", "message": "Category not found"}
    
    if new_name in cfg["categories"][group]:
        return {"status": "error", "message": "New name already exists"}
    
    # Copy data to new name and delete old
    cfg["categories"][group][new_name] = cfg["categories"][group][old_name]
    del cfg["categories"][group][old_name]
    
    save_config(cfg)
    return {"status": "ok", "old_name": old_name, "new_name": new_name}

@app.post("/api/telegram/update")
def update_telegram(data: dict = Body(...)):
    """Update telegram channel IDs from JSON body.

    Expects: { "source_channel_ids": [...], "target_channel_id": -100... }
    Also syncs to bots.default_bot so channel matching uses the same list.
    """
    cfg = load_config()

    source_ids = data.get("source_channel_ids")
    target_id = data.get("target_channel_id")

    if source_ids is None or target_id is None:
        return {"status": "error", "message": "Missing source_channel_ids or target_channel_id"}

    # Normalize target: channels must be negative in Telegram API
    target_id = int(target_id)
    if target_id > 0 and target_id > 1000000000:
        target_id = -target_id

    cfg.setdefault("telegram", {})["source_channel_ids"] = source_ids
    cfg["telegram"]["target_channel_id"] = target_id

    # Sync to default_bot so message matching uses the same source/target
    if "bots" in cfg and "default_bot" in cfg["bots"]:
        cfg["bots"]["default_bot"]["source_channel_ids"] = source_ids
        cfg["bots"]["default_bot"]["target_channel_id"] = target_id

    save_config(cfg)
    return {
        "status": "updated",
        "restart_required": True
    }

@app.get("/api/bots")
def list_bots():
    cfg = load_config()
    return cfg.get('bots', {})

@app.post("/api/bot/save")
def save_bot(data: dict = Body(...)):
    """Create or update a logical bot profile.

    Expects: { name, enabled, source_channel_ids, target_channel_id, bot_token (optional) }
    """
    name = data.get('name')
    if not name:
        return {"status": "error", "message": "Missing bot name"}

    cfg = load_config()
    bots = cfg.setdefault('bots', {})
    bots[name] = {
        'enabled': data.get('enabled', True),
        'source_channel_ids': data.get('source_channel_ids', []),
        'target_channel_id': data.get('target_channel_id'),
        'categories': data.get('categories')
    }
    if 'bot_token' in data:
        bots[name]['bot_token'] = data.get('bot_token')

    save_config(cfg)
    return {"status": "updated", "name": name}


@app.post("/api/bot/delete")
def delete_bot(data: dict = Body(...)):
    name = data.get('name')
    if not name:
        return {"status": "error", "message": "Missing bot name"}
    cfg = load_config()
    bots = cfg.get('bots', {})
    if name in bots:
        del bots[name]
        save_config(cfg)
        return {"status": "ok"}
    return {"status": "error", "message": "Bot not found"}

@app.post("/api/category/schedule/update")
def update_schedule(
    group: str,
    name: str,
    type: str,
    minute: int | None = None,
    hour: int | None = None
):
    cfg = load_config()

    sched = {"type": type}

    if type == "minute":
        sched["minute"] = minute or 0

    elif type == "hourly":
        sched["minute"] = minute or 0

    elif type == "daily":
        sched["hour"] = hour or 0
        sched["minute"] = minute or 0

    cfg["categories"][group][name]["schedule"] = sched
    save_config(cfg)

    return {"status": "updated", "schedule": sched}

# ------------------ Prompts ------------------

@app.get("/api/prompts")
def get_all_prompts():
    """Get all summary prompts from prompts yaml"""
    prompts = load_prompts()
    return prompts.get("summary_prompts", {})

@app.post("/api/prompts/update")
def update_prompt(data: dict = Body(...)):
    """Update or add a prompt"""
    key = data["key"]
    text = data["text"]
    prompts = load_prompts()
    prompts.setdefault("summary_prompts", {})[key] = text
    save_prompts(prompts)
    return {"status": "ok", "key": key}

@app.post("/api/prompts/delete")
def delete_prompt(data: dict = Body(...)):
    """Delete a prompt"""
    key = data["key"]
    prompts = load_prompts()
    if "summary_prompts" in prompts and key in prompts["summary_prompts"]:
        del prompts["summary_prompts"][key]
        save_prompts(prompts)
    return {"status": "ok"}


# ------------------ Message Rules ------------------
@app.get("/api/rules")
def get_rules():
    cfg = load_config()
    return cfg.get('rules', {"remove": [], "replace": []})

@app.post("/api/rules/update")
def update_rules(data: dict = Body(...)):
    """Update message processing rules in config.yaml

    Expects: { remove: [keywords], replace: [{match, replace_with}, ...] }
    """
    cfg = load_config()
    cfg['rules'] = data
    save_config(cfg)
    return {"status": "updated"}

