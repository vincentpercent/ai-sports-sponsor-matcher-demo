import httpx
import backoff
from bs4 import BeautifulSoup
from urllib.parse import quote_plus
from .config import settings

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/123 Safari/537.36"
    )
}

# Прокси (если заданы в .env)
proxies = None
if settings.HTTP_PROXY or settings.HTTPS_PROXY:
    proxies = {
        "http://": settings.HTTP_PROXY or None,
        "https://": settings.HTTPS_PROXY or None,
    }

@backoff.on_exception(backoff.expo, (httpx.HTTPError,), max_tries=3)
def _get(url: str) -> httpx.Response:
    with httpx.Client(timeout=settings.REQUEST_TIMEOUT, headers=HEADERS, proxies=proxies, follow_redirects=True) as c:
        r = c.get(url)
        r.raise_for_status()
        return r

def _duckduckgo(q: str):
    # Лёгкая HTML-страница DDG
    url = f"https://duckduckgo.com/html/?q={quote_plus(q)}&kl={settings.SEARCH_REGION}-{settings.SEARCH_LANG}"
    r = _get(url)
    soup = BeautifulSoup(r.text, "lxml")
    out = []
    for a in soup.select("a.result__a"):
        href = a.get("href")
        title = a.get_text(strip=True)
        if href and title:
            out.append({"title": title, "url": href})
    return out

def _yandex(q: str):
    # Разметка Яндекса часто меняется — есть два селектора как fallback
    url = f"https://yandex.ru/search/?text={quote_plus(q)}&lr=225"
    r = _get(url)
    soup = BeautifulSoup(r.text, "lxml")
    out = []
    # Основной селектор (может меняться)
    for a in soup.select("a.Link.Link_theme_normal.OrganicTitle-Link"):
        href = a.get("href")
        title = a.get_text(strip=True)
        if href and title:
            out.append({"title": title, "url": href})
    # Резервный селектор
    if not out:
        for a in soup.select("a.organic__url"):
            href = a.get("href")
            title = a.get_text(strip=True)
            if href and title:
                out.append({"title": title, "url": href})
    return out

def _brave(q: str):
    url = f"https://search.brave.com/search?q={quote_plus(q)}&country=ru"
    r = _get(url)
    soup = BeautifulSoup(r.text, "lxml")
    out = []
    # Класс result-header может меняться, но для базовой версии подходит
    for a in soup.select("a.result-header, a.card-section a"):
        href = a.get("href")
        title = a.get_text(strip=True)
        if href and title:
            out.append({"title": title, "url": href})
    return out

PROVIDERS = {
    "duckduckgo": _duckduckgo,
    "yandex": _yandex,
    "brave": _brave,
}

def web_search(query: str, limit: int = 10):
    """
    Выполняет поиск по списку провайдеров (порядок задаётся в .env).
    Возвращает список {title, url}. Простая нормализация и срез до limit.
    """
    providers_order = [p.strip() for p in settings.SEARCH_PROVIDERS.split(",") if p.strip()]
    seen = set()
    results = []
    for name in providers_order:
        try:
            if name in PROVIDERS:
                res = PROVIDERS[name](query) or []
                for item in res:
                    key = (item.get("title", "").strip(), item.get("url", "").strip())
                    if key not in seen and item.get("url"):
                        results.append(item)
                        seen.add(key)
                    if len(results) >= limit:
                        return results[:limit]
        except Exception:
            # Переходим к следующему провайдеру в случае ошибки
            continue
    return results[:limit]
