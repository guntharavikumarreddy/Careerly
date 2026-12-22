"""Read-only assistant. Job links always go through the existing details and verification flow."""

import re
from collections import Counter

from fastapi import APIRouter, HTTPException, Request
from sqlalchemy import select

from ..auth import ActiveUser, limit
from ..database import DB
from ..models import Application
from ..services.assistant_advice import cloud_advice, draft, lookup, skill_list
from ..services.assistant_search import AssistantQuery, describe, parse_filters, search
from ..services.coach import prompt
from ..services.matcher_service import active_resume, rank
from .voice import cloud_issue, credential

router = APIRouter()
START = ["Find my best jobs", "Improve my resume", "Interview tips"]
NEXT = ["Explain my match", "Draft a cover letter", "Make a learning plan"]
GENERATORS = {
    "letter": (r"cover(ing)? letter|application letter", "cover letter"),
    "intro": (
        r"introduc(e myself|tion)|self.intro|elevator pitch|tell me about yourself",
        "interview introduction",
    ),
    "followup": (r"follow.up (email|message)|email (the )?recruiter", "follow-up email"),
    "plan": (r"learning plan|study plan|roadmap|practice plan|7.day|skill plan", "learning plan"),
}


def summary(job, scores):
    match = scores.get(str(job.id), {})
    return {
        "id": job.id,
        "company": job.company,
        "title": job.title,
        "location": job.location,
        "level": job.level,
        "source": job.source,
        "skills": job.required_skills,
        **match,
    }


def explanation(job, match):
    if not match:
        skills = (
            ", ".join(job.required_skills[:5])
            or "See the employer’s description for the requirements"
        )
        return f"{job.title} at {job.company} is listed in {job.location}. {skills}. Add your resume to check your fit."
    detail = f"{job.title} at {job.company} scores {match['score']}% against your resume."
    if match["matched"]:
        detail += " Your matching skills include " + skill_list(match["matched"][:4]) + "."
    elif job.required_skills:
        detail += " I couldn’t find an exact skill match in your resume."
    if match["missing"]:
        detail += (
            " I didn’t find "
            + ", ".join(match["missing"][:3])
            + " on your resume. Review these in the description before applying."
        )
    elif job.required_skills:
        detail += " Your resume covers every skill I detected. Check the experience and location requirements too."
    else:
        detail += " There were no clear skill tags, so the score uses job text and title overlap."
    return detail


@router.post("/assistant/chat")
def chat(query: AssistantQuery, user: ActiveUser, db: DB, request: Request):
    limit(("assistant", user.id), 45)
    local = local_chat(query, user, db)
    if query.cloud is False:
        return local
    key = credential(request, user)
    if not key:
        if query.cloud:
            local["notice"] = "Gemini is disconnected. Reconnect to ask general questions."
        return local
    resume = active_resume(db, user.id)
    errors = []
    answer = cloud_advice(query, key, local, resume.parsed_json if resume else {}, errors)
    if answer:
        local["document" if local["document"] else "text"] = answer
        local["method"] = "Gemini"
    else:
        local["notice"] = cloud_issue(errors) + " Using the local career guide."
    return local


