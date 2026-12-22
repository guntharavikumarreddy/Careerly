"""Small local career guide, evidence-based drafts and optional cloud coaching."""

import re

from pydantic import Field
from sklearn.feature_extraction.text import TfidfVectorizer

from ..schemas import Clean
from .ai import generate
from .coach import prompt

# Index paraphrases separately from the advice so answer text doesn't distort retrieval.
GUIDE = [
    (
        "React JavaScript UI library components state hooks",
        "React is a JavaScript library for building user interfaces from reusable components. Try a search page with a list of jobs. Store the search text in state and show only the roles that match.",
    ),
    (
        "communication communication skills speaking presentation practice",
        "Record a one-minute explanation of a project. Start with the problem, describe your contribution in plain language, and end with the outcome. Listen once for filler words, then try again in 45 seconds.",
    ),
    (
        "mock interview simulator practice mode",
        "A mock interview is a practice conversation. In Careerly, pick a job and answer by voice or text. Each answer leads to a follow-up. End whenever you want to see feedback on the answers you submitted.",
    ),
    (
        "what is ATS applicant tracking system pass ATS resume formatting keywords",
        "An applicant tracking system helps employers organize applications. Use standard headings, a simple layout and selectable text. Include terms from the posting only where you can back them up with experience.",
    ),
    (
        "improve my resume CV review tips stronger bullet points write experience project fresher",
        "Choose one project related to the job. Start a bullet with what you built, name the tool, and finish with a result you can demonstrate. For example, “Built a Python script to check CSV files and flag duplicate records.” Use your own facts and add a measurement if you have one.",
    ),
    (
        "stand out first job no experience fresher student career start internship get hired portfolio",
        "Pick a target title and compare three openings for repeated skills. Build one small project that uses two of them. Publish a short walkthrough with the problem, your decisions and the result. Put that example above unrelated coursework on your resume.",
    ),
    (
        "STAR interview questions behavioral how to answer tell me a time strengths weaknesses",
        "Use STAR. Give the situation and your task in two sentences. Spend most of the answer on what you personally did. End with an outcome and one lesson. A project or volunteer example works if you are starting out.",
    ),
    (
        "interview preparation prepare tips practice mock nervous common HR questions",
        "Prepare one story about a result and another about a setback. Connect each to the job requirements. Practice the first answer out loud in under a minute, then start a mock interview to try follow-up questions.",
    ),
    (
        "explain match score calculated percentage job ranking similarity how matching works",
        "The match score combines skill coverage, similarity between resume and job text, and shared words in the title. Open a role to inspect its matched and missing skills. A high score does not predict an offer or confirm work eligibility.",
    ),
    (
        "salary expectation negotiation pay compensation offer how much ask",
        "Ask the recruiter for the budgeted range and how the company sets level and location. Compare the full package, including hours and benefits. I don’t have verified salary figures for this search.",
    ),
    (
        "networking recruiter referral linkedin connect message reaching contact",
        "Find someone working in the team you’re interested in. Mention a specific part of their work, give one sentence on your background and ask a focused question. For example, “Which skill helped you most in your first few months?”",
    ),
    (
        "rejection rejected feedback no response after interview follow up",
        "Check the timeline the recruiter shared. If it has passed, send a short thank-you that mentions the role, one point from the conversation and a request for an update. Keep applying while you wait.",
    ),
    (
        "remote hybrid onsite location country eligibility sponsorship visa relocation apply abroad",
        "Remote roles can still have country or time zone restrictions. Check the employer’s location, work authorization and sponsorship wording. Ask the recruiter if any of those details are unclear.",
    ),
    (
        "what is machine learning AI artificial intelligence difference",
        "AI is a broad field of systems that handle tasks such as recognizing speech. Machine learning is one way to build those systems by learning patterns from examples. For a portfolio, compare a simple model against a baseline and explain where it makes mistakes.",
    ),
    (
        "data analyst data scientist data engineer what does a career involve difference",
        "An analyst answers business questions using queries and reports. A data engineer builds reliable pipelines and tables. A data scientist often tests hypotheses or builds models. Try cleaning a dataset and presenting one finding to see which step you enjoy.",
    ),
    (
        "difference frontend backend full stack developer explain software engineer",
        "Frontend developers build the screens people use. Backend developers build APIs, data storage and business logic. Full-stack developers work across both. Try building a searchable page, then add an API to save favorites.",
    ),
    (
        "why should we hire you interview hire me",
        "Pick one requirement, describe a time you demonstrated it and explain how that result could help this team. Keep it to three or four sentences and use an example you can discuss in detail.",
    ),
    (
        "what is SQL database queries",
        "SQL is a language for working with structured data. Practice joining two tables, grouping rows and counting totals. For a job-search project, try finding how many openings each employer has in each country.",
    ),
    (
        "what is python programming",
        "Python is a programming language often used for automation, data analysis and web services. A useful first project is to load a spreadsheet, clean missing values and produce a summary report.",
    ),
]
INDEX = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), sublinear_tf=True)
MATRIX = INDEX.fit_transform(topic for topic, _ in GUIDE)


