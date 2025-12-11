import json
from pathlib import Path
from typing import List, Tuple, Optional
import os

import pandas as pd
from dateutil import parser  # на будущее

from .config import settings
from .models import Company, CompanyProfile, NewsItem, Event
from .search import web_search
from .scrape import crawl_site
from .news import fetch_news
from .llm import generate_offer

HERE = Path(__file__).parent


def load_events() -> List[Event]:
    with open(HERE / "events_seed.json", "r", encoding="utf-8") as f:
        data = json.load(f)
    return [Event(**obj) for obj in data]


EVENTS: List[Event] = load_events()

# --- Обновлённый промпт: упоминать «дочек» только если has_subsidiaries=true
PROMPT_TEMPLATE = (
    "Контекст о компании (только достоверные данные из парсинга и новостей):\n\n{facts}\n\n"
    "Ты — маркетолог B2B-платформы, объединяющей спонсоров и спортивные мероприятия России.\n"
    "Составь оффер, который содержит:\n"
    "1) Тему (до 90 символов).\n"
    "2) Тело 120–170 слов с чёткими выгодами и одним CTA.\n"
    "3) Обязательно впиши 1–3 конкретных события из списка ниже естественно в текст.\n"
    "4) Если и только если has_subsidiaries=true, упомяни, что оффер можно распространить на холдинг. "
    "Если has_subsidiaries=false — НЕ упоминай дочерние компании.\n"
    "5) Заверши подписью {signature}.\n\n"
    "База событий (можно упоминать 1–3):\n{events}\n"
)

SIGNATURE_TMPL = "{full_name}, {position}\nSports Sponsor Platform"


# =========================
#  Чтение Excel (возможность показать всех)
# =========================
def read_companies_xlsx(path: Path, limit: Optional[int] = None) -> List[Company]:
    """Терпимо читает Excel из разных форматов. Если limit=None — возвращает всех."""
    sheet = os.getenv("COMPANIES_SHEET")
    if sheet:
        df = pd.read_excel(path, sheet_name=sheet, engine="openpyxl")
    else:
        df = pd.read_excel(path, engine="openpyxl")
    if df is None or df.empty:
        return []

    lower_map = {str(c).strip().lower(): c for c in df.columns}

    def pick(*names):
        for n in names:
            col = lower_map.get(n.lower())
            if col:
                return col
        return None

    # Базовые
    name_col = pick("company", "компания", "наименование", "организация")
    site_col = pick("domain/website", "domain", "сайт", "website", "web", "url")
    ind_col = pick("industry", "отрасль")
    reg_col = pick("region", "регион")
    mname_col = pick("manager name", "фио управляющего", "управляющий", "контакт фио", "manager")
    mpos_col = pick("manager position", "должность управляющего", "должность", "position")
    memail_col = pick("manager email", "email", "почта", "электронная почта", "e-mail")

    # Под формат из твоего файла
    company_name_alt = pick("company name")
    full_name_alt = pick("full name")
    title_alt = pick("title")
    email_alt = pick("email")
    lead_country_alt = pick("lead country")
    lead_city_alt = pick("lead city")
    industry_alt = pick("industry")

    companies: List[Company] = []

    # Вычисляем лимит: если явно не задан — берём из настроек, иначе None = без лимита
    env_limit = int(settings.LIMIT_COMPANIES)
    use_limit = None if limit is None else int(limit) if isinstance(limit, int) else None

    for _, row in df.iterrows():
        if use_limit is not None and len(companies) >= use_limit:
            break

        comp_name = None
        if company_name_alt:
            comp_name = str(row.get(company_name_alt, "")).strip()
        if not comp_name and name_col:
            comp_name = str(row.get(name_col, "")).strip()
        if not comp_name:
            continue

        manager_full = (
            str(row.get(full_name_alt, "")).strip() if full_name_alt
            else (str(row.get(mname_col, "")).strip() if mname_col else None)
        )
        manager_pos = (
            str(row.get(title_alt, "")).strip() if title_alt
            else (str(row.get(mpos_col, "")).strip() if mpos_col else None)
        )
        manager_email = (
            str(row.get(email_alt, "")).strip() if email_alt
            else (str(row.get(memail_col, "")).strip() if memail_col else None)
        )

        region = None
        if lead_country_alt and str(row.get(lead_country_alt, "")).strip():
            region = str(row.get(lead_country_alt)).strip()
            if lead_city_alt and str(row.get(lead_city_alt, "")).strip():
                region = f"{region}, {str(row.get(lead_city_alt)).strip()}"

        industry = None
        if industry_alt and str(row.get(industry_alt, "")).strip():
            industry = str(row.get(industry_alt)).strip()
        elif ind_col and str(row.get(ind_col, "")).strip():
            industry = str(row.get(ind_col)).strip()

        companies.append(
            Company(
                name=comp_name,
                domain=(str(row.get(site_col, "")).strip() or None) if site_col else None,
                industry=industry,
                region=region,
                manager={
                    "full_name": manager_full or None,
                    "position": manager_pos or None,
                    "email": manager_email or None,
                },
            )
        )
    return companies


