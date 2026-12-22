"""Search the current employer listings and carry explicit preferences between turns."""

import re
from typing import Annotated, Literal

from pydantic import Field

from ..schemas import Clean
from .discovery import COUNTRIES, NAMES, SEARCH, category, countries, fold
from .matcher_service import skills
from .verification import COMPANIES


class Preferences(Clean):
    country: str = Field(default="", max_length=2)
    city: str = Field(default="", max_length=60)
    category: str = Field(default="", max_length=60)
    company: str = Field(default="", max_length=120)
    topic: str = Field(default="", max_length=100)
    level: Literal["", "Entry level", "Experienced", "Open level"] = ""
    remote: bool = False
    saved: bool = False


class Conversation(Clean):
    filters: Preferences = Field(default_factory=Preferences)
    offset: int = Field(default=0, ge=0, le=10_000_000)
    shortlist: list[int] = Field(default_factory=list, max_length=3)
    focus: int | None = None


class AssistantQuery(Clean):
    message: str = Field(min_length=1, max_length=1200)
    state: Conversation = Field(default_factory=Conversation)
    job_id: int | None = None
    previous: list[Annotated[str, Field(max_length=1200)]] = Field(
        default_factory=list, max_length=3
    )
    previous_replies: list[Annotated[str, Field(max_length=1500)]] = Field(
        default_factory=list, max_length=3
    )
    cloud: bool | None = None


# Avoid reading casual words in a question as the skill Go, the IT category or the US.
ROLES = {
    "Engineering": r"engineering|engineers?|software|developers?|programmers?|sde|swe|devops|full.?stack|front.?end|back.?end",
    "Data & AI": r"data|analytics|ai|ml|machine learning|artificial intelligence",
    "Design & UX": r"design(?:ers?)?|ui|ux",
    "Sales & partnerships": r"sales|partnerships?|account executive",
    "Security & IT": r"cybersecurity|cyber security|security|it jobs|it support|information technology|jobs in it",
    "Product & program management": r"product manager|product management|program manager",
    "Marketing & communications": r"marketing|advertising|social media",
    "Finance & accounting": r"finance|accounting|financial|accountant",
    "People & recruiting": r"recruiting|recruiters?|hr|human resources",
    "Customer support & success": r"customer (?:success|support|service)",
    "Legal, risk & compliance": r"legal|risk|compliance",
    "Operations & strategy": r"operations|strategy",
}
CITY_GROUPS = [
    ("bangalore", "bengaluru"),
    ("gurgaon", "gurugram"),
    ("hyderabad",),
    ("pune",),
    ("chennai",),
    ("delhi",),
    ("mumbai",),
    ("london",),
    ("berlin",),
    ("toronto",),
    ("dublin",),
    ("new york", "nyc"),
    ("san francisco", "sf"),
    ("seattle",),
    ("paris",),
    ("sydney",),
    ("dubai",),
    ("tokyo",),
]
CITIES = {city: group for group in CITY_GROUPS for city in group}
SPECIALTIES = {
    "frontend": r"front.?end",
    "backend": r"back.?end",
    "full stack": r"full.?stack",
    "intern": r"intern(?:s|ships?)?",
    "data analyst": r"data anal(?:ysts?|ysis|ytics)",
    "data science": r"data scien(?:ce|tists?)",
    "data engineer": r"data engineer(?:s|ing)?",
    "machine learning": r"machine learning|ml",
    "devops": r"devops",
    "mobile": r"mobile|ios|android",
}


