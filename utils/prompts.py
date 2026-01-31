"""
Prompts for OpenAI summarization.
Each format provides a different style of summary.
"""
from typing import List
from utils.helpers import load_prompts

SYSTEM_PROMPT = "أنت خبير في تلخيص الأخبار العربية بأسلوب صحفي دقيق وميجز."


def get_summary_prompt(texts: List[str], format_type: str) -> str:
    """
    Injects news messages into the predefined Arabic templates.
    """
    # 1. Join all message texts with a clean separator
    combined_news = "\n---\n".join(texts)
    
    # 2. Get the specific template from your SUMMARY_PROMPTS
    # Defaulting to 'bullet_points' if the format_type is missing or invalid
    prompts = load_prompts()
    template = prompts['summary_prompts'][format_type]

    # 3. Use the .format() method to inject the messages into your {messages} placeholder
    final_prompt = template.format(messages=combined_news)
    
    return final_prompt