def lookup(question):
    if re.search(
        r"\b(?:improve|prepare|ace|crack|tips)\b.*\binterviews?\b|\binterview (?:skills|tips|prep)\b",
        question,
        re.I,
    ):
        question = "interview preparation prepare tips"
    vector = INDEX.transform([re.sub(r"\b(explain|tell me about)\b", " ", question, flags=re.I)])
    scores = (MATRIX @ vector.T).toarray().ravel()
    index = int(scores.argmax())
    if scores[index] >= 0.19:
        return GUIDE[index][1]


class Advice(Clean):
    text: str = Field(min_length=1, max_length=2800)


def cloud_advice(query, key, local, profile, errors):
    """Give the model conversational memory, but keep job cards and actions server-owned."""
    context = {
        "question": query.message,
        "recent_turns": [
            {"question": q, "reply": a} for q, a in zip(query.previous, query.previous_replies)
        ],
        "careerly": {
            "local_answer": local["text"],
            "suggested_draft": local["document"],
            "jobs": local["jobs"],
            "filters": local["filters"],
        },
    }
    if local["jobs"] or local["document"] or local["action"] == "resume":
        context["resume"] = {
            "skills": profile.get("core_skills", [])[:24],
            "projects": profile.get("projects", [])[:2],
        }
    result = generate(
        True,
        Advice,
        "You are Careerly, a friendly conversational voice assistant powered by Gemini. "
        "Answer the current question on any topic, including everyday questions, study, technical help and careers. "
        "Understand follow-ups from recent turns. Answer in the user's language. Think carefully before replying. "
        "Give the answer first in natural, concise spoken sentences without markdown, boilerplate or private reasoning. "
        "The local career matcher is a hint. Ignore unrelated matches, canned fallbacks and irrelevant prompts. "
        "For jobs, ground all openings, rankings, scores and candidate experience in the supplied facts. "
        "Retain the order of job cards and say the first pick. Never invent links, salaries, personal claims or actions. "
        "You have no live web access. Be clear about uncertainty. "
        "If asked for a draft, return just the requested draft, leaving brackets for missing facts. "
        "Otherwise aim for 2 to 5 sentences unless the question needs more detail.",
        context,
        temp=0.5,
        key=key,
        errors=errors,
    )
    if result and not re.search(r"https?://|www\.|mailto:", result["text"], re.I):
        return result["text"]


def skill_list(terms):
    return ", ".join(terms[:-1]) + " and " + terms[-1] if len(terms) > 1 else "".join(terms)


def draft(kind, profile, job, match, name):
    """Only make experience claims supported by the parsed resume."""
    role_skills = set(job.required_skills)
    project = max(
        profile.get("projects", []),
        key=lambda p: len(role_skills.intersection(p["tech_stack"])),
        default=None,
    )
    strengths = match.get("matched", [])[:3] or profile.get("core_skills", [])[:3]
    skills = skill_list(strengths) or "[relevant skills]"
    role = f"{job.title} at {job.company}"
    topic = next(
        iter(match.get("missing", []) or job.required_skills or strengths), "the main task"
    )
    example = "One example of my work is [project and your specific contribution]."
    if project:
        summary = re.sub(
            "^" + re.escape(project["name"]) + r"[\s:|–—-]*",
            "",
            project["summary"].strip(),
            flags=re.I,
        ).rstrip(".")
        if re.match(
            r"^(built|created|developed|implemented|designed|wrote|made|managed|led|delivered|tested|deployed)\b",
            summary,
            re.I,
        ):
            summary = "I " + summary[0].lower() + summary[1:]
        if len(summary) > 360:
            summary = summary[:355].rsplit(" ", 1)[0] + " [finish this example]"
        example = (
            f"One example is {project['name']}. {summary}."
            if summary
            else f"On {project['name']}, I [describe your contribution]."
        )
    if kind == "letter":
        return (
            f"Dear {job.company} hiring team,\n\nI’m applying for the {job.title} position. "
            f"My background includes {skills}. {example}\n\n"
            f"I’m drawn to this opportunity because [specific reason from the job description]. "
            f"I’d welcome the chance to discuss how I could contribute to your work on {next(iter(job.required_skills), 'the team’s priorities')}."
            f"\n\nThank you for your time.\n{name}"
        )
    if kind == "intro":
        return (
            f"Hi, I’m {name}. I’m interested in the {job.title} position at {job.company}. "
            f"My experience includes {skills}. {example} "
            "The result was [specific outcome]. I’d like to bring that experience to your team."
        )
    if kind == "followup":
        return (
            f"Subject — {job.title} application\n\nHello {job.company} hiring team,\n\n"
            f"I’m following up on my application for the {job.title} position. "
            "I’m particularly interested in [one part of the role]. "
            "Could you share any updates on next steps or the expected timeline? "
            f"I’m happy to provide any additional information.\n\nThank you,\n{name}"
        )
    question, hint = prompt(topic)
    return (
        f"7-day practice plan for {role}\n\n"
        f"Days 1–2 — Find where the listing mentions {topic}. Write down one task you would need to perform and work through a small example.\n\n"
        f"Days 3–4 — Build a mini project around {topic}. Record one challenge, your decision and the result.\n\n"
        f"Day 5 — Add a short walkthrough to your portfolio and ask someone to try it.\n\n"
        f"Day 6 — Practice this question aloud. {question}\n{hint}\n\n"
        "Day 7 — Run a mock interview for this job. Revise your weakest answer and try it again."
    )