# =========================
#  Сбор фактов
# =========================
def _safe_search(query: str, limit: int = 5):
    try:
        return web_search(query, limit=limit) or []
    except Exception:
        return []


def gather_company_facts(c: Company) -> Tuple[dict, List[NewsItem]]:
    """Собирает факты. В FAST_MODE отключаем тяжёлую сеть (краул/новости)."""
    FAST_MODE = os.getenv("FAST_MODE", "0") == "1"

    site = (c.domain or "").strip() if c.domain else None
    results = []
    subsidiaries = []
    pages = {}
    news: List[NewsItem] = []
    about_text = ""

    if not FAST_MODE:
        queries = [
            f"{c.name} официальный сайт",
            f"{c.name} дочерние компании",
            f"{c.name} бренды",
            f"{c.name} контакты",
            f"{c.name} описание компании",
            f"{c.name} руководство",
        ]
        for q in queries:
            results.extend(_safe_search(q, limit=5))

        if not site:
            for r in results:
                u = (r.get("url") or "").strip()
                if u and (".ru" in u or ".com" in u or ".org" in u):
                    site = u
                    break

        pages = crawl_site(site) if site else {}
        for r in _safe_search(f"{c.name} дочерние компании список", limit=8):
            subsidiaries.append({"source": r.get("url", ""), "note": r.get("title", "")})

        news = fetch_news(c.name, settings.NEWS_DAYS)
        about_text = next(iter(pages.values()), {}).get("text", "")[:2000] if pages else ""

    facts = {
        "name": c.name,
        "site": site or "",
        "industry": c.industry or "",
        "region": c.region or "",
        "top_pages": list(pages.keys())[:5],
        "about_text": about_text,
        "subsidiaries": subsidiaries[:10],
        "has_subsidiaries": bool(subsidiaries),
        "news": [{"title": n.title, "url": n.url} for n in news],
    }
    return facts, news


# =========================
#  Подбор событий
# =========================
def pick_events_for_company(c: Company) -> List[Event]:
    out: List[Event] = []
    for e in EVENTS:
        score = 0.0
        if c.region and c.region.lower() in e.region.lower():
            score += 0.4
        if c.industry and any(k in (c.industry or "").lower() for k in ["ритейл", "банк", "it", "телеком", "fmcg", "авто", "спорт"]):
            score += 0.3
        if e.sport.lower() in ["футбол", "баскетбол", "хоккей", "бег", "триатлон", "единоборства", "киберспорт"]:
            score += 0.2
        if score >= 0.4:
            out.append(Event(**e.model_dump(), fit_score=round(score, 2)))
    out.sort(key=lambda x: x.fit_score or 0.0, reverse=True)
    return out[:3]


