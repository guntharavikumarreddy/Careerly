from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator


class Clean(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, allow_inf_nan=False)


class Login(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(min_length=8, max_length=160)

    @field_validator("email")
    @classmethod
    def check(cls, email):
        import re

        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email.strip()):
            raise ValueError("Enter a valid email address")
        return email.strip().lower()


class Register(Login):
    name: str = Field(min_length=1, max_length=80)
    role_level: Literal["fresher", "experienced"] = "fresher"

    @field_validator("name")
    @classmethod
    def clean_name(cls, v):
        if not v.strip():
            raise ValueError("Enter your name")
        return v.strip()


class Settings(Clean):
    name: str = Field(min_length=1, max_length=80)
    role_level: Literal["fresher", "experienced"]
    gemini: bool


class Project(Clean):
    name: str = Field(min_length=1, max_length=160)
    tech_stack: list[str] = Field(max_length=40)
    summary: str = Field(max_length=1000)


class Parsed(Clean):
    candidate_level: Literal["fresher", "experienced"]
    core_skills: list[str] = Field(max_length=100)
    projects: list[Project] = Field(max_length=12)
    education: str = Field(max_length=1200)
    years_experience: float = Field(ge=0, le=85)


class ResumeText(Clean):
    text: str = Field(min_length=40, max_length=60000)


class Listing(Clean):
    company: str = Field(min_length=1, max_length=120)
    title: str = Field(min_length=2, max_length=180)
    location: str = Field(min_length=2, max_length=200)
    description: str = Field(min_length=40, max_length=15000)
    apply_url: HttpUrl | None = None


class Tracking(Clean):
    job_id: int
    status: Literal["Saved", "Applied", "Interview", "Offer", "Rejected"]
    notes: str | None = Field(default=None, max_length=3000)
    from_link: bool = False


class Start(Clean):
    job_id: int
    resume_id: int
    mode: Literal["text", "voice"] = "text"


class Answer(Clean):
    answer: str = Field(min_length=1, max_length=6000)


class ResponseText(Answer):
    turn_id: int


class Question(Clean):
    question: str = Field(min_length=12, max_length=750)


class NextQuestion(Question):
    stage: Literal[
        "Project deep dive",
        "Technical skills",
        "Role scenario",
        "Skill gap",
        "Behavioral",
        "Follow-up",
    ]
    focus: str = Field(min_length=1, max_length=120)


class Grade(Clean):
    correctness: float = Field(ge=0, le=10)
    clarity: float = Field(ge=0, le=10)
    relevance_to_jd: float = Field(ge=0, le=10)
    overall_score: float = Field(ge=0, le=10)
    strengths: str = Field(min_length=1, max_length=1200)
    missing_points: str = Field(min_length=1, max_length=1200)
    ideal_answer_hint: str = Field(min_length=1, max_length=1400)
    follow_up_question: str = Field(max_length=500)


class InterviewStep(Clean):
    feedback: Grade
    next_question: NextQuestion
