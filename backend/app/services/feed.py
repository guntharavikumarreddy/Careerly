"""Read a bounded, diversified sample from public Greenhouse job boards."""

import html
import json
import logging
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from threading import Lock

import requests
from bs4 import BeautifulSoup
from sqlalchemy import delete, func, select, update

from ..config import ROOT
from ..database import Session
from ..models import Job, User, now
from .discovery import category, countries
from .matcher_service import job_skills
from .verification import valid_post

companies = [
    "Stripe",
    "Figma",
    "Reddit",
    "Discord",
    "Dropbox",
    "Coinbase",
    "Airbnb",
    "GitLab",
    "Databricks",
    "Pinterest",
    "Cloudflare",
]
seed = ROOT / "openings.json"
guard = Lock()
log = logging.getLogger("uvicorn.error")
early = re.compile(
    r"\b(?:interns?|internships?|new grad(?:uate)?|entry.level|junior|apprentice|campus|graduate|early career|engineer i|university grad)\b",
    re.IGNORECASE,
)
senior = re.compile(
    r"\b(?:staff|sr\.?|senior|lead|principal|head|director|manager|ii|iii|iv|vp)\b", re.IGNORECASE
)
tech = re.compile(
    r"frontend|front.end|full.?stack|software|backend|back.end|engineer|developer|data|design|machine learning|product|analyst",
    re.IGNORECASE,
)


def level(title, desc):
    if early.search(title):
        return "Entry level"
    if senior.search(title) or re.search(r"\b(?:[3-9]|1\d)\+?\s+years?\b", desc, re.IGNORECASE):
        return "Experienced"
    if re.search(r"\b[01][–\-+ ]{0,2}[12]?\s+years?\b", desc, re.IGNORECASE):
        return "Entry level"
    return "Open level"


def location(j):
    loc = j["location"]["name"].strip()
    if loc in ("N/A", "In-Office", "Hybrid", "", "LOCATION", "na", "Distributed"):
        offices = ", ".join(off["name"] for off in j.get("offices", []) if off.get("name"))
        loc = offices or loc or "See listing"
    return loc


def listing(j, company):
    title = html.unescape(j["title"]).strip()
    loc = location(j)
    soup = BeautifulSoup(html.unescape(j["content"]), "html.parser")
    for tag in soup.select(".content-intro, .content-conclusion, .content-pay-transparency"):
        tag.decompose()
    for tag in soup.find_all(["p", "li", "h2", "h3", "h4", "br"]):
        tag.insert_after("\n")
    desc = "\n".join(
        " ".join(line.split()) for line in soup.get_text(" ").splitlines() if line.strip()
    )
    desc = re.split(
        "Equal Opportunity Employer|Accommodations for candidates|Our Commitment to Inclusion|Benefits at |Pay and benefits",
        desc,
        flags=re.IGNORECASE,
    )[0].strip()[:9000]
    return {
        "external_id": f"gh:{company}:{j['id']}",
        "title": title,
        "company": company,
        "location": loc,
        "description": desc,
        "required_skills": job_skills(title, desc),
        "apply_url": j["absolute_url"],
        "source": "Greenhouse",
        "level": level(title, desc),
        "published": (j.get("first_published") or j["updated_at"])[:10],
    }


def choose(items, company, n=64):
    pool = sorted(
        (
            j
            for j in items
            if j.get("content")
            and valid_post(company, j)
            and j.get("language", "en").startswith("en")
        ),
        key=lambda j: j["updated_at"],
        reverse=True,
    )
    seen, chosen = set(), []

    def take(test, count):
        for j in pool:
            if count <= 0 or len(chosen) >= n:
                break
            name = j["title"].strip()
            place = location(j)
            key = (name.casefold(), place.casefold())
            if key in seen or not test(name, place):
                continue
            seen.add(key)
            data = listing(j, company)
            if len(data["description"]) < 100:
                continue
            chosen.append(data)
            represented.update(countries(place))
            functions.add(category(name))
            pairs.update((c, category(name)) for c in countries(place))
            count -= 1

    represented, functions, pairs = set(), set(), set()
    take(lambda t, place: any(c not in represented for c in countries(place) if c != "XX"), n)
    take(lambda t, place: category(t) not in functions, 14)
    take(
        lambda t, location: (
            re.search(r"front.?end|full.?stack|web developer|ui engineer", t, re.IGNORECASE)
            and not senior.search(t)
        ),
        3,
    )
    take(lambda t, location: early.search(t) and tech.search(t), 6)
    take(
        lambda t, location: (
            tech.search(t)
            and re.search(
                "india|bengaluru|bangalore|hyderabad|delhi|pune|mumbai", location, re.IGNORECASE
            )
        ),
        5,
    )
    take(lambda t, place: any((c, category(t)) not in pairs for c in countries(place)), 18)
    take(lambda t, location: tech.search(t) and not senior.search(t), 5)
    take(lambda t, location: early.search(t), 3)
    take(lambda t, location: True, n)
    return chosen


def fetch(company):
    try:
        url = "https://boards-api.greenhouse.io/v1/boards/" + company.lower() + "/jobs"
        r = requests.get(url, params={"content": "true"}, timeout=(5, 18), allow_redirects=False)
        r.raise_for_status()
        items = r.json()["jobs"]
        result = choose(items, company)
        return company, result if result or items == [] else None
    except Exception as exc:
        log.warning("Keeping cached %s listings (%s)", company, type(exc).__name__)
        return company, None


def install(rows, sync_time, company=None):
    with Session() as db:
        if company:
            db.execute(
                update(Job)
                .where(Job.company == company, Job.owner_id.is_(None))
                .values(active=False)
            )
        existing = {
            j.external_id: j
            for j in db.scalars(
                select(Job).where(Job.external_id.in_([r["external_id"] for r in rows]))
            )
        }
        for row in rows:
            j = existing.get(row["external_id"]) or Job()
            for k, v in row.items():
                setattr(j, k, v)
            j.active, j.synced = True, sync_time
            db.add(j)
        db.commit()


def bootstrap():
    from datetime import datetime

    data = json.loads(seed.read_text(encoding="utf8"))
    retrieved = datetime.fromisoformat(data["retrieved"])
    with Session() as db:
        last = db.scalar(select(func.max(Job.synced)).where(Job.owner_id.is_(None)))
    if not last:
        install(data["jobs"], retrieved)
    elif last < retrieved:
        # Upgrade an older snapshot while preserving private jobs and tracked job IDs.
        for company in companies:
            group = [row for row in data["jobs"] if row["company"] == company]
            if group:
                install(group, retrieved, company)


def refresh():
    if not guard.acquire(False):
        return 0
    try:
        count = 0
        with ThreadPoolExecutor(3) as pool:
            for company, rows in pool.map(fetch, companies):
                if rows is not None:
                    install(rows, now(), company)
                    count += len(rows)
        with Session() as db:
            db.execute(
                delete(User).where(
                    User.demo, User.last_active_date < date.today() - timedelta(days=7)
                )
            )
            db.commit()
        return count
    finally:
        guard.release()
