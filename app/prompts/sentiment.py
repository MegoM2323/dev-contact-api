"""Промпты для AI-анализа обращений. Вынесены отдельно для удобства правки и версионирования."""

# Категории обращений, по которым классифицируется комментарий пользователя.
CATEGORIES = ["question", "feedback", "bug_report", "collaboration", "spam", "other"]

SENTIMENTS = ["positive", "neutral", "negative"]

SYSTEM_PROMPT = (
    "Ты анализируешь обращения, приходящие через форму обратной связи на лендинге "
    "разработчика. Определи тональность и тип обращения. Отвечай строго в JSON."
)


def build_user_prompt(comment: str) -> str:
    """Собирает пользовательский промпт для анализа конкретного комментария."""
    return (
        "Проанализируй комментарий из формы обратной связи.\n"
        f"Допустимые тональности: {', '.join(SENTIMENTS)}.\n"
        f"Допустимые категории: {', '.join(CATEGORIES)}.\n\n"
        f"Комментарий:\n\"\"\"\n{comment}\n\"\"\"\n\n"
        "Верни JSON с полями: sentiment (одна из тональностей), "
        "category (одна из категорий), confidence (число от 0 до 1)."
    )


# JSON-схема для structured outputs Anthropic — гарантирует валидный разбор ответа.
RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "sentiment": {"type": "string", "enum": SENTIMENTS},
        "category": {"type": "string", "enum": CATEGORIES},
        "confidence": {"type": "number"},
    },
    "required": ["sentiment", "category", "confidence"],
    "additionalProperties": False,
}
