"""Isolated sample workspace. No real account is populated with example activity."""

from datetime import date, timedelta
from secrets import token_hex

from ..models import Application, Interview, Resume, Turn, User, now
from .coach import prompt
from .matcher_service import rank
from .parser_service import parse

SAMPLE = """Alex Morgan
Full Stack Software Engineer with 3 years of experience in frontend product development.
Skills: TypeScript, JavaScript, React, Node.js, Next.js, HTML, CSS, Python, SQL, REST APIs,
GraphQL, Git, Figma, PostgreSQL, Docker, AWS, Testing, System Design, UI, UX, Accessibility, Performance,
Communication, Collaboration, Security, Design Systems, Agile, Go, Roadmaps, Leadership, AI.
Projects
Flowboard: Built a collaborative project dashboard in React, TypeScript and GraphQL with live updates.
Cartwise: Designed an accessible ecommerce checkout with Node.js, PostgreSQL and automated testing.
Education
B.S. Computer Science, 2023"""


def create_sample(db):
    u = User(
        name="Alex Morgan",
        email=token_hex(16) + "@sample.invalid",
        password_hash="disabled",
        role_level="experienced",
        current_streak=7,
        last_active_date=date.today(),
        demo=True,
    )
    db.add(u)
    db.flush()
    resume = Resume(
        user_id=u.id,
        filename="Alex_Morgan_Resume.pdf",
        raw_text=SAMPLE,
        parsed_json=parse(SAMPLE, False)[0],
        method="Sample",
    )
    db.add(resume)
    db.flush()
    jobs, scores = rank(db, u.id, resume)
    jobs.sort(key=lambda j: -scores[str(j.id)]["score"])
    for i, job in enumerate(jobs[5:21]):
        status = [
            "Saved",
            "Applied",
            "Interview",
            "Applied",
            "Saved",
            "Offer",
            "Saved",
            "Rejected",
        ][i % 8]
        day = now() - timedelta(days=i * 2)
        db.add(
            Application(
                user_id=u.id,
                job_id=job.id,
                match_score=scores[str(job.id)]["score"],
                status=status,
                updated_at=day,
                applied_at=day if status != "Saved" else None,
            )
        )
    for i, score in enumerate([5.2, 5.7, 5.4, 6.8, 6.1, 6.5, 7.3, 7.0, 7.9, 7.6, 8.4]):
        job = jobs[(i + 1) % len(jobs)]
        dt = now() - timedelta(days=[28, 25, 22, 19, 16, 13, 10, 8, 5, 3, 1][i])
        interview = Interview(
            user_id=u.id,
            job_id=job.id,
            resume_id=resume.id,
            method="Sample",
            state="REPORT",
            mode="text",
            overall_score=score,
            created_at=dt,
            finished_at=dt,
        )
        db.add(interview)
        db.flush()
        skill = next(iter(job.required_skills), "Testing")
        examples = [
            ("Introduction", f"Why are you interested in {job.title} at {job.company}?", skill),
            (
                "Project deep dive",
                "What was your biggest technical decision on Flowboard?",
                "Flowboard",
            ),
            ("Technical skills", prompt(skill)[0], skill),
        ]
        for idx, (stage, q, f) in enumerate(examples):
            db.add(
                Turn(
                    session_id=interview.id,
                    position=idx,
                    turn_type=stage,
                    question=q,
                    focus=f,
                    created_at=dt,
                    user_answer="Sample session. Record your own answer in a new interview to get personal feedback.",
                    score_json={
                        "correctness": score,
                        "clarity": score,
                        "relevance_to_jd": score,
                        "overall_score": score,
                        "strengths": "The example connects a project to the role.",
                        "missing_points": "Compare your result with a clear baseline.",
                        "ideal_answer_hint": prompt(f)[1],
                        "method": "Sample",
                    },
                )
            )
    db.commit()
    return u
