import re
from datetime import date
from statistics import mean

from fastapi import APIRouter, HTTPException
from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError

from ..auth import ActiveUser, limit
from ..database import DB
from ..models import Daily, Interview, Job, Resume, Turn, now
from ..schemas import Answer, ResponseText, Start
from ..services.coach import GUIDES, grade, prompt
from ..services.conversation import advance, opening
from ..services.matcher_service import active_resume, rank
from .jobs import card, find_job

router = APIRouter()


def find_session(db, uid, sid):
    s = db.scalar(select(Interview).where(Interview.id == sid, Interview.user_id == uid))
    if not s:
        raise HTTPException(404, "Interview not found.")
    return s


def turns(db, s):
    return list(db.scalars(select(Turn).where(Turn.session_id == s.id).order_by(Turn.position)))


def summary(s, j):
    return {
        "id": s.id,
        "job": card(j),
        "state": s.state,
        "mode": s.mode,
        "method": s.method,
        "score": s.overall_score,
        "created": s.created_at,
        "finished": s.finished_at,
    }


def report(db, s, compact=False):
    data = summary(s, db.get(Job, s.job_id))
    if compact and s.state == "ASKING":
        # Only send the latest review and the new question on each advance.
        rows = list(
            reversed(
                list(
                    db.scalars(
                        select(Turn)
                        .where(Turn.session_id == s.id)
                        .order_by(Turn.position.desc())
                        .limit(2)
                    )
                )
            )
        )
        data["answered_count"] = rows[-1].position if rows else 0
    else:
        rows = turns(db, s)
        done = [t for t in rows if t.score_json]
        data["answered_count"] = len(done)
        # An older installation may have queued multiple future questions.
        pending = [t for t in rows if t.user_answer is None]
        rows = done + (pending[:1] if s.state == "ASKING" else [])
    data["turns"] = [
        {
            "id": t.id,
            "stage": t.turn_type,
            "question": t.question,
            "answer": t.user_answer,
            "feedback": t.score_json,
            "focus": t.focus,
        }
        for t in rows
    ]
    if compact and s.state == "ASKING":
        return data
    if done:
        data["rubric"] = {
            name: round(mean(t.score_json[name] for t in done), 1)
            for name in ["correctness", "clarity", "relevance_to_jd"]
        }
        weakest = sorted(done, key=lambda t: t.score_json["overall_score"])[:2]
        data["practice"] = [
            {"stage": t.turn_type, "focus": t.focus, "hint": t.score_json["ideal_answer_hint"]}
            for t in weakest
        ]
    return data


@router.get("/interviews")
def list_sessions(user: ActiveUser, db: DB):
    return [
        summary(s, j)
        for s, j in db.execute(
            select(Interview, Job)
            .join(Job, Interview.job_id == Job.id)
            .where(Interview.user_id == user.id, Interview.state != "ENDED")
            .order_by(Interview.created_at.desc())
        )
    ]


@router.post("/interviews/start")
def start(payload: Start, user: ActiveUser, db: DB):
    limit(("start", user.id), 8)
    job = find_job(db, user.id, payload.job_id)
    r = db.scalar(select(Resume).where(Resume.id == payload.resume_id, Resume.user_id == user.id))
    if not r:
        raise HTTPException(404, "Upload a resume first.")
    (stage, q, focus), method = opening(r, job, user.role_level, user.gemini)
    session = Interview(
        user_id=user.id, job_id=job.id, resume_id=r.id, mode=payload.mode, method=method
    )
    db.add(session)
    db.flush()
    db.add(Turn(session_id=session.id, turn_type=stage, position=0, question=q, focus=focus))
    db.commit()
    return report(db, session)


@router.get("/interviews/{sid}/report")
def get_report(sid: int, user: ActiveUser, db: DB):
    return report(db, find_session(db, user.id, sid))


def claim_session(db, s, **values):
    # Both ending and submitting take the same row lock, after external calls.
    # If ending wins, a delayed AI response cannot reopen the interview.
    changed = db.execute(
        update(Interview)
        .where(Interview.id == s.id, Interview.user_id == s.user_id, Interview.state == "ASKING")
        .values(**values)
        .execution_options(synchronize_session=False)
    )
    db.refresh(s)
    return bool(changed.rowcount)


def finish(db, s):
    if claim_session(db, s, state="REPORT", finished_at=now()):
        db.execute(delete(Turn).where(Turn.session_id == s.id, Turn.user_answer.is_(None)))
        scores = [
            row["overall_score"]
            for row in db.scalars(select(Turn.score_json).where(Turn.session_id == s.id))
            if row
        ]
        if scores:
            s.overall_score = round(mean(scores), 1)
        else:
            # A zero-answer exit has no score and stays out of history and charts.
            s.state = "ENDED"
        db.commit()
    return report(db, s)


