from hashlib import sha256

from fastapi import APIRouter, HTTPException, UploadFile
from sqlalchemy import delete, select

from ..auth import ActiveUser, limit
from ..database import DB
from ..models import Daily, Resume, now
from ..schemas import ResumeText
from ..services.matcher_service import active_resume
from ..services.parser_service import extract, parse

router = APIRouter(prefix="/resumes")


def info(r):
    return (
        dict(
            id=r.id,
            filename=r.filename,
            text=r.raw_text,
            method=r.method,
            updated=r.updated_at,
            **r.parsed_json,
        )
        if r
        else None
    )


@router.get("/current")
def get(user: ActiveUser, db: DB):
    return info(active_resume(db, user.id))


def save(db, user, filename, text):
    if user.demo:
        raise HTTPException(403, "Create your own account to upload a personal resume.")
    limit(("resume", user.id), 8)
    digest = sha256(text.encode()).hexdigest()
    method = "Gemini" if user.gemini else "Local"
    r = db.scalar(
        select(Resume).where(
            Resume.user_id == user.id, Resume.digest == digest, Resume.method == method
        )
    )
    if not r:
        data, source = parse(text, user.gemini)
        r = Resume(user_id=user.id, raw_text=text, digest=digest, parsed_json=data, method=source)
        db.add(r)
    r.filename = filename
    r.updated_at = now()
    db.execute(delete(Daily).where(Daily.user_id == user.id, Daily.user_answer.is_(None)))
    db.commit()
    return info(r)


@router.post("/upload")
def upload(file: UploadFile, user: ActiveUser, db: DB):
    filename = (file.filename or "resume")[:255]
    return save(db, user, filename, extract(filename, file.file.read(5242881)))


@router.post("/text")
def paste(data: ResumeText, user: ActiveUser, db: DB):
    return save(db, user, "Resume text", data.text)
