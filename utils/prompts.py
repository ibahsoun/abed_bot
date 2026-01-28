"""
Prompts for OpenAI summarization.
Each format provides a different style of summary.
"""
from typing import List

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


def get_summary_prompt(texts: List[str], format_type: str) -> str:
    """
    Injects news messages into the predefined Arabic templates.
    """
    # 1. Join all message texts with a clean separator
    combined_news = "\n---\n".join(texts)
    
    # 2. Get the specific template from your SUMMARY_FORMATS
    # Defaulting to 'bullet_points' if the format_type is missing or invalid
    template = SUMMARY_FORMATS.get(format_type, SUMMARY_FORMATS["bullet_points"])
    
    # 3. Use the .format() method to inject the messages into your {messages} placeholder
    final_prompt = template.format(messages=combined_news)
    
    return final_prompt