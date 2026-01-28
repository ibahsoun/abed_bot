import re
import yaml
import logging
from logging.handlers import RotatingFileHandler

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
                found_countries.append(country)
                found_keywords.append(kw)
                break # Move to next country once found

    # Check Regions
    for region, region_items in config['categories']['regions'].items():
        keywords = region_items['keywords']
        for kw in keywords:
            # print(kw)
            if re.search(rf'\b{kw}\b', text, re.IGNORECASE):
                found_regions.append(region)
                found_keywords.append(kw)
                break

    # Return None if nothing found, else return data
    if not found_countries and not found_regions:
        return None, None, None
        
    return found_countries, found_regions, list(set(found_keywords))