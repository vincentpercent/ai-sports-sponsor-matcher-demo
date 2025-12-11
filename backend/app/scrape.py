import re
import httpx
from bs4 import BeautifulSoup
from urllib.parse import urljoin

def clean_text(html: str) -> str:
    """Очистка HTML от навигации и мусора, оставляем только основной текст."""
    soup = BeautifulSoup(html, "html.parser")

    # Удаляем ненужные секции
    for tag in soup(["script", "style", "nav", "footer", "header", "noscript", "form", "iframe", "aside"]):
        tag.decompose()

    # Удаляем меню, хлебные крошки и повторяющиеся ссылки
    for div in soup.find_all("div"):
        if div.get("class") and any(cls.lower() in str(div.get("class")).lower() for cls in ["menu", "nav", "footer", "breadcrumbs", "cookie", "subscribe"]):
            div.decompose()

    # Собираем видимый текст
    text_parts = []
    for el in soup.find_all(["h1", "h2", "h3", "p", "article", "section"]):
        t = el.get_text(" ", strip=True)
        if t and len(t) > 30:
            text_parts.append(t)

    text = " ".join(text_parts)
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"([a-zA-Zа-яА-Я])(\|)", r"\1 |", text)
    text = re.sub(r"\b(Главная|О компании|Контакты|Новости|Меню|Политика конфиденциальности)\b", "", text, flags=re.I)
    text = re.sub(r"\s{2,}", " ", text)

    # Убираем дубли слов (часто меню повторяется)
    words = text.split()
    seen = set()
    result = []
    for w in words:
        if w not in seen:
            result.append(w)
            if len(result) > 2000:
                break
        seen.add(w)
    return " ".join(result).strip()


def crawl_site(url: str, limit_pages: int = 3) -> dict:
    """Мини-краулер: возвращает {url: {text: str}}"""
    if not url:
        return {}

    urls = [url]
    visited = set()
    result = {}

    client = httpx.Client(follow_redirects=True, timeout=10)

    try:
        for u in urls[:limit_pages]:
            if u in visited:
                continue
            visited.add(u)
            try:
                resp = client.get(u)
                if resp.status_code != 200 or "text/html" not in resp.headers.get("content-type", ""):
                    continue
                text = clean_text(resp.text)
                if text:
                    result[u] = {"text": text}
                # Парсим ссылки для обхода (только внутри домена)
                soup = BeautifulSoup(resp.text, "html.parser")
                links = [a.get("href") for a in soup.find_all("a", href=True)]
                for l in links:
                    full = urljoin(url, l)
                    if full.startswith(url) and full not in visited and len(urls) < limit_pages:
                        urls.append(full)
            except Exception:
                continue
    finally:
        client.close()

    return result
