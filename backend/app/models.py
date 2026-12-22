import secrets
from datetime import UTC, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
)

from .database import Base


def now():
    return datetime.now(UTC).replace(tzinfo=None)


def pk():
    return Column(Integer, primary_key=True)


def fk(table):
    return Column(
        Integer, ForeignKey(f"{table}.id", ondelete="CASCADE"), nullable=False, index=True
    )


class User(Base):
    __tablename__ = "users"
    id = pk()
    name = Column(String(80), nullable=False)
    email = Column(String(254), unique=True, nullable=False)
    password_hash = Column(Text, nullable=False)
    role_level = Column(String(15), default="fresher")
    current_streak = Column(Integer, default=0)
    last_active_date = Column(Date)
    gemini = Column(Boolean, default=False)
    demo = Column(Boolean, default=False)
    session_version = Column(Integer, default=lambda: secrets.randbelow(2**30))


class ProfilePhoto(Base):
    __tablename__ = "profile_photos"
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    version = Column(String(32), nullable=False)
    image = Column(LargeBinary, nullable=False)


class Resume(Base):
    __tablename__ = "resumes"
    id = pk()
    user_id = fk("users")
    filename = Column(Text)
    raw_text = Column(Text)
    digest = Column(String(64))
    parsed_json = Column(JSON)
    method = Column(String(20))
    updated_at = Column(DateTime, default=now)
    matches = Column(JSON)


class Job(Base):
    __tablename__ = "jobs"
    id = pk()
    external_id = Column(String(240), unique=True)
    title = Column(Text)
    company = Column(Text)
    location = Column(Text)
    description = Column(Text)
    required_skills = Column(JSON)
    apply_url = Column(Text)
    source = Column(Text)
    level = Column(String(20))
    published = Column(String(32))
    active = Column(Boolean, default=True)
    synced = Column(DateTime, default=now)
    # Private, manually imported listings are visible only to their owner.
    owner_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True)


class Application(Base):
    __tablename__ = "applications"
    id = pk()
    user_id = fk("users")
    job_id = fk("jobs")
    match_score = Column(Integer)
    status = Column(String(20))
    applied_at = Column(DateTime)
    updated_at = Column(DateTime, default=now)
    notes = Column(Text, default="")
    __table_args__ = (UniqueConstraint("user_id", "job_id"),)


class Interview(Base):
    __tablename__ = "interview_sessions"
    id = pk()
    user_id = fk("users")
    resume_id = fk("resumes")
    job_id = fk("jobs")
    mode = Column(String(20))
    method = Column(String(20))
    state = Column(String(20), default="ASKING")
    overall_score = Column(Float)
    created_at = Column(DateTime, default=now)
    finished_at = Column(DateTime)


class Turn(Base):
    __tablename__ = "interview_turns"
    id = pk()
    session_id = fk("interview_sessions")
    turn_type = Column(String(80))
    position = Column(Integer)
    question = Column(Text)
    focus = Column(Text)
    user_answer = Column(Text)
    score_json = Column(JSON)
    created_at = Column(DateTime, default=now)
    __table_args__ = (UniqueConstraint("session_id", "position"),)


class Daily(Base):
    __tablename__ = "daily_challenges"
    id = pk()
    user_id = fk("users")
    question = Column(Text)
    focus = Column(Text)
    user_answer = Column(Text)
    score = Column(Float)
    feedback = Column(JSON)
    challenge_date = Column(Date)
    __table_args__ = (UniqueConstraint("user_id", "challenge_date"),)
