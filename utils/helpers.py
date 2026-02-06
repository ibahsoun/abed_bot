import os
import re
import yaml
import logging
from logging.handlers import RotatingFileHandler

# Paths relative to project root (directory containing app.py / main.py)
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_FILE = os.path.join(_ROOT, "config.yaml")
PROMPTS_FILE = os.path.join(_ROOT, "prompts.yaml")
# ==================== Configuration ====================
def load_config():
    """Load configuration from YAML file."""
    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)

def save_config(cfg):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        yaml.safe_dump(cfg, f, allow_unicode=True, sort_keys=False)


def get_database_config():
    """Database config: use DATABASE_URL env if set, else config.yaml database section."""
    url = os.environ.get("DATABASE_URL", "").strip()
    if url:
        return {"url": url}
    cfg = load_config()
    return cfg.get("database", {"path": "bot_data.db"})

def load_prompts():
    try:
        with open(PROMPTS_FILE, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    except FileNotFoundError:
        return {}

def save_prompts(prompts):
    with open(PROMPTS_FILE, "w", encoding="utf-8") as f:
        yaml.safe_dump(prompts, f, allow_unicode=True)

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

def stream_logs(pipe, pipe_name):
    for line in iter(pipe.readline, ''):
        print(f"[BOT {pipe_name}] {line}", end='')
    pipe.close()

# ==================== Categorizer ====================
def categorizer(text):
    with open('config.yaml', 'r', encoding="utf-8") as f:
        config = yaml.safe_load(f)

    found_countries = []
    found_regions = []
    found_keywords = []

    # Check Countries
    for country, country_items in config['categories']['countries'].items():
        keywords = country_items['keywords']
        for kw in keywords:
            # print(kw)
            if re.search(rf'\b{kw}\b', text, re.IGNORECASE):
                if country not in found_countries:  # Avoid duplicates
                    found_countries.append(country)
                found_keywords.append(kw)
                # Continue checking other keywords for this country instead of breaking

    # Check Regions
    for region, region_items in config['categories']['regions'].items():
        keywords = region_items['keywords']
        for kw in keywords:
            # print(kw)
            if re.search(rf'\b{kw}\b', text, re.IGNORECASE):
                if region not in found_regions:  # Avoid duplicates
                    found_regions.append(region)
                found_keywords.append(kw)
                # Continue checking other keywords for this region instead of breaking

    # Return None if nothing found, else return data
    if not found_countries and not found_regions:
        return None, None, None
        
    return found_countries, found_regions, list(set(found_keywords))