# =========================
#  Генерация письма
# =========================
def create_offer_email(
    c: Company,
    facts: dict,
    events: List[Event],
    user_full_name: str,
    user_position: str,
) -> tuple[str, str]:
    signature = SIGNATURE_TMPL.format(full_name=user_full_name, position=user_position)
    events_block = "\n".join([f"- {e.title} — {e.city}, {e.date} (аудитория: {e.audience})" for e in events]) or "- (подбор событий временно отсутствует)"
    prompt = PROMPT_TEMPLATE.format(
        facts=json.dumps(facts, ensure_ascii=False, indent=2),
        events=events_block,
        signature=signature,
    )
    raw = generate_offer(prompt) or ""
    parts = [p.strip() for p in raw.splitlines() if p.strip()]
    subject = (parts[0] if parts else f"Предложение по спонсорству — {c.name}")[:90]
    body = "\n".join(parts[1:]) if len(parts) > 1 else raw
    return subject, body


# =========================
#  Сбор полного профиля
# =========================
def _make_business_brief(facts: dict, events: List[Event]) -> dict[str, List[str]]:
    brief: dict[str, List[str]] = {}
    name = facts.get("name") or "Компания"
    region = facts.get("region") or "—"
    site = facts.get("site") or "не найден"
    about = facts.get("about_text") or ""
    subs = facts.get("subsidiaries") or []
    pages = facts.get("top_pages") or []

    overview = [f"Название: {name}", f"Регион: {region}", f"Сайт: {site}"]
    if about:
        overview.append("О компании (сжатый фрагмент): " + about[:300] + ("…" if len(about) > 300 else ""))
    brief["1) Обзор"] = overview

    if subs:
        brief["2) Структура/дочерние"] = [f"- {s.get('note') or s.get('source')}" for s in subs][:8]
    else:
        brief["2) Структура/дочерние"] = ["Данные о дочерних компаниях не обнаружены в источниках выдачи."]

    if pages:
        brief["3) Диджитал-сигналы (ключевые страницы)"] = [p for p in pages][:5]
    else:
        brief["3) Диджитал-сигналы (ключевые страницы)"] = ["Ключевые страницы не выявлены."]

    brief["4) Возможности"] = [
        "Рост узнаваемости через спортивные коллаборации",
        "Локальный PR/GR за счёт поддержки региональных событий",
        "Контент и HR-брендинг (амбассадорство, внутренняя коммуникация)"
    ]
    brief["5) Риски"] = [
        "Сезонность и необходимость заранее резервировать инвентарь/медиа",
        "Возможная перегретость категорий в крупных лигах — альтернатива: региональные и нишевые события"
    ]

    if events:
        recs = []
        for e in events:
            recs.append(f"Активировать «{e.title}» ({e.city}, {e.date}): бренд-зона, тест-драйв продукта, спецмеханика в соцсетях; аудитория: {e.audience}.")
        brief["6) Рекомендации по активациям"] = recs
    else:
        brief["6) Рекомендации по активациям"] = ["Подобрать 2–3 события под ЦА и регион; подготовить KPI-сет и пакет интеграций."]

    return brief


def build_profile(c: Company, user_full_name: str, user_position: str) -> CompanyProfile:
    facts, news = gather_company_facts(c)
    events = pick_events_for_company(c)
    subject, body = create_offer_email(c, facts, events, user_full_name, user_position)

    profile = CompanyProfile(
        company=c,
        website_facts={k: v for k, v in facts.items() if k != "news"},
        products=[],
        brands=[],
        subsidiaries=facts.get("subsidiaries", []),
        competitors=[],
        categories=[c.industry or ""],
        news=news,
        opportunities=["Рост узнаваемости через спорт", "Локальный PR и GR через поддержку событий"],
        risks=["Сезонность", "Перегрев категорий в крупных лигах"],
        recommended_events=events,
        offer_email_subject=subject,
        offer_email_body=body,
        business_brief=_make_business_brief(facts, events),
    )
    return profile