def parse_filters(message, previous):
    """Return the new filters and whether the user expressed a search preference."""
    text = fold(message)
    reset = bool(
        re.search(r"\b(clear filters|reset search|start over|new search|all jobs)\b", text)
    )
    filters = Preferences() if reset else previous.model_copy()
    changed = reset
    if re.search(r"\b(any country|all countries|anywhere|worldwide|globally)\b", text):
        filters.country = filters.city = ""
        changed = True
    elif place := next(
        (
            m.group()
            for m in SEARCH.finditer(text)
            if m.group() != "us" or re.search(r"\bUS\b|\bthe us\b", message)
        ),
        None,
    ):
        filters.country = NAMES[place]
        filters.city = place if place in CITIES else ""
        changed = True

    if re.search(
        r"\b(any location|any work mode|include office|include onsite|all work modes)\b", text
    ):
        filters.remote = False
        changed = True
    elif re.search(r"\b(remote|work from home|wfh)\b", text):
        filters.remote = True
        changed = True
    levels = {
        "": r"all levels|any level",
        "Entry level": r"entry.level|freshers?|junior|intern(?:s|ships?)?|graduates?|no experience|beginner",
        "Experienced": r"experienced|senior|staff|principal",
        "Open level": r"open level",
    }
    for level, pattern in levels.items():
        if re.search(r"\b(?:" + pattern + r")\b", text):
            filters.level = level
            changed = True
            break
    if re.search(r"\b(saved|bookmarks?|shortlisted)\b", text):
        filters.saved = changed = True
    if re.search(r"\b(any company|all companies)\b", text):
        filters.company = ""
        changed = True
    else:
        for company in sorted(COMPANIES):
            if re.search(r"\b" + re.escape(company.casefold()) + r"\b", text):
                filters.company = company
                changed = True
                break
        else:
            # Keep unknown employers as explicit constraints. A broad result here
            # could be mistaken for a job at the employer the user actually named.
            employer = re.search(
                r"\b(?:jobs?|positions?|openings?|roles?|vacancies|work|working)\s+(?:at|from)\s+([a-z0-9][a-z0-9. &'-]{0,60}?)(?=\s+(?:in|for|near|with|that|using|and|only)\b|[?.!,]|$)",
                text,
            )
            if (
                employer
                and employer[1] not in {"home", "any company", "least"}
                and employer[1] not in NAMES
            ):
                filters.company = employer[1].title()
                changed = True

    if re.search(
        r"\b(any role|all roles|any category|all categories|any skill|all skills)\b", text
    ):
        filters.category = filters.topic = ""
        changed = True
    else:
        # Prefer the more specific role over the generic word "engineer".
        role_text = re.sub(
            r"\b(data|ml|ai|security|machine learning) (?:engineer(?:s|ing)?|developers?)\b",
            r"\1",
            text,
        )
        role = next(
            (
                name
                for name, pattern in ROLES.items()
                if re.search(r"\b(?:" + pattern + r")\b", role_text)
            ),
            "",
        )
        topic = next(
            (
                key
                for key, pattern in SPECIALTIES.items()
                if re.search(r"\b(?:" + pattern + r")\b", text)
            ),
            "",
        )
        terms = [
            s
            for s in skills(message)
            if s not in COMPANIES
            and s.casefold()
            not in {
                "go",
                "ai",
                "sales",
                "marketing",
                "finance",
                "accounting",
                "recruiting",
                "security",
                "customer success",
                "product management",
            }
        ]
        if re.search(r"\b(golang|Go developer|Go jobs)\b", message):
            terms.append("Go")
        if role or topic or terms:
            if role:
                filters.category = role
            filters.topic = topic or " + ".join(terms[:3])
            changed = True
        elif not filters.company:
            # Preserve an unfamiliar occupation rather than returning general matches.
            phrase = SEARCH.sub(" ", text)
            requested = re.search(
                r"\b([a-z][a-z0-9+#-]{2,40})\s+(?:jobs?|roles?|positions?|vacancies|openings?)\b"
                r"|\b(?:job|role|position|work) as (?:a |an )?([a-z][a-z0-9+#-]{2,40})\b",
                phrase,
            )
            if requested:
                word = requested[1] or requested[2]
                generic = set(
                    (
                        "all any the good suitable best more top matching relevant available right ideal high "
                        "latest new better these those similar other find suggest recommend show what which "
                        "for some current recent real genuine verified interesting level time entry based "
                        "first second third only paid wanted company search remote hybrid online saved open "
                        "local international overseas global paying newest related specific ten five most "
                        "junior senior graduate fresher experienced beginner freshers wfh with different "
                        "potential possible appropriate please three next another this that how choose "
                        "about clear their your new-grad full-time part-time entry-level tracker dream "
                        "recommendations shortlisted many suitable preferred apply best-fit explain get"
                    ).split()
                )
                if word not in generic and word not in NAMES:
                    filters.category = ""
                    filters.topic = word
                    changed = True
    return filters, changed


def describe(filters):
    return " · ".join(
        x
        for x in [
            filters.city.title() or COUNTRIES.get(filters.country),
            filters.category,
            filters.topic,
            filters.company,
            filters.level,
            "Remote" if filters.remote else "",
            "Saved" if filters.saved else "",
        ]
        if x
    )


def search(jobs, scores, filters, saved, level):
    """Never widen a location constraint or silently substitute an unverified import."""
    results = []
    for job in jobs:
        if job.owner_id is not None or job.source != "Greenhouse":
            continue
        if filters.saved and job.id not in saved:
            continue
        if filters.company and job.company != filters.company:
            continue
        if filters.country and filters.country not in countries(job.location):
            continue
        location = fold(job.location)
        if filters.city and not any(
            re.search(r"\b" + re.escape(c) + r"\b", location)
            for c in CITIES.get(filters.city, (filters.city,))
        ):
            continue
        if filters.remote and not re.search(r"\b(remote|anywhere|work from home)\b", location):
            continue
        if filters.level and job.level != filters.level:
            continue
        if filters.category and category(job.title) != filters.category:
            continue
        if filters.topic and not all(
            term.casefold() in {s.casefold() for s in job.required_skills}
            or re.search(
                r"(?<!\w)(?:" + SPECIALTIES.get(term, re.escape(term)) + r")(?!\w)", job.title, re.I
            )
            for term in filters.topic.split(" + ")
        ):
            continue
        results.append(job)

    def key(job):
        score = scores.get(str(job.id), {}).get("score", 0)
        # Give entry-level candidates a chance to see realistic openings before senior posts.
        appropriate = level != "fresher" or job.level != "Experienced"
        return appropriate, score, job.published, job.id

    return sorted(results, key=key, reverse=True)