def local_chat(query, user, db):
    state = query.state
    text = re.sub(r"^(?:hey\s+|hi\s+)?careerly[\s,.!]*", "", query.message.lower()).strip(" .!?")

    def reply(message, *, suggestions=START, action=None, cards=(), document=None, method="Local"):
        return {
            "text": message,
            "jobs": list(cards),
            "document": document,
            "method": method,
            "suggestions": suggestions,
            "action": action,
            "state": state,
            "filters": describe(state.filters),
        }

    if not text or re.fullmatch(
        r"hi|hello|hey|help|good (?:morning|evening|afternoon)|what can you do|who are you", text
    ):
        return reply(
            "I’m Careerly. I can find jobs, explain a match or draft a cover letter. Try asking for a role, country or skill."
        )
    if re.fullmatch(r"thanks.*|thank you.*|great|ok(?:ay)?|bye|goodbye", text):
        return reply("You’re welcome. Good luck with your search!")
    if re.search(
        r"\b(photo|avatar|profile picture|account settings|enable gemini|change my profile|edit my profile)\b",
        text,
    ):
        return reply(
            "Open Account settings to change your photo, experience level or AI preferences. Photos can be JPG, PNG or WebP up to 5 MB.",
            action="settings",
        )
    if re.search(r"\b(upload|add|update|replace|change|open)\b.*\b(resume|cv)\b", text):
        return reply(
            "Open My resume to upload a text PDF or DOCX up to 5 MB, or paste your text. Saving it updates your matches.",
            action="resume",
        )
    if re.search(
        r"\b(how does careerly work|how to use careerly|tell me about careerly|what is careerly)\b",
        text,
    ):
        return reply(
            "Upload a resume in My resume. I’ll compare it with employer listings and explain the matched and missing skills. You can save jobs, practice interviews and track applications. Try asking me for your best matches.",
            action="resume",
        )
    if re.search(
        r"\b(apply|submit|application link|genuine|fake|verified|scam)\b", text
    ) and not re.search(
        r"\babroad\b|\b(which|what|find|show|recommend|suggest|any)\b.*\b(jobs?|positions?|roles?|vacancies)\b",
        text,
    ):
        return reply(
            "Open the job and wait for the employer check. Select Apply on employer site and complete the form there yourself. Return here and select I applied. Private imports are unverified.",
            action="jobs",
        )
    statuses = dict(
        db.execute(
            select(Application.job_id, Application.status).where(Application.user_id == user.id)
        ).all()
    )
    if re.search(r"\b(tracker|my applications|have i applied|application status)\b", text):
        counts = Counter(statuses.values())
        total = ", ".join(
            f"{counts[s]} {s.lower()}"
            for s in ("Saved", "Applied", "Interview", "Offer", "Rejected")
            if counts[s]
        )
        return reply(
            f"Your tracker shows {total}."
            if total
            else "Your tracker is empty. Save a job to start following it here.",
            action="tracker",
            suggestions=["Show saved jobs", "Find my best jobs", "Draft a follow-up email"],
        )
    if re.search(
        r"\b(score calculated|match calculated|match percentage|how (?:do|does|is|are).*(?:match|rank|score)|what is (?:a |the )?match score)\b",
        text,
    ):
        return reply(lookup("match score calculated"))
    resume = active_resume(db, user.id)
    profile = resume.parsed_json if resume else {}
    if re.search(
        r"\b(review my resume|improve my (?:resume|cv)|resume tips|resume feedback)\b|^(?:what are |show )?my skills$",
        text,
    ):
        if not resume:
            return reply(
                "Add your resume first. I’ll look for skills and projects that support your target role.",
                action="resume",
            )
        skills = ", ".join(profile["core_skills"][:7]) or "no recognized skills yet"
        project = next(iter(profile["projects"]), None)
        tip = (
            f"Strengthen the entry for {project['name']} with one decision you made and a measurable result."
            if project
            else "Add a Projects section with a project name, the tools you used and the outcome."
        )
        return reply(
            f"I found {skills}. {tip} Tailor the first two bullets to the skills that appear in your chosen role.",
            action="resume",
        )

    jobs, scores = rank(db, user.id, resume)
    visible = {j.id: j for j in jobs}
    # Validate every referenced ID against this user's active jobs, including imports.
    if query.job_id is not None:
        if query.job_id not in visible:
            raise HTTPException(404, "That job is no longer available. Try a new search.")
        state.focus = query.job_id
    ordinal = re.search(r"\b(first|second|third|(?:job|option|number|role) [123])\b", text)
    if "my first job" in text:
        ordinal = None
    if ordinal and state.shortlist:
        token = ordinal.group()
        index = ["first", "second", "third"].index(token) if token.isalpha() else int(token[-1]) - 1
        if index >= len(state.shortlist):
            return reply(
                "There aren’t that many results on this page. Choose a listed job or ask for more.",
                suggestions=["Show more jobs", "Clear filters"],
            )
        state.focus = state.shortlist[index]
    kind = next((key for key, (pattern, _) in GENERATORS.items() if re.search(pattern, text)), None)
    more = bool(
        re.fullmatch(
            r"(?:show |give |see )?(?:me )?(?:more|next|other|another)(?: (?:three|3))?(?: (?:jobs?|matches|roles?|options?|results?))?",
            text,
        )
    )
    explain = bool(
        re.search(
            r"\b(why (?:this|that|did you|these|do you|is|am i)|explain my match|explain (this|the|my) (job|role|match)|skill gaps?|missing|lack|what (?:skills|should i learn)|right for me|am i (?:qualified|suitable)|my fit)\b|^why$",
            text,
        )
    )
    practice = bool(
        re.search(
            r"\b(mock interview|interview question|practice interview|interview practice|practice for|prepare (?:me )?for .*interview)\b",
            text,
        )
    )
    compare = "compare" in text and bool(state.shortlist)
    if ordinal and state.shortlist and not compare:
        explain = True
    if re.search(r"what (?:is|are) (?:a )?mock interview", text):
        practice = False
    filters, changed = parse_filters(query.message, state.filters)
    is_search = bool(
        re.search(
            r"\b(jobs?|openings?|vacancies|positions?|matches|find|recommend|roles?|search|suit(?:able|s)?|hiring|careers? for me|career paths?|best career|choose a career)\b",
            text,
        )
    )
    specific = kind or explain or practice or compare
    question = re.match(
        r"(what (?:is|are|does)|how (?:to|can|do|should)|tell me about|define|difference|explain|who |tips|why should)",
        text,
    )
    advice_intent = re.search(
        r"\b(salary|compensation|salaries|how to get|my first job|how (?:do|can) i get|improve my .*skills|what is (?:a |an )?|what does|how to become)\b",
        text,
    )
    if (
        not specific
        and not more
        and (advice_intent or (question and not is_search) or not (changed or is_search))
    ):
        advice = lookup(text)
        return reply(
            advice
            or "I’m not sure about that one. I can help with job searches, resume tips, interview questions and drafts. Try “Find Python jobs in India” or “What is ATS?”"
        )

    if compare and len(state.shortlist) >= 2:
        pair = [visible.get(i) for i in state.shortlist[:2]]
        if all(pair):
            return reply(
                "\n\n".join(explanation(j, scores.get(str(j.id))) for j in pair),
                suggestions=["Why the second one?", "Make a learning plan"],
            )
    if specific and state.focus is not None and state.focus not in visible and not changed:
        return reply(
            "That job is no longer available. Please choose another listing.",
            suggestions=["Find my best jobs"],
        )
    if not more and not (specific and state.focus and query.job_id is not None):
        if filters != state.filters or not specific:
            state.focus = None
            state.shortlist = []
            state.offset = 0
        state.filters = filters
    saved = {k for k, v in statuses.items() if v == "Saved"}
    results = search(jobs, scores, state.filters, saved, user.role_level)
    job = visible.get(state.focus) if specific else None
    if not results and not job:
        state.focus, state.shortlist, state.offset = None, [], 0
        label = describe(state.filters)
        return reply(
            "I couldn’t find any employer listings"
            + (f" for {label}" if label else "")
            + ". Try a broader search or refresh Job matches.",
            suggestions=["Clear filters", "All levels", "Any country"],
            action="jobs",
        )
    if not specific:
        if more and state.shortlist:
            if state.offset + 3 >= len(results):
                return reply(
                    "That’s the last page for this search. You can clear the filters or ask about one of these jobs.",
                    suggestions=["Clear filters", "Explain my match"],
                )
            state.offset += 3
        if state.offset >= len(results):
            state.offset = 0
        picks = results[state.offset : state.offset + 3]
        state.shortlist = [j.id for j in picks]
        state.focus = picks[0].id
        first = picks[0]
        label = describe(state.filters)
        text = (
            f"I found {len(results)} employer {'listing' if len(results) == 1 else 'listings'}"
            + (f" for {label}." if label else ".")
        )
        if resume:
            good = sum(scores.get(str(j.id), {}).get("score", 0) >= 60 for j in results)
            text += f" {good} {'has' if good == 1 else 'have'} a resume match of at least 60%."
        text += f" {'Next up' if state.offset else 'My first pick'} is {first.title} at {first.company}."
        overlap = scores.get(str(first.id), {}).get("matched", [])
        if not resume:
            text += " Add your resume for personal match scores."
        elif overlap:
            text += " Your resume mentions " + skill_list(overlap[:3]) + "."
        else:
            text += " Check the requirements carefully. I found no shared skill tags."
        suggestions = (
            (["Show more jobs"] if state.offset + 3 < len(results) else [])
            + (["Compare top two"] if len(picks) > 1 else [])
            + ["Explain my match"]
        )
        return reply(
            text,
            suggestions=suggestions,
            cards=[summary(j, scores) for j in picks],
            action=None if resume else "resume",
        )
    job = job or results[0]
    state.focus = job.id
    match = scores.get(str(job.id), {})
    card = summary(job, scores)
    if kind:
        if not resume and kind in {"intro", "letter"}:
            return reply(
                "Add your resume so I can ground the draft in your own projects and skills.",
                action="resume",
            )
        title = GENERATORS[kind][1]
        document = draft(kind, profile, job, match, user.name)
        method = "Local"
        return reply(
            f"Here’s your {title} for {job.title} at {job.company}. Review the details and replace any brackets before using it.",
            document=document,
            method=method,
            suggestions=["Practice interview", "Explain my match", "Draft an introduction"],
        )
    if practice:
        topic = next(iter(match.get("missing") or job.required_skills), "this role")
        question, hint = prompt(topic)
        return reply(
            f"Try this for {job.title} at {job.company}.\n\n{question}\n\nTip — {hint}",
            action="practice",
            cards=[card],
            suggestions=["Draft an introduction", "Make a learning plan"],
        )
    return reply(
        explanation(job, match),
        cards=[card],
        suggestions=NEXT[1:] + ["Practice interview"],
        action=None if resume else "resume",
    )
