"""
Prompts for OpenAI summarization.
Each format provides a different style of summary.
"""

# SYSTEM_PROMPT = "You are an expert arabic news summarizer"

# SUMMARY_FORMATS = {
#     "bullet_points": """You are a Arabic news summarizer. Analyze the following messages from a news channel and create a concise summary.

# Messages:
# {messages}

# Provide a summary in bullet points format:
# • Main topic 1
# • Main topic 2
# • Main topic 3

# Make it all in arabic.
# Keep it concise and focus on the most important information.""",

#     "structured": """You are a Arabic news summarizer. Analyze the following messages from a news channel and create a structured summary.

# Messages:
# {messages}

# Provide a summary with the following structure:

# 📰 Top Stories:
# - [Main story 1]
# - [Main story 2]

# 💡 Key Points:
# - [Key point 1]
# - [Key point 2]

# 🔔 Notable Mentions:
# - [Other important info]

# Make it all in arabic.
# Keep it clear and organized.""",

#     "brief": """You are a Arabic news summarizer. Analyze the following messages from a news channel and create a brief arabic summary.

# Messages:
# {messages}

# Provide a 2-3 sentence summary capturing the essence of the most important news. Be extremely concise.""",

#     "detailed": """You are a Arabic news summarizer. Analyze the following messages from a news channel and create a detailed summary.

# Messages:
# {messages}

# Provide a comprehensive summary that covers:
# 1. Main news stories with context
# 2. Important developments and updates
# 3. Key takeaways

# Structure your summary in clear arabic paragraphs. Be thorough but organized."""
# }

SYSTEM_PROMPT = "أنت خبير في تلخيص الأخبار العربية بأسلوب صحفي دقيق وميجز."

SUMMARY_FORMATS = {
    "bullet_points": """أنت محرر إخباري محترف. قم بتحليل الرسائل التالية من القناة الإخبارية وقدم ملخصاً موجزاً.

الرسائل:
{messages}

المطلوب: تقديم الملخص في شكل نقاط (bullet points):
• [الموضوع الرئيسي الأول]
• [الموضوع الرئيسي الثاني]
• [الموضوع الرئيسي الثالث]

يجب أن يكون المحتوى باللغة العربية، موجزاً، ويركز فقط على المعلومات الأكثر أهمية.""",

    "structured": """أنت محرر إخباري خبير. قم بتحليل الرسائل التالية من القناة الإخبارية ونظمها في ملخص هيكلي.

الرسائل:
{messages}

المطلوب: تنظيم الملخص وفق الهيكل التالي:

📰 أهم العناوين:
- [الخبر الرئيسي الأول]
- [الخبر الرئيسي الثاني]

💡 نقاط جوهرية:
- [نقطة رئيسية 1]
- [نقطة رئيسية 2]

🔔 إشارات هامة:
- [معلومات إضافية ذات قيمة]

يجب أن يكون الملخص باللغة العربية، واضحاً ومنظماً للغاية.""",

    "brief": """أنت محرر إخباري موجز. قم بتحليل الرسائل التالية وقدم ملخصاً قصيراً باللغة العربية.

الرسائل:
{messages}

المطلوب: تقديم ملخص في جملتين أو ثلاث فقط تلخص جوهر الأخبار. كن شديد الاختصار.""",

    "detailed": """أنت محلل إخباري مفصل. قم بتحليل الرسائل التالية من القناة الإخبارية وقدم تقريراً شاملاً.

الرسائل:
{messages}

المطلوب: تقديم ملخص وافٍ يغطي:
1. القصص الإخبارية الرئيسية مع سياقها.
2. التطورات والتحديثات الهامة.
3. أهم النتائج أو الاستنتاجات.

اكتب الملخص في فقرات عربية واضحة. كن دقيقاً ومنظماً في عرض التفاصيل."""
}

def get_summary_prompt(messages: list, format_type: str = "bullet_points") -> str:
    """
    Get the appropriate prompt for summarization.
    
    Args:
        messages: List of message texts to summarize
        format_type: Type of summary format (bullet_points, structured, brief, detailed)
    
    Returns:
        Formatted prompt string
    """
    # Combine messages into a single text
    messages_text = "\n".join([f"- {msg}" for msg in messages])
    # Get the template for the specified format
    template = SUMMARY_FORMATS.get(format_type, SUMMARY_FORMATS["bullet_points"])

    # Format the template with messages
    return template.format(messages=messages_text)
