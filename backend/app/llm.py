from openai import OpenAI, APIConnectionError, APITimeoutError, APIStatusError
from .config import settings

# Клиент с таймаутом
client = OpenAI(
    base_url=settings.OPENAI_BASE_URL,
    api_key=settings.OPENAI_API_KEY,
    timeout=30.0,  # сек.
)

MODEL = settings.OPENAI_MODEL

def generate_offer(prompt: str) -> str:
    """Генерирует текст письма-оффера; при сбое возвращает безопасный фолбэк."""
    try:
        resp = client.chat.completions.create(
            model=MODEL,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Ты — эксперт по B2B-спонсорству и маркетингу в спорте. "
                        "Пиши по-русски, деловым, лаконичным стилем. "
                        "Не выдумывай фактов — используй только переданный контекст."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.5,
            max_tokens=900,
        )
        return resp.choices[0].message.content or ""
    except (APIConnectionError, APITimeoutError, APIStatusError, Exception):
        # Фолбэк — короткое письмо по шаблону, чтобы не падать
        return (
            "Тема: Партнёрство по спортивным событиям РФ для вашей компании\n\n"
            "Добрый день! Мы развиваем платформу спортивных событий и помогаем брендам "
            "выходить в спонсорство без лишних рисков и затрат. "
            "Предложение: подобрать 2–3 релевантных события под ваш регион и целевую аудиторию, "
            "а также подготовить пакет активаций и KPI для оценки эффекта.\n\n"
            "Готовы обсудить на коротком звонке.\n\n"
            "С уважением,\n"
            "Команда платформы"
        )