@router.post("/interviews/{sid}/end")
def end(sid: int, user: ActiveUser, db: DB):
    return finish(db, find_session(db, user.id, sid))


@router.post("/interviews/{sid}/answer")
def submit(sid: int, payload: ResponseText, user: ActiveUser, db: DB, compact: bool = False):
    s = find_session(db, user.id, sid)
    if s.state != "ASKING":
        raise HTTPException(409, "This interview has ended.")
    t = db.scalar(
        select(Turn)
        .where(Turn.session_id == sid, Turn.user_answer.is_(None))
        .order_by(Turn.position)
    )
    if t is None or t.id != payload.turn_id:
        raise HTTPException(409, "This question is no longer active. Reopen the interview.")
    if re.fullmatch(
        r"/?(?:please |i (?:want|need|would like) to |i['’]d like to |can we |let['’]s )?"
        r"(?:quit|exit|end|stop)(?: (?:the |this |my )?(?:mock )?interview)?(?: now| please| here)?[.!?]?",
        payload.answer,
        re.I,
    ):
        return finish(db, s)
    job = db.get(Job, s.job_id)
    resume = db.get(Resume, s.resume_id)
    recent = []
    enabled = user.gemini
    if enabled:
        try:
            limit(("gemini-answer", user.id), 30)
        except HTTPException:
            # Keep the conversation moving locally if the cloud budget is exhausted.
            enabled = False
    if enabled:
        rows = db.execute(
            select(Turn.question, Turn.user_answer)
            .where(Turn.session_id == sid, Turn.user_answer.is_not(None))
            .order_by(Turn.position.desc())
            .limit(5)
        ).all()
        recent = [{"question": q, "answer": a[:900]} for q, a in reversed(rows)]
    past = db.execute(
        select(Turn.question, Turn.focus)
        .where(Turn.session_id == sid, Turn.position <= t.position)
        .order_by(Turn.position)
    ).all()
    db.commit()
    result, (stage, question, focus), method = advance(
        resume, job, t, payload.answer, past, recent, user.role_level, enabled
    )
    if not claim_session(db, s, method=method):
        raise HTTPException(409, "This interview has ended.")
    changed = db.execute(
        update(Turn)
        .where(Turn.session_id == sid, Turn.id == t.id, Turn.user_answer.is_(None))
        .values(user_answer=payload.answer, score_json=result)
    )
    if not changed.rowcount:
        raise HTTPException(409, "This answer has already been saved.")
    # Retire unused legacy questions only after accepting the active answer.
    db.execute(
        delete(Turn).where(
            Turn.session_id == sid, Turn.position > t.position, Turn.user_answer.is_(None)
        )
    )
    db.add(
        Turn(
            session_id=sid, position=t.position + 1, turn_type=stage, question=question, focus=focus
        )
    )
    db.commit()
    return report(db, s, compact)


def today_challenge(db, user):
    query = select(Daily).where(Daily.user_id == user.id, Daily.challenge_date == date.today())
    challenge = db.scalar(query)
    if not challenge:
        jobs, scores = rank(db, user.id, active_resume(db, user.id))
        top = sorted(jobs, key=lambda j: -scores.get(str(j.id), {}).get("score", 0))[:20]
        targets = list(
            dict.fromkeys(s for j in top for s in scores.get(str(j.id), {}).get("missing", []))
        )
        targets = [s for s in targets if s in GUIDES] or targets or list(GUIDES)
        skill = targets[date.today().toordinal() % len(targets)]
        challenge = Daily(
            user_id=user.id, challenge_date=date.today(), question=prompt(skill)[0], focus=skill
        )
        db.add(challenge)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            challenge = db.scalar(query)
    return challenge


def daily_data(d):
    return {
        "date": d.challenge_date,
        "question": d.question,
        "focus": d.focus,
        "answer": d.user_answer,
        "score": d.score,
        "feedback": d.feedback,
    }


@router.get("/daily/warmup")
def warmup(user: ActiveUser, db: DB):
    return daily_data(today_challenge(db, user))


@router.post("/daily/warmup")
def answer(data: Answer, user: ActiveUser, db: DB):
    d = today_challenge(db, user)
    if d.user_answer:
        raise HTTPException(409, "You already completed today's warm-up.")
    feedback = grade(d.question, d.focus, data.answer, "Warm-up", enabled=user.gemini)
    result = db.execute(
        update(Daily)
        .where(Daily.id == d.id, Daily.user_answer.is_(None))
        .values(user_answer=data.answer, score=feedback["overall_score"], feedback=feedback)
    )
    if not result.rowcount:
        raise HTTPException(409, "You already completed today's warm-up.")
    db.commit()
    db.refresh(d)
    return daily_data(d)
