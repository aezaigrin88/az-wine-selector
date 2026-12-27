"""
Двусторонняя синхронизация совместного винного дневника (wines_data.json) с аккаунтами Vivino
Артёма (@artem.zaigrin, user_id=77968357, cellar_id=6491870) и Ани (Anna Zaigrina).

Поддерживает:
  1. Чтение учётных данных из переменных окружения (VIVINO_EMAIL, VIVINO_PASSWORD,
     VIVINO_COOKIE, VIVINO_ANYA_HANDLE, VIVINO_SHARED_SINCE) или локального ~/.env.
  2. Полную пагинацию (>50 вин) по веб-ленте /users/<seo_name>/activities и API Vivino,
     автопоиск профиля Anna Zaigrina в подписках @artem.zaigrin и честный код возврата
     (--strict) вместо молчаливого игнорирования HTTP 403/404 в CI.
  3. Мультипрофильный импорт и слияние (upsert) оценок Артёма (rating_az) и Ани (rating_anya)
     с пересчётом средней оценки пары, объединением дегустационных заметок и фильтром
     совместных вин (--shared-since YYYY-MM-DD / --shared-only).
  4. Импорт CSV-выгрузок Vivino (--import-csv для Артёма, --import-anya-csv или --person anya для Ани).
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import html
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any

import requests

ENV_PATH = Path.home() / ".env"
DATA_PATH = Path(__file__).parent / "wines_data.json"

ALGOLIA_URL = "https://9takgwjuxl-dsn.algolia.net/1/indexes/WINES_prod/query"
ALGOLIA_OBJ_URL = "https://9takgwjuxl-dsn.algolia.net/1/indexes/WINES_prod"
ALGOLIA_HEADERS = {
    "X-Algolia-Application-Id": "9TAKGWJUXL",
    "X-Algolia-API-Key": "60c11b2f1068885161d95ca068d3a6ae",
    "Content-Type": "application/json",
}

VIVINO_TYPE_MAP: dict[int, tuple[str, str]] = {
    1: ("red", "Красное сухое"),
    2: ("white", "Белое сухое"),
    3: ("sparkling", "Шампанское / Игристое Брют"),
    4: ("rose", "Розовое сухое (Rosé)"),
    7: ("sweet", "Сладкое / Десертное / Креплёное"),
    24: ("sweet", "Сладкое / Десертное / Креплёное"),
}

COUNTRY_CODE_TO_NAME: dict[str, str] = {
    "fr": "france",
    "it": "italy",
    "es": "spain",
    "de": "germany",
    "at": "austria",
    "za": "south africa",
    "ru": "russia",
    "ar": "argentina",
    "cl": "chile",
    "us": "united states",
    "pt": "portugal",
    "nz": "new zealand",
    "au": "australia",
    "ge": "georgia",
    "ch": "switzerland",
    "gr": "greece",
    "hu": "hungary",
}

COUNTRY_FALLBACK_COORDS: dict[str, tuple[float, float, str]] = {
    "france": (47.0525, 4.8350, "Франция"),
    "франция": (47.0525, 4.8350, "Франция"),
    "italy": (43.4633, 11.2558, "Италия"),
    "италия": (43.4633, 11.2558, "Италия"),
    "spain": (42.4627, -2.4450, "Испания"),
    "испания": (42.4627, -2.4450, "Испания"),
    "germany": (49.9189, 7.0694, "Германия"),
    "германия": (49.9189, 7.0694, "Германия"),
    "austria": (48.4092, 15.6142, "Австрия"),
    "австрия": (48.4092, 15.6142, "Австрия"),
    "south africa": (-33.9321, 18.8602, "ЮАР"),
    "юар": (-33.9321, 18.8602, "ЮАР"),
    "russia": (44.8321, 37.3771, "Россия"),
    "россия": (44.8321, 37.3771, "Россия"),
    "argentina": (-33.3562, -69.1647, "Аргентина"),
    "аргентина": (-33.3562, -69.1647, "Аргентина"),
    "chile": (-33.5931, -70.6991, "Чили"),
    "чили": (-33.5931, -70.6991, "Чили"),
    "united states": (38.5025, -122.2654, "США"),
    "сша": (38.5025, -122.2654, "США"),
    "portugal": (41.1621, -7.7892, "Португалия"),
    "португалия": (41.1621, -7.7892, "Португалия"),
    "new zealand": (-41.5134, 173.9612, "Новая Зеландия"),
    "новая зеландия": (-41.5134, 173.9612, "Новая Зеландия"),
    "australia": (-34.5562, 138.9589, "Австралия"),
    "австралия": (-34.5562, 138.9589, "Австралия"),
    "georgia": (41.8940, 45.5730, "Грузия"),
    "грузия": (41.8940, 45.5730, "Грузия"),
    "switzerland": (46.4628, 6.8419, "Швейцария"),
    "greece": (37.9838, 23.7275, "Греция"),
    "hungary": (48.1230, 21.4110, "Венгрия"),
}


def load_credentials() -> dict[str, str]:
    creds: dict[str, str] = {}
    if ENV_PATH.exists():
        for line in ENV_PATH.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            creds[k.strip()] = v.strip().strip('"').strip("'")
    for env_key in (
        "VIVINO_EMAIL",
        "VIVINO_PASSWORD",
        "VIVINO_COOKIE",
        "VIVINO_ANYA_HANDLE",
        "VIVINO_SHARED_SINCE",
    ):
        val = (os.environ.get(env_key) or "").strip()
        if val:
            creds[env_key] = val
    return creds


def compute_pair_score(
    rating_az: float | None,
    rating_anya: float | None,
    fallback: float | None = None,
) -> float | None:
    az = float(rating_az) if rating_az not in (None, "") else None
    anya = float(rating_anya) if rating_anya not in (None, "") else None
    if az is not None and anya is not None:
        return round((az + anya) / 2.0, 2)
    if az is not None:
        return round(az, 2)
    if anya is not None:
        return round(anya, 2)
    return round(float(fallback), 2) if fallback not in (None, "") else None


def normalize_identity_key(producer: str, name: str, vintage: str) -> str:
    def _clean(s: str) -> str:
        s = re.sub(r"[^\w\s]", " ", (s or "").lower())
        return " ".join(s.split())

    v = (vintage or "").strip().lower()
    if v in ("", "0", "none", "nv", "n.v.", "u.v."):
        v = "n.v."
    return f"{_clean(producer)}|{_clean(name)}|{v}"


def find_matching_existing_wine(
    existing_wines: list[dict[str, Any]],
    *,
    user_vintage_id: int | None = None,
    vintage_id: int | None = None,
    wine_id: int | None = None,
    producer: str = "",
    name: str = "",
    vintage: str = "",
) -> dict[str, Any] | None:
    norm_v = "N.V." if str(vintage or "").strip().upper() in ("", "0", "NONE", "NV", "N.V.", "U.V.") else str(vintage).strip()
    cand_key = normalize_identity_key(producer, name, norm_v)

    for w in existing_wines:
        if user_vintage_id and w.get("user_vintage_id") and int(w["user_vintage_id"]) == int(user_vintage_id):
            return w
        if vintage_id and w.get("vintage_id") and int(w["vintage_id"]) == int(vintage_id):
            return w
        if wine_id and w.get("wine_id") and int(w["wine_id"]) == int(wine_id):
            w_v = "N.V." if str(w.get("vintage") or "").strip().upper() in ("", "0", "NV", "N.V.", "U.V.") else str(w.get("vintage")).strip()
            if w_v == norm_v:
                return w
        ex_key = normalize_identity_key(str(w.get("producer") or ""), str(w.get("name") or ""), str(w.get("vintage") or ""))
        if cand_key != "||n.v." and ex_key == cand_key:
            return w
    return None


def merge_person_note(existing_notes: str, incoming_note: str, person: str) -> str:
    inc = (incoming_note or "").strip()
    cur = (existing_notes or "").strip()
    if not inc:
        return cur
    if not cur:
        return f"Аня: {inc}" if person == "anya" else inc
    if inc.lower() in cur.lower():
        return cur
    tag = "Аня" if person == "anya" else "Артём"
    return f"{cur} · {tag}: {inc}"


def refine_wine_style(base_style: str, base_label: str, text_pool: str) -> tuple[str, str]:
    t = text_pool.lower()
    if base_style == "sparkling" or re.search(
        r"\b(champagne|cr[ée]mant|cava|corpinnat|prosecco|franciacorta|spumante|sekt|brut|asti)\b"
        r"|blanc\s+de\s+(blancs|noirs)|p[ée]t[\s-]*nat"
        r"|шампанск[а-яё]*|игрист[а-яё]*|блан\s+де\s+(блан|нуар)|брют|креман|просекко|кава|асти",
        t,
    ):
        if re.search(r"blanc\s+de\s+blancs|блан\s+де\s+блан", t):
            return "sparkling_bdb", "Блан де Блан (Blanc de Blancs)"
        if re.search(r"blanc\s+de\s+noirs|блан\s+де\s+нуар", t):
            return "sparkling_bdn", "Блан де Нуар (Blanc de Noirs)"
        if re.search(r"\b(ros[ée]|rosato|rosado)\b|розов[а-яё]*", t):
            return "sparkling_rose", "Розовое игристое (Brut Rosé)"
        if re.search(r"brut\s+nature|zero\s+dosage|брют\s+натюр|зеро\s+дозаж", t):
            return "sparkling_brut_nature", "Брют Натюр / Зеро Дозаж"
        if re.search(r"extra[\s-]*brut|экстра\s+брют", t):
            return "sparkling_extra_brut", "Игристое Экстра Брют"
        if re.search(r"prosecco|просекко|asti|асти|p[ée]t[\s-]*nat", t):
            return "sparkling_prosecco", "Просекко / Пет-нат"
        if re.search(r"cr[ée]mant|креман|cava|кава|corpinnat|корпиннат|franciacorta|франчакорта", t):
            return "sparkling_cremant", "Креман / Кава / Корпиннат"
        if re.search(r"demi[\s-]*sec|полусух[а-яё]*|полусладк[а-яё]*", t):
            return "sparkling_demi_sec", "Игристое Деми-Сек"
        return "sparkling", "Шампанское / Игристое Брют"

    if base_style == "rose" or (
        not base_style and re.search(r"\b(ros[ée]|rosato|rosado)\b|розов[а-яё]*", t)
    ):
        return "rose", "Розовое сухое (Rosé)"
    if re.search(r"\b(orange\s+wine|skin\s+contact|amber\s+wine|qvevri)\b|оранжев[а-яё]*|квеври", t):
        return "orange", "Оранжевое / Амбер"
    if base_style == "sweet" or re.search(r"\b(sauternes|tokaji|icewine|eiswein|port|porto|sherry)\b", t):
        return "sweet", "Сладкое / Десертное"
    if base_style == "white" or (
        not base_style
        and re.search(
            r"\b(chardonnay|sauvignon\s+blanc|chenin\s+blanc|riesling|aligot[ée]|pinot\s+gris|pinot\s+grigio|gr[üu]ner\s+veltliner|viognier|albari[ñn]o|chablis|meursault|puligny|sancerre)\b|бел[а-яё]*",
            t,
        )
    ):
        return "white", "Белое сухое"
    return base_style or "red", base_label or "Красное сухое"


def geocode_region(commune: str, region: str, country: str, cache: dict[str, tuple[float, float]]) -> tuple[float, float]:
    key = " | ".join(part for part in (commune, region, country) if part).strip().lower()
    if key in cache:
        return cache[key]

    queries = [q for q in (f"{commune}, {region}, {country}".strip(", "), f"{region}, {country}".strip(", ")) if q]
    for q in queries:
        try:
            time.sleep(1.02)
            resp = requests.get(
                "https://nominatim.openstreetmap.org/search",
                params={"q": q, "format": "json", "limit": 1},
                headers={"User-Agent": "AZ-Wine-Diary-Sync/2.0 (github.com/aezaigrin88/az-wine-selector)"},
                timeout=10,
            )
            if resp.status_code == 200:
                arr = resp.json()
                if isinstance(arr, list) and arr:
                    lat = round(float(arr[0]["lat"]), 5)
                    lon = round(float(arr[0]["lon"]), 5)
                    cache[key] = (lat, lon)
                    return lat, lon
        except Exception:
            pass

    c_low = (country or "").strip().lower()
    c_low = COUNTRY_CODE_TO_NAME.get(c_low, c_low)
    if c_low in COUNTRY_FALLBACK_COORDS:
        lat, lon, _ = COUNTRY_FALLBACK_COORDS[c_low]
        cache[key] = (lat, lon)
        return lat, lon
    return 47.0525, 4.8350


def query_algolia_single(query: str, wine_id: int | None = None) -> dict[str, Any] | None:
    if wine_id:
        try:
            r = requests.get(f"{ALGOLIA_OBJ_URL}/{int(wine_id)}", headers=ALGOLIA_HEADERS, timeout=12)
            if r.status_code == 200:
                return r.json()
        except Exception:
            pass
    if not query.strip():
        return None
    try:
        r = requests.post(
            ALGOLIA_URL,
            headers=ALGOLIA_HEADERS,
            json={"query": query.strip(), "hitsPerPage": 5},
            timeout=15,
        )
        if r.status_code == 200:
            hits = r.json().get("hits") or []
            return hits[0] if hits else None
    except Exception:
        pass
    return None


def search_vivino(query: str) -> None:
    r = requests.post(ALGOLIA_URL, headers=ALGOLIA_HEADERS, json={"query": query, "hitsPerPage": 8}, timeout=15)
    r.raise_for_status()
    hits = r.json().get("hits", [])
    for idx, h in enumerate(hits, 1):
        winery = (h.get("winery") or {}).get("name", "-")
        vintages = h.get("vintages") or []
        v_str = ", ".join(f"{v.get('year')}:{v.get('id')}" for v in vintages[:6])
        print(f"[{idx}] wine_id={h.get('id')} | {winery} · {h.get('name')} | vintages: {v_str}")


def extract_country_string(country_obj: Any, fallback: str = "") -> str:
    if isinstance(country_obj, dict):
        raw = str(country_obj.get("name") or country_obj.get("code") or fallback).strip()
    elif isinstance(country_obj, str):
        raw = country_obj.strip()
    else:
        raw = str(fallback or "").strip()
    return COUNTRY_CODE_TO_NAME.get(raw.lower(), raw)


def create_vivino_session(creds: dict[str, str]) -> tuple[requests.Session, dict[str, str], bool, list[str]]:
    diagnostics: list[str] = []
    s = requests.Session()
    s.headers.update(
        {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
            ),
            "Accept": "application/json, text/plain, */*",
        }
    )
    api_headers = {
        "X-Requested-With": "XMLHttpRequest",
        "Content-Type": "application/json",
        "Origin": "https://www.vivino.com",
        "Referer": "https://www.vivino.com/en/login",
    }

    raw_cookie = creds.get("VIVINO_COOKIE", "").strip()
    if raw_cookie:
        if "=" in raw_cookie:
            for pair in raw_cookie.split(";"):
                if "=" in pair:
                    ck, cv = pair.strip().split("=", 1)
                    s.cookies.set(ck.strip(), cv.strip(), domain=".vivino.com")
        else:
            s.cookies.set("_vivino_session", raw_cookie, domain=".vivino.com")

    try:
        home = s.get("https://www.vivino.com/en/login", headers={"Accept": "text/html"}, timeout=20)
        diagnostics.append(f"GET /en/login -> HTTP {home.status_code}")
        m = re.search(r'name="csrf-token"\s+content="([^"]+)"', home.text or "")
        if m:
            api_headers["X-CSRF-Token"] = m.group(1)
    except Exception as exc:
        diagnostics.append(f"GET /en/login failed: {exc}")
        return s, api_headers, bool(raw_cookie), diagnostics

    if raw_cookie:
        return s, api_headers, True, diagnostics

    email = creds.get("VIVINO_EMAIL", "").strip()
    password = creds.get("VIVINO_PASSWORD", "").strip()
    if not email or not password:
        diagnostics.append("VIVINO_EMAIL / VIVINO_PASSWORD not set (and no VIVINO_COOKIE)")
        return s, api_headers, False, diagnostics

    if "X-CSRF-Token" not in api_headers:
        diagnostics.append("CSRF token missing on /en/login (CloudFront geo/WAF restriction)")
        return s, api_headers, False, diagnostics

    try:
        s.post("https://www.vivino.com/api/email_validation", headers=api_headers, json={"email": email}, timeout=15)
        auth = s.post(
            "https://www.vivino.com/api/login",
            headers=api_headers,
            json={"email": email, "password": password},
            timeout=20,
        )
        diagnostics.append(f"POST /api/login -> HTTP {auth.status_code}")
        if auth.status_code in (200, 201):
            print("[OK] Авторизация в Vivino выполнена.")
            return s, api_headers, True, diagnostics
    except Exception as exc:
        diagnostics.append(f"POST /api/login exception: {exc}")
    return s, api_headers, False, diagnostics


def discover_partner_handle(
    session: requests.Session,
    owner_handle: str,
    partner_name: str = "Anna Zaigrina",
) -> str | None:
    slug = owner_handle.lstrip("@").strip() or "artem.zaigrin"
    target_low = partner_name.lower()
    for sub in ("following", "followers"):
        try:
            resp = session.get(f"https://www.vivino.com/users/{slug}/{sub}", headers={"Accept": "text/html"}, timeout=18)
            if resp.status_code != 200 or "/en/login" in resp.url:
                continue
            for m in re.finditer(r'href="(?:/[a-z]{2})?/users/([a-zA-Z0-9._-]+)"[^>]*>([\s\S]{0,200}?)</a>', resp.text):
                cand_slug = m.group(1)
                inner = re.sub(r"<[^>]+>", " ", html.unescape(m.group(2))).strip().lower()
                if target_low in inner or ("anna" in inner and "zaigrin" in inner):
                    return cand_slug
        except Exception:
            pass
    return None


def parse_activities_js_or_html(raw_body: str) -> tuple[list[dict[str, Any]], int | None]:
    """Parse Vivino /users/<seo_name>/activities JS/HTML payload into normalized wine items."""
    text = raw_body or ""
    if "\\\"" in text or "\\n" in text:
        try:
            unesc = text.encode("utf-8").decode("unicode_escape", errors="ignore")
            if "<div" in unesc or "activity" in unesc:
                text = unesc
        except Exception:
            pass
    text = html.unescape(text)

    act_ids = [int(x) for x in re.findall(r'data-activity-id="(\d+)"|activity[_-](\d+)', text) for x in x if x]
    last_act_id = min(act_ids) if act_ids else None

    items: list[dict[str, Any]] = []
    seen: set[str] = set()
    blocks = re.split(r'(?=class="[^"]*activity[^"]*")', text)
    for blk in blocks:
        m_w = re.search(r'/([a-z0-9-]+)/w/(\d+)(?:\?year=(\d{4}))?', blk, re.I)
        m_vid = re.search(r'/wines/(\d+)', blk, re.I)
        if not m_w and not m_vid:
            continue
        wine_id = int(m_w.group(2)) if m_w else None
        year = (m_w.group(3) if m_w and m_w.group(3) else None)
        if not year:
            ym = re.search(r'\b(19[5-9]\d|20[0-2]\d)\b', blk)
            year = ym.group(1) if ym else "N.V."
        vintage_id = int(m_vid.group(1)) if m_vid else None
        slug_hint = m_w.group(1).replace("-", " ") if m_w else ""

        rating_val = None
        m_rat = re.search(r'(\d[.,]\d)\s*(?:stars?|★)|rating["\s:>]+([1-5](?:\.\d)?)', blk, re.I)
        if m_rat:
            raw_r = (m_rat.group(1) or m_rat.group(2)).replace(",", ".")
            try:
                rating_val = round(float(raw_r), 2)
            except Exception:
                rating_val = None

        m_date = re.search(r'\b(20\d{2}-\d{2}-\d{2})\b', blk)
        tasted_date = m_date.group(1) if m_date else ""

        key = f"{vintage_id or ''}:{wine_id or ''}:{year}"
        if key in seen:
            continue
        seen.add(key)
        items.append(
            {
                "wine_id": wine_id,
                "vintage_id": vintage_id,
                "name": slug_hint,
                "vintage": year,
                "rating": rating_val,
                "tasted_date": tasted_date,
                "vivino_url": (
                    f"https://www.vivino.com/wines/{vintage_id}"
                    if vintage_id
                    else (f"https://www.vivino.com/w/{wine_id}?year={year}" if wine_id and year != "N.V." else f"https://www.vivino.com/w/{wine_id}")
                ),
            }
        )
    return items, last_act_id


def fetch_vivino_user_items(
    session: requests.Session,
    headers: dict[str, str],
    user_id: int | None = None,
    cellar_id: int | None = None,
    seo_name: str = "",
    max_pages: int = 25,
) -> tuple[list[dict[str, Any]], list[str]]:
    collected: list[dict[str, Any]] = []
    seen_keys: set[str] = set()
    diagnostics: list[str] = []

    # 1. Paginated JSON API endpoints (if available under authenticated cookie/session)
    api_templates: list[str] = []
    if user_id:
        api_templates.append(f"https://www.vivino.com/api/users/{user_id}/user_vintages?per_page=50&page={{page}}&order_by=created_at&order=desc")
    if cellar_id:
        api_templates.append(f"https://www.vivino.com/api/cellars/{cellar_id}/vintages?per_page=50&page={{page}}")

    for tmpl in api_templates:
        for page in range(1, max_pages + 1):
            url = tmpl.format(page=page)
            try:
                resp = session.get(url, headers=headers, timeout=18)
                if page == 1:
                    diagnostics.append(f"GET {url} -> HTTP {resp.status_code}")
                if resp.status_code != 200:
                    break
                payload = resp.json()
                rows = (
                    payload.get("user_vintages")
                    or payload.get("Change")
                    or payload.get("cellar_vintages")
                    or payload.get("records")
                    or (payload if isinstance(payload, list) else [])
                )
                if not isinstance(rows, list) or not rows:
                    break
                new_on_page = 0
                for item in rows:
                    if not isinstance(item, dict):
                        continue
                    v = item.get("vintage") or item
                    vid = v.get("id") or item.get("vintage_id")
                    key = str(vid or item.get("id") or "")
                    if key and key not in seen_keys:
                        seen_keys.add(key)
                        collected.append(item)
                        new_on_page += 1
                if len(rows) < 50 or new_on_page == 0:
                    break
            except Exception as exc:
                diagnostics.append(f"GET {url} error: {exc}")
                break

    # 2. Modern Vivino Web Profile activities stream (/users/<seo_name>/activities) with full pagination
    clean_slug = seo_name.lstrip("@").strip()
    if clean_slug:
        js_headers = {
            **headers,
            "Accept": "text/javascript, application/javascript, text/html, */*",
        }
        for page in range(1, max_pages + 1):
            act_url = f"https://www.vivino.com/users/{clean_slug}/activities?limit=50&page={page}&order=top-ratings"
            try:
                resp = session.get(act_url, headers=js_headers, timeout=18)
                if page == 1:
                    diagnostics.append(f"GET {act_url} -> HTTP {resp.status_code}")
                if resp.status_code != 200 or "/en/login" in resp.url:
                    break
                parsed_rows, _ = parse_activities_js_or_html(resp.text)
                if not parsed_rows:
                    break
                new_cnt = 0
                for item in parsed_rows:
                    key = str(item.get("vintage_id") or f"{item.get('wine_id')}:{item.get('vintage')}")
                    if key and key not in seen_keys:
                        seen_keys.add(key)
                        collected.append(item)
                        new_cnt += 1
                if new_cnt == 0:
                    break
            except Exception as exc:
                diagnostics.append(f"GET {act_url} error: {exc}")
                break

    return collected, diagnostics


def build_wine_record_from_vivino_item(
    raw_item: dict[str, Any],
    next_id: int,
    geo_order: int,
    geo_cache: dict[str, tuple[float, float]],
    person: str = "az",
) -> dict[str, Any] | None:
    raw_v = raw_item.get("vintage")
    vintage_obj = raw_v if isinstance(raw_v, dict) else raw_item
    raw_w = vintage_obj.get("wine") or raw_item.get("wine")
    wine_obj = raw_w if isinstance(raw_w, dict) else {}
    raw_winery = wine_obj.get("winery") or vintage_obj.get("winery")
    winery_obj = raw_winery if isinstance(raw_winery, dict) else {}
    raw_reg = wine_obj.get("region") or vintage_obj.get("region")
    region_obj = raw_reg if isinstance(raw_reg, dict) else {}
    country_obj = (region_obj.get("country") if isinstance(region_obj, dict) else None) or wine_obj.get("country") or {}

    producer = (winery_obj.get("name") or raw_item.get("producer") or "").strip()
    wine_name = (wine_obj.get("name") or vintage_obj.get("name") or raw_item.get("name") or "").strip()
    year_raw = str((vintage_obj.get("year") if isinstance(raw_v, dict) else None) or raw_item.get("vintage") or "").strip()
    vintage_str = "N.V." if year_raw in ("", "0", "None", "N.V.", "NV", "U.V.") else year_raw

    wine_id = wine_obj.get("id") or raw_item.get("wine_id")
    vintage_id = (vintage_obj.get("id") if isinstance(raw_v, dict) else None) or raw_item.get("vintage_id")
    user_vintage_id = raw_item.get("id") if isinstance(raw_v, dict) else raw_item.get("user_vintage_id")

    alg_hit = None
    if not region_obj or not wine_obj.get("type_id") or not producer:
        alg_hit = query_algolia_single(
            f"{producer} {wine_name}".strip(),
            wine_id=int(wine_id) if str(wine_id or "").isdigit() else None,
        )
        if alg_hit:
            wine_id = wine_id or alg_hit.get("id")
            if not producer:
                producer = str((alg_hit.get("winery") or {}).get("name") or "").strip()
            if not wine_name or wine_name == slug_to_words(wine_name):
                wine_name = str(alg_hit.get("name") or wine_name).strip()
            if not region_obj and isinstance(alg_hit.get("region"), dict):
                region_obj = alg_hit["region"]
                country_obj = region_obj.get("country") or country_obj
            if not vintage_id and vintage_str != "N.V.":
                for v_cand in alg_hit.get("vintages") or []:
                    if str(v_cand.get("year")) == vintage_str and v_cand.get("id"):
                        vintage_id = v_cand["id"]
                        break

    if not producer and not wine_name:
        return None
    if not producer:
        producer = wine_name

    type_id = int((wine_obj.get("type_id") or (alg_hit or {}).get("type_id") or 0) or 0)
    base_style, base_label = VIVINO_TYPE_MAP.get(type_id, ("", ""))
    region_name = (
        (region_obj.get("name_en") or region_obj.get("name") if isinstance(region_obj, dict) else "")
        or raw_item.get("region")
        or ""
    ).strip()
    country_raw = extract_country_string(country_obj, str(raw_item.get("country") or ""))
    c_info = COUNTRY_FALLBACK_COORDS.get(country_raw.lower())
    country_ru = c_info[2] if c_info else country_raw

    grapes_list = wine_obj.get("grapes") or (alg_hit or {}).get("grapes") or []
    grape_names: list[str] = []
    for g in grapes_list:
        if isinstance(g, dict) and g.get("name"):
            grape_names.append(str(g["name"]))
        elif isinstance(g, str):
            grape_names.append(g)
    grapes_str = ", ".join(grape_names[:4])

    style_code, style_label = refine_wine_style(
        base_style,
        base_label,
        f"{producer} {wine_name} {region_name} {grapes_str} {raw_item.get('regional_style', '')}",
    )

    lat, lon = geocode_region(region_name, region_name, country_raw or country_ru, geo_cache)

    stats = vintage_obj.get("statistics") or wine_obj.get("statistics") or (alg_hit or {}).get("statistics") or {}
    vivino_avg = stats.get("ratings_average") or raw_item.get("vivino_avg")
    if vivino_avg is not None:
        try:
            vivino_avg = round(float(vivino_avg), 1)
            if vivino_avg <= 0:
                vivino_avg = None
        except Exception:
            vivino_avg = None

    user_rating = raw_item.get("rating")
    if user_rating not in (None, ""):
        try:
            user_rating = round(float(user_rating), 2)
            if user_rating <= 0:
                user_rating = None
        except Exception:
            user_rating = None
    else:
        user_rating = None

    created_raw = str(raw_item.get("created_at") or raw_item.get("tasted_date") or "").strip()
    tasted_date = created_raw[:10] if re.match(r"^\d{4}-\d{2}-\d{2}", created_raw) else dt.date.today().isoformat()

    image_obj = vintage_obj.get("image") or (alg_hit or {}).get("image") or {}
    variations = image_obj.get("variations") or {}
    img_url = (
        variations.get("bottle_large")
        or variations.get("bottle_medium")
        or image_obj.get("location")
        or ""
    )
    if isinstance(img_url, str) and img_url.startswith("//"):
        img_url = "https:" + img_url

    default_bottle = (
        "img/labels/bottle_02.png"
        if style_code.startswith("sparkling")
        else ("img/labels/bottle_05.png" if style_code == "white" else "img/labels/bottle_17.png")
    )
    bottle_studio = img_url or default_bottle

    viv_url = (
        raw_item.get("vivino_url")
        or (f"https://www.vivino.com/wines/{vintage_id}" if vintage_id else (f"https://www.vivino.com/w/{wine_id}" if wine_id else None))
    )

    raw_note = str(raw_item.get("note") or raw_item.get("review") or "").strip()
    formatted_note = f"Аня: {raw_note}" if (person == "anya" and raw_note) else raw_note
    rating_az = user_rating if person == "az" else None
    rating_anya = user_rating if person == "anya" else None
    source_label = "Импорт из профиля Vivino (Anna Zaigrina)" if person == "anya" else "Импорт из профиля Vivino (@artem_zaigrin)"

    return {
        "id": next_id,
        "_uid": f"vivino_{vintage_id or wine_id or next_id}",
        "_updatedAt": int(time.time() * 1000),
        "_userEdited": True,
        "wine_id": int(wine_id) if str(wine_id or "").isdigit() else None,
        "vintage_id": int(vintage_id) if str(vintage_id or "").isdigit() else None,
        "user_vintage_id": int(user_vintage_id) if (person == "az" and str(user_vintage_id or "").isdigit()) else None,
        "producer": producer,
        "name": wine_name or producer,
        "vintage": vintage_str,
        "style": style_code,
        "style_label": style_label,
        "grapes": grapes_str,
        "abv": "",
        "country": country_ru,
        "macro_region": region_name,
        "sub_region": region_name,
        "commune": region_name,
        "lieu_dit": "",
        "lat": lat,
        "lon": lon,
        "elevation": "",
        "soil": "",
        "vine_age": "",
        "aging": "",
        "rating": compute_pair_score(rating_az, rating_anya),
        "rating_az": rating_az,
        "rating_anya": rating_anya,
        "rating_az_parts": {"aroma": rating_az, "balance": rating_az, "finish": rating_az, "complexity": rating_az},
        "rating_anya_parts": {"aroma": rating_anya, "balance": rating_anya, "finish": rating_anya, "complexity": rating_anya},
        "vivino_avg": vivino_avg,
        "notes": formatted_note,
        "vivino_url": viv_url,
        "bottle_studio": bottle_studio,
        "photos": [bottle_studio],
        "appellation_rank": region_name,
        "geo_order": geo_order,
        "terroir_tier": "village_cotedor",
        "tasted_date": tasted_date,
        "purchased_at": "",
        "guide_source": source_label,
    }


def slug_to_words(s: str) -> str:
    return (s or "").replace("-", " ").strip()


def upsert_items_for_person(
    items: list[dict[str, Any]],
    data: dict[str, Any],
    *,
    person: str = "az",
    shared_only: bool = False,
    shared_since: str = "",
    geo_cache: dict[str, tuple[float, float]] | None = None,
) -> tuple[int, int]:
    """Upsert a list of Vivino records for `az` or `anya`. Returns (added_count, updated_count)."""
    if geo_cache is None:
        geo_cache = {}
    account = data.setdefault("account", {})
    deleted_map = account.get("deleted_wine_map") or {}
    deleted_vids = {str(x) for x in (account.get("deleted_vintage_ids") or [])}
    existing_wines = data.setdefault("wines", [])
    existing_dates = {str(w.get("tasted_date") or "")[:10] for w in existing_wines if w.get("tasted_date")}

    added = 0
    merged = 0
    score_field = "rating_anya" if person == "anya" else "rating_az"
    parts_field = "rating_anya_parts" if person == "anya" else "rating_az_parts"
    person_tag = "Ани" if person == "anya" else "Артёма"

    for item in items:
        raw_v = item.get("vintage")
        v_obj = raw_v if isinstance(raw_v, dict) else item
        raw_w = v_obj.get("wine") or item.get("wine")
        w_obj = raw_w if isinstance(raw_w, dict) else {}
        raw_winery = w_obj.get("winery") or v_obj.get("winery")
        winery_obj = raw_winery if isinstance(raw_winery, dict) else {}
        vid = (v_obj.get("id") if isinstance(raw_v, dict) else None) or item.get("vintage_id")
        wid = w_obj.get("id") or item.get("wine_id")
        uv_id = (item.get("id") if isinstance(raw_v, dict) else item.get("user_vintage_id")) if person == "az" else None
        producer = (winery_obj.get("name") or item.get("producer") or "").strip()
        name = (w_obj.get("name") or (v_obj.get("name") if isinstance(raw_v, dict) else None) or item.get("name") or "").strip()
        vintage = str((v_obj.get("year") if isinstance(raw_v, dict) else None) or item.get("vintage") or "N.V.").strip()

        match = find_matching_existing_wine(
            existing_wines,
            user_vintage_id=int(uv_id) if str(uv_id or "").isdigit() else None,
            vintage_id=int(vid) if str(vid or "").isdigit() else None,
            wine_id=int(wid) if str(wid or "").isdigit() else None,
            producer=producer,
            name=name,
            vintage=vintage,
        )

        raw_rating = item.get("rating")
        rf: float | None = None
        if raw_rating not in (None, ""):
            try:
                cand_r = round(float(str(raw_rating).replace(",", ".")), 2)
                if 1.0 <= cand_r <= 5.0:
                    rf = cand_r
            except Exception:
                rf = None

        note_val = str(item.get("note") or item.get("review") or "").strip()
        raw_date = str(item.get("created_at") or item.get("tasted_date") or "").strip()[:10]

        if match is not None:
            changed = False
            if rf is not None and match.get(score_field) != rf:
                match[score_field] = rf
                parts = match.get(parts_field)
                if not isinstance(parts, dict) or all(parts.get(k) is None for k in ("aroma", "balance", "finish", "complexity")):
                    match[parts_field] = {"aroma": rf, "balance": rf, "finish": rf, "complexity": rf}
                match["rating"] = compute_pair_score(match.get("rating_az"), match.get("rating_anya"), match.get("rating"))
                changed = True
            merged_note = merge_person_note(str(match.get("notes") or ""), note_val, person)
            if merged_note != str(match.get("notes") or ""):
                match["notes"] = merged_note
                changed = True
            if vid and not match.get("vintage_id") and str(vid).isdigit():
                match["vintage_id"] = int(vid)
                changed = True
            if wid and not match.get("wine_id") and str(wid).isdigit():
                match["wine_id"] = int(wid)
                changed = True
            if changed:
                match["_updatedAt"] = int(time.time() * 1000)
                match["_userEdited"] = True
                merged += 1
                print(f"[ОБНОВЛЕНА КАРТОЧКА ({person_tag})] {match.get('producer')} · {match.get('name')} -> {score_field}={rf}")
            continue

        if vid and str(vid) in deleted_vids:
            continue

        if person == "anya":
            if shared_since and re.match(r"^\d{4}-\d{2}-\d{2}$", raw_date) and raw_date < shared_since:
                continue
            if shared_only and not shared_since:
                if not (raw_date and raw_date in existing_dates):
                    continue

        next_id = max([19, *[int(w.get("id") or 0) for w in existing_wines]]) + 1
        while str(next_id) in deleted_map:
            next_id += 1

        rec = build_wine_record_from_vivino_item(
            item,
            next_id=next_id,
            geo_order=len(existing_wines) + 1,
            geo_cache=geo_cache,
            person=person,
        )
        if rec:
            existing_wines.insert(0, rec)
            added += 1
            print(f"[ИМПОРТ ({person_tag})] +{rec['id']}: {rec['producer']} · {rec['name']} ({rec['vintage']}) ★ {rf or '-'}")

    return added, merged


def import_from_csv(
    csv_path: Path,
    data: dict[str, Any],
    *,
    person: str = "az",
    shared_only: bool = False,
    shared_since: str = "",
) -> tuple[int, int]:
    if not csv_path.exists():
        raise FileNotFoundError(f"CSV-файл не найден: {csv_path}")

    parsed_items: list[dict[str, Any]] = []
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            producer = (row.get("Winery") or row.get("Producer") or "").strip()
            name = (row.get("Wine name") or row.get("Wine") or "").strip()
            vintage = (row.get("Vintage") or "").strip() or "N.V."
            if not producer and not name:
                continue
            link = (row.get("Link to wine") or "").strip()
            vid_match = re.search(r"/wines/(\d+)", link)
            wid_match = re.search(r"/w/(\d+)", link)
            parsed_items.append(
                {
                    "producer": producer,
                    "name": name,
                    "vintage": vintage,
                    "vintage_id": int(vid_match.group(1)) if vid_match else None,
                    "wine_id": int(wid_match.group(1)) if wid_match else None,
                    "region": row.get("Region") or "",
                    "country": row.get("Country") or "",
                    "regional_style": row.get("Regional wine style") or "",
                    "vivino_avg": row.get("Average rating") or None,
                    "rating": row.get("Your rating") or None,
                    "note": row.get("Your review") or row.get("Personal Note") or "",
                    "tasted_date": row.get("Scan date") or "",
                    "vivino_url": link or None,
                }
            )
    return upsert_items_for_person(
        parsed_items,
        data,
        person=person,
        shared_only=shared_only,
        shared_since=shared_since,
    )


def sync_collection(
    *,
    do_pull: bool = True,
    do_push: bool = False,
    csv_file: str | None = None,
    csv_person: str = "az",
    anya_csv_file: str | None = None,
    anya_handle: str = "",
    shared_only: bool = False,
    shared_since: str = "",
    strict: bool = False,
) -> None:
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    account = data.setdefault("account", {})
    partner = account.setdefault(
        "partner_account",
        {"name": "Anna Zaigrina", "handle": "", "user_id": None, "country_code": "LV", "shared_since": ""},
    )
    user_id = int(account.get("user_id") or 77968357)
    cellar_id = int(account.get("cellar_id") or 6491870)
    owner_handle = str(account.get("handle") or "artem.zaigrin").lstrip("@").replace("_", ".")

    creds = load_credentials()
    eff_shared_since = shared_since or creds.get("VIVINO_SHARED_SINCE", "") or str(partner.get("shared_since") or "")
    eff_anya_handle = (
        anya_handle
        or creds.get("VIVINO_ANYA_HANDLE", "")
        or str(partner.get("handle") or "")
    ).strip()
    if eff_anya_handle:
        m_u = re.search(r"/users/([a-zA-Z0-9._-]+)", eff_anya_handle)
        if m_u:
            eff_anya_handle = m_u.group(1)

    updated = False
    geo_cache: dict[str, tuple[float, float]] = {}

    if csv_file:
        add_c, upd_c = import_from_csv(
            Path(csv_file),
            data,
            person=csv_person,
            shared_only=(shared_only if csv_person == "anya" else False),
            shared_since=(eff_shared_since if csv_person == "anya" else ""),
        )
        if add_c or upd_c:
            updated = True

    if anya_csv_file:
        add_a, upd_a = import_from_csv(
            Path(anya_csv_file),
            data,
            person="anya",
            shared_only=shared_only,
            shared_since=eff_shared_since,
        )
        if add_a or upd_a:
            updated = True

    if do_pull or do_push:
        session, headers, is_authed, auth_diag = create_vivino_session(creds)
        for d in auth_diag:
            print(f"[VIVINO AUTH] {d}")

        if do_pull:
            remote_items, pull_diag = fetch_vivino_user_items(
                session,
                headers,
                user_id=user_id,
                cellar_id=cellar_id,
                seo_name=owner_handle,
            )
            for d in pull_diag:
                print(f"[VIVINO PULL AZ] {d}")

            if remote_items:
                print(f"[OK] Получено записей из профиля Артёма: {len(remote_items)}")
                add_az, upd_az = upsert_items_for_person(remote_items, data, person="az", geo_cache=geo_cache)
                if add_az or upd_az:
                    updated = True

            # Auto-discover or pull Anna Zaigrina's profile if session is authenticated
            if is_authed and not eff_anya_handle:
                discovered = discover_partner_handle(session, owner_handle, partner.get("name") or "Anna Zaigrina")
                if discovered:
                    eff_anya_handle = discovered
                    partner["handle"] = discovered
                    updated = True
                    print(f"[OK] В подписках найден профиль Ани: {discovered}")

            anya_items: list[dict[str, Any]] = []
            if eff_anya_handle or partner.get("user_id"):
                anya_items, anya_diag = fetch_vivino_user_items(
                    session,
                    headers,
                    user_id=int(partner["user_id"]) if str(partner.get("user_id") or "").isdigit() else None,
                    cellar_id=None,
                    seo_name=eff_anya_handle,
                )
                for d in anya_diag:
                    print(f"[VIVINO PULL ANYA] {d}")
                if anya_items:
                    print(f"[OK] Получено записей из профиля Ани ({eff_anya_handle}): {len(anya_items)}")
                    add_an, upd_an = upsert_items_for_person(
                        anya_items,
                        data,
                        person="anya",
                        shared_only=shared_only,
                        shared_since=eff_shared_since,
                        geo_cache=geo_cache,
                    )
                    if add_an or upd_an:
                        updated = True

            if strict and not csv_file and not anya_csv_file and not is_authed and not remote_items and not anya_items:
                print(
                    "[ERROR] Не удалось прочитать профиль Vivino (CloudFront HTTP 403 / требуется сессия VIVINO_COOKIE "
                    "или прямой импорт CSV/ссылок через окно «Облако» в приложении).",
                    file=sys.stderr,
                )
                raise SystemExit(2)

        if do_push and is_authed:
            for w in data["wines"]:
                vid = w.get("vintage_id")
                if not vid:
                    continue
                try:
                    check = session.get(f"https://www.vivino.com/api/vintages/{vid}/user_vintages", headers=headers, timeout=15)
                    items = check.json().get("Change", []) if check.status_code == 200 else []
                except Exception:
                    items = []
                if items:
                    uv_id = items[0].get("id")
                    if uv_id and w.get("user_vintage_id") != uv_id:
                        w["user_vintage_id"] = uv_id
                        updated = True
                    continue

                c_res = session.post(
                    f"https://www.vivino.com/api/cellars/{cellar_id}/vintages/{vid}",
                    headers=headers,
                    json={"bottle_State": "drank", "count": 1},
                    timeout=15,
                )
                eff_rating = w.get("rating_az") if w.get("rating_az") is not None else w.get("rating")
                uv_res = session.post(
                    f"https://www.vivino.com/api/vintages/{vid}/user_vintages",
                    headers=headers,
                    json={"vintage_id": vid, "rating": eff_rating, "note": w.get("notes") or ""},
                    timeout=15,
                )
                if uv_res.status_code in (200, 201):
                    uv_id = (uv_res.json().get("Change") or {}).get("id")
                    w["user_vintage_id"] = uv_id
                    updated = True
                    print(f"[ЭКСПОРТ В VIVINO] {w['producer']} · {w['name']} -> user_vintage_id={uv_id} (cellar HTTP {c_res.status_code})")

    if updated:
        account["last_synced"] = dt.date.today().isoformat()
        account["updated_at_ms"] = int(time.time() * 1000)
        DATA_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"[OK] Обновлён файл wines_data.json (всего вин: {len(data['wines'])})")
    else:
        print("[OK] Новых изменений для записи в wines_data.json нет.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Двусторонняя синхронизация AZ Wine Diary с Vivino (Артём + Аня)")
    parser.add_argument("--check", action="store_true", help="Только чтение и импорт новых вин из Vivino")
    parser.add_argument("--sync", action="store_true", help="Экспорт новых бутылок из дневника в Vivino")
    parser.add_argument("--bidirectional", action="store_true", help="Двусторонняя синхронизация (импорт + экспорт)")
    parser.add_argument("--import-csv", type=str, default=None, help="Путь к CSV-выгрузке из Vivino (full_wine_list.csv)")
    parser.add_argument("--person", choices=("az", "anya"), default="az", help="Чей профиль импортируется из --import-csv (az или anya)")
    parser.add_argument("--import-anya-csv", type=str, default=None, help="Путь к CSV-выгрузке Vivino Ани (Anna Zaigrina)")
    parser.add_argument("--anya-handle", type=str, default="", help="Ник или URL профиля Ани в Vivino")
    parser.add_argument("--shared-only", action="store_true", help="Для новых вин Ани переносить только совпадающие по дате/бутылке совместные дегустации")
    parser.add_argument("--shared-since", type=str, default="", help="Переносить все вина Ани начиная с даты YYYY-MM-DD (плюс обновлять оценки общих бутылок)")
    parser.add_argument("--strict", action="store_true", help="Возвращать ненулевой код выхода, если Vivino отклонил авторизацию и чтение")
    parser.add_argument("--search", type=str, help="Поиск вина в каталоге Vivino (Algolia)")
    args = parser.parse_args()

    if args.search:
        search_vivino(args.search)
    elif args.bidirectional:
        sync_collection(
            do_pull=True,
            do_push=True,
            csv_file=args.import_csv,
            csv_person=args.person,
            anya_csv_file=args.import_anya_csv,
            anya_handle=args.anya_handle,
            shared_only=args.shared_only,
            shared_since=args.shared_since,
            strict=args.strict,
        )
    elif args.sync:
        sync_collection(
            do_pull=False,
            do_push=True,
            csv_file=args.import_csv,
            csv_person=args.person,
            anya_csv_file=args.import_anya_csv,
            anya_handle=args.anya_handle,
            shared_only=args.shared_only,
            shared_since=args.shared_since,
            strict=args.strict,
        )
    else:
        do_remote_pull = args.check or (not args.import_csv and not args.import_anya_csv)
        sync_collection(
            do_pull=do_remote_pull,
            do_push=False,
            csv_file=args.import_csv,
            csv_person=args.person,
            anya_csv_file=args.import_anya_csv,
            anya_handle=args.anya_handle,
            shared_only=args.shared_only,
            shared_since=args.shared_since,
            strict=args.strict,
        )
