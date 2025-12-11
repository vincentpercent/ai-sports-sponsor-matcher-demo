from datetime import datetime, timedelta
from typing import List
from .search import web_search
from .models import NewsItem
from .config import settings

# Базовый набор авторитетных источников (можно расширять)
NEWS_SOURCES = [
    "РБК", "Ведомости", "Коммерсантъ", "Forbes Russia",
    "ТАСС", "Интерфакс", "Sport-Express", "Чемпионат"
]

def fetch_news(company: str, days: int | None = None) -> List[NewsItem]:
    """
    Ищет новости о компании в списке NEWS_SOURCES.
    Возвращает список NewsItem (без жёсткого парсинга дат, т.к. страницы разные).
    """
    cutoff = datetime.utcnow() - timedelta(days=days or settings.NEWS_DAYS)
    items: list[NewsItem] = []

    if not company:
        return items

    for src in NEWS_SOURCES:
        q = f"{company} новости {src}"
        results = web_search(q, limit=6) or []
        for r in results:
            title = r.get("title", "").strip()
            url = r.get("url", "").strip()
            if title and url:
                items.append(NewsItem(title=title, url=url))

    # Удаляем дубликаты по заголовку (грубая нормализация)
    unique: dict[str, NewsItem] = {}
    for it in items:
        key = it.title.lower()
        if key not in unique:
            unique[key] = it

    # Срез до разумного числа новостей
    return list(unique.values())[:12]
