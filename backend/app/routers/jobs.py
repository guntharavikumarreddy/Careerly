from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, HTTPException
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError

from .. import config
from ..auth import ActiveUser, limit
from ..database import DB
from ..models import Application, Job, now
from ..schemas import Listing, Tracking
from ..services import feed
from ..services.discovery import COUNTRIES, category, countries
from ..services.matcher_service import active_resume, job_skills, rank, visible
from ..services.verification import confirm

router = APIRouter()


def find_job(db, uid, jid):
    j = db.scalar(select(Job).where(Job.id == jid, visible(uid)))
    if not j:
        raise HTTPException(404, "This job is unavailable.")
    return j


def card(j):
    return {
        "id": j.id,
        "title": j.title,
        "company": j.company,
        "location": j.location,
        "skills": j.required_skills,
        "url": j.apply_url if j.owner_id is not None else None,
        "countries": countries(j.location),
        "category": category(j.title),
        "synced": j.synced if j.owner_id is None else None,
        "source": j.source,
        "level": j.level,
        "published": j.published,
        "active": j.active,
    }


@router.get("/jobs/matched")
def matched(user: ActiveUser, db: DB):
    resume = active_resume(db, user.id)
    jobs, scores = rank(db, user.id, resume)
    data = [{**card(j), **scores.get(str(j.id), {})} for j in jobs]
    data.sort(key=lambda item: (item.get("score", -1), item["published"]), reverse=True)
    return {
        "jobs": data,
        "countries": {c: COUNTRIES[c] for j in data for c in j["countries"]},
        "syncing": feed.guard.locked(),
        "can_sync": config.SYNC,
        "synced": max((j.synced for j in jobs if not j.owner_id), default=None),
    }


@router.post("/jobs/sync")
def sync(tasks: BackgroundTasks, user: ActiveUser):
    if not config.SYNC:
        raise HTTPException(400, "Live sync is disabled.")
    if not feed.guard.locked():
        limit("refresh", 1, 300)
        tasks.add_task(feed.refresh)
    return {"ok": True}


@router.post("/jobs")
def add_job(payload: Listing, user: ActiveUser, db: DB):
    limit(("import", user.id), 15)
    j = Job(
        **payload.model_dump(exclude={"apply_url"}),
        owner_id=user.id,
        source="Imported",
        apply_url=str(payload.apply_url) if payload.apply_url else None,
        external_id=str(uuid4()),
        required_skills=job_skills(payload.title, payload.description),
        level=feed.level(payload.title, payload.description),
        published=now().date().isoformat(),
    )
    db.add(j)
    db.commit()
    return card(j)


@router.get("/jobs/{jid}")
def detail(jid: int, user: ActiveUser, db: DB):
    job = find_job(db, user.id, jid)
    _, scores = rank(db, user.id, active_resume(db, user.id))
    return dict(**card(job), **scores.get(str(jid), {}), description=job.description)


@router.post("/jobs/{jid}/verify")
def verify_job(jid: int, user: ActiveUser, db: DB):
    job = find_job(db, user.id, jid)
    if job.owner_id is not None or job.source != "Greenhouse":
        return {"status": "imported"}
    if not config.SYNC:
        return {"status": "offline"}
    limit(("job-check", user.id), 60)
    company, external_id = job.company, job.external_id
    db.commit()
    status, post = confirm(company, external_id)
    if status == "confirmed":
        return {
            "status": status,
            "url": post["absolute_url"],
            "title": post["title"].strip(),
            "checked": now(),
        }
    if status == "closed" and job.active:
        job.active = False
        db.commit()
    return {"status": status}


@router.get("/applications")
def applications(user: ActiveUser, db: DB):
    rows = db.execute(
        select(Application, Job)
        .join(Job, Application.job_id == Job.id)
        .where(Application.user_id == user.id)
        .order_by(Application.updated_at.desc())
    )
    return [
        dict(
            **card(j),
            score=a.match_score,
            status=a.status,
            notes=a.notes,
            updated_at=a.updated_at,
            applied_at=a.applied_at,
        )
        for a, j in rows
    ]


@router.post("/applications/track")
def track(payload: Tracking, user: ActiveUser, db: DB):
    j = find_job(db, user.id, payload.job_id)
    a = db.scalar(
        select(Application).where(Application.user_id == user.id, Application.job_id == j.id)
    )
    if not a:
        _, scores = rank(db, user.id, active_resume(db, user.id))
        a = Application(
            user_id=user.id, job_id=j.id, match_score=scores.get(str(j.id), {}).get("score")
        )
        db.add(a)
    if not payload.from_link or a.status is None:
        a.status = payload.status
    if a.status not in ("Saved", "Rejected") and not a.applied_at:
        a.applied_at = now()
    if payload.notes is not None:
        a.notes = payload.notes
    a.updated_at = now()
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "This role is already tracked. Refresh to view it.")
    return {"status": a.status}


@router.delete("/applications/{jid}")
def discard(jid: int, user: ActiveUser, db: DB):
    db.execute(delete(Application).where(Application.job_id == jid, Application.user_id == user.id))
    db.commit()
    return {"ok": True}
