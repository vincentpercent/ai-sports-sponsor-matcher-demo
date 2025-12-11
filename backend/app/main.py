from typing import List, Optional

from fastapi import FastAPI, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pathlib import Path
import pandas as pd
import json

from .config import settings
from .models import Company
from .enrich import read_companies_xlsx, build_profile

app = FastAPI(title="Sports Sponsor Matcher (Demo)")
BASE = Path(__file__).parent
app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")
templates = Jinja2Templates(directory=str(BASE / "templates"))

STATE = {"profiles": [], "companies_cache": []}


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    # Показать всех компаний для чекбоксов
    xlsx = Path("/data") / settings.COMPANIES_XLSX
    companies = read_companies_xlsx(xlsx, limit=None)
    STATE["companies_cache"] = companies
    return templates.TemplateResponse(
        "index.html",
        {"request": request, "companies": companies, "total": len(companies)},
    )


@app.post("/run", response_class=HTMLResponse)
async def run(
    request: Request,
    user_full_name: str = Form(...),
    user_position: str = Form(...),
    sel: Optional[List[int]] = Form(None),
):
    companies: List[Company] = STATE.get("companies_cache") or []
    if not companies:
        xlsx = Path("/data") / settings.COMPANIES_XLSX
        companies = read_companies_xlsx(xlsx, limit=None)

    # Фильтруем выбранные чекбоксы
    if sel:
        try:
            companies = [companies[i] for i in sel if 0 <= i < len(companies)]
        except Exception:
            pass

    # Доп. страховка: если ничего не выбрано — обработаем первые LIMIT_COMPANIES
    if not sel:
        companies = companies[: int(settings.LIMIT_COMPANIES)]

    profiles = []
    errors = []

    print(f"[RUN] start: companies={len(companies)}", flush=True)

    for i, c in enumerate(companies, start=1):
        try:
            print(f"[RUN] building profile {i}/{len(companies)}: {c.name}", flush=True)
            p = build_profile(c, user_full_name=user_full_name, user_position=user_position)
            profiles.append(p)
        except Exception as e:
            msg = f"Ошибка при обработке '{c.name}': {e}"
            print("[RUN] " + msg, flush=True)
            errors.append(msg)

    print(f"[RUN] done: ok={len(profiles)} errors={len(errors)}", flush=True)

    STATE["profiles"] = profiles
    return templates.TemplateResponse(
        "run.html",
        {"request": request, "profiles": profiles, "errors": errors},
    )


@app.get("/company/{idx}", response_class=HTMLResponse)
async def company_page(idx: int, request: Request):
    if idx < 0 or idx >= len(STATE["profiles"]):
        return RedirectResponse(url="/")
    profile = STATE["profiles"][idx]
    return templates.TemplateResponse("company.html", {"request": request, "p": profile, "idx": idx})


@app.get("/download", response_class=HTMLResponse)
async def download(request: Request):
    out_dir = Path("/data")
    data = [p.model_dump(mode='json') for p in STATE["profiles"]]
    (out_dir / "profiles.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    rows = []
    for p in STATE["profiles"]:
        rows.append({
            "Компания": p.company.name,
            "Сайт": p.website_facts.get("site", ""),
            "Тема письма": p.offer_email_subject,
            "Email": p.company.manager.email or "",
            "Менеджер": p.company.manager.full_name or "",
            "Должность": p.company.manager.position or "",
        })
    df = pd.DataFrame(rows)
    df.to_excel(out_dir / "profiles.xlsx", index=False)

    return templates.TemplateResponse("download.html", {"request": request, "dir": str(out_dir)})
