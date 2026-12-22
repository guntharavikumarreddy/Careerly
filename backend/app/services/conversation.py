"""Generate one turn at a time from a resume, a job, and actual interview evidence."""

import re
from collections import Counter

from ..schemas import InterviewStep, Question
from .ai import generate
from .coach import GUIDES, grade
from .matcher_service import skills


def canonical(text):
    return " ".join(re.findall(r"\w+", text.casefold()))


def context_for(resume, job, level):
    return {
        "candidate": resume.parsed_json,
        "role": f"{job.title} at {job.company}",
        "description": job.description[:4500],
        "difficulty": level,
    }


def opening(resume, job, level, enabled):
    candidate = resume.parsed_json
    role = f"{job.title} role at {job.company}"
    topics = candidate["core_skills"]
    shared = [s for s in job.required_skills if s in topics]
    project = next((p["name"] for p in candidate["projects"] if p["name"]), None)
    skill = next(iter(shared or topics), None)
    if project:
        question = f"Which part of your work on {project} best prepares you for the {role}?"
    elif skill:
        question = f"How would you draw on your experience with {skill} in the {role}?"
    else:
        question = f"Tell me about an experience that prepared you for the {role}."
    result = generate(
        enabled,
        Question,
        "Open a live mock interview. Ask just one concise introduction question linking a specific "
        "resume detail to the target job. Do not assume unlisted experience or announce a question count.",
        context_for(resume, job, level),
        0.5,
    )
    return (
        "Introduction",
        result["question"] if result else question,
        project or skill or job.title,
    ), "Gemini" if result else "Local"


def answer_detail(text):
    """Extract an outcome or a short phrase without echoing arbitrary long answers."""
    metric = re.search(
        r"\b\d+(?:[.,]\d+)?\s*(?:%|percent\b|ms\b|seconds?\b|minutes?\b|hours?\b|users?\b|requests?\b|days?\b|times\b|x\b)",
        text,
        re.I,
    )
    if metric:
        return metric.group().strip(), True
    action = re.search(
        r"\b(?:built|used|implemented|chose|introduced|added|fixed|deployed|created|designed|tested|optimized|automated|managed|led|improved|developed|reduced)\s+([^.,;!?\n]{2,65})(?=[.,;!?\n]|$)",
        text,
        re.I,
    )
    if action:
        phrase = re.split(
            r"\s+(?:and|but|so|because|to|for|which|where|by)\s+", action[1], 1, flags=re.I
        )[0].strip()
        if len(phrase) >= 3 and "@" not in phrase:
            return phrase, False
    return "", False


def local_next(resume, job, current, answer, result, past, level):
    """Pick a useful unasked question. No fixed sequence or terminal turn."""
    profile = resume.parsed_json
    projects = [p["name"] for p in profile["projects"] if p["name"]]
    known = profile["core_skills"]
    shared = [s for s in job.required_skills if s in known]
    gaps = [s for s in job.required_skills if s not in known]
    topic_counts = Counter(focus for _, focus in past)
    seen = {canonical(question) for question, _ in past}
    mentioned = sorted(skills(answer), key=lambda s: answer.casefold().find(s.casefold()))
    project = next((p for p in projects if p.casefold() in answer.casefold()), None)
    project = project or min(projects, key=lambda p: topic_counts[p], default="a recent project")
    detail, metric = answer_detail(answer)
    topics = list(dict.fromkeys(mentioned + shared + known + job.required_skills))
    topics = [s for s in topics if s.strip()] or [job.title]
    topic = min(topics, key=lambda s: topic_counts[s])
    focus = mentioned[0] if mentioned else (detail if detail and not metric else current.focus)
    company = job.company
    options = []

    def add(stage, target, question):
        if canonical(question) not in seen:
            options.append((stage, question, target))

    uncertain = len(answer.split()) < 5 or re.search(
        r"\b(?:not sure|no idea|don't know|unsure)\b", answer, re.I
    )
    # Concrete evidence is a stronger lead than the length-based local grade.
    if (
        current.turn_type != "Follow-up"
        and not metric
        and (uncertain or (result["overall_score"] < 4 and not (mentioned or detail)))
    ):
        add(
            "Follow-up",
            focus,
            f"Let’s take a smaller step. What is one decision you made about {focus}, and why?",
        )
        add(
            "Follow-up",
            focus,
            f"What would you try first if you had to work with {focus} at {company}?",
        )
        add("Follow-up", focus, f"What information would help you get started with {focus}?")
    if result["overall_score"] >= 7 and not uncertain:
        # Move on from strong answers instead of asking for the same evidence again.
        stretch = next(
            (
                s
                for s in shared + job.required_skills + known
                if s not in mentioned and not topic_counts[s]
            ),
            topic,
        )
        if stretch in GUIDES:
            add("Technical skills", stretch, GUIDES[stretch][0])
        add(
            "Role scenario",
            stretch,
            f"Suppose demand at {company} doubled overnight. What would you change about your approach to {stretch}, and what would you keep?",
        )
    if metric:
        if any("What did you compare it against" in q for q, _ in past):
            add(
                "Role scenario",
                topic,
                f"If that {detail} result changed after rollout at {company}, what would you check first?",
            )
        add(
            "Follow-up",
            focus,
            f"You mentioned {detail}. What did you compare it against, and how did you isolate the effect of your own changes?",
        )
        add(
            "Role scenario",
            topic,
            f"If that {detail} result changed after rollout at {company}, what would you check first?",
        )
    if mentioned:
        skill = mentioned[0]
        add(
            "Technical skills",
            skill,
            f"You mentioned {skill}. What alternative did you consider, and what made {skill} a better fit?",
        )
        if skill in GUIDES:
            add(
                "Technical skills",
                skill,
                f"Let's focus on {skill}. {GUIDES[skill][0]}",
            )
    if detail and not metric:
        add(
            "Follow-up",
            focus,
            f"You mentioned “{detail}”. What was the hardest part to get right, and how did you test it?",
        )
        add(
            "Role scenario",
            focus,
            f"How would you adapt your approach to “{detail}” for the team at {company}?",
        )
    if projects:
        add(
            "Project deep dive",
            project,
            f"On {project}, what did you personally own, and how did you measure its impact?",
        )
        add(
            "Project deep dive",
            project,
            f"If you rebuilt {project} for {company}, which design decision would you revisit first?",
        )
    if topic in GUIDES:
        add("Technical skills", topic, GUIDES[topic][0])
    if gaps:
        gap = min(gaps, key=lambda s: topic_counts[s])
        add(
            "Skill gap",
            gap,
            f"The role calls for {gap}. Which parts of your work on {project} would help you get started with it?",
        )
    setting = "while mentoring a teammate" if level == "experienced" else "during a team project"
    add(
        "Behavioral",
        "Communication",
        f"Tell me about a disagreement {setting}. How did you resolve it and what changed afterward?",
    )
    if options:
        return options[0]

    # Rotate real constraints and fresh topics even for very long sessions.
    scenarios = [
        "The team has half the original delivery time",
        "A user reports an intermittent problem that you cannot reproduce",
        "Two teams disagree about the success criteria",
        "A release improves speed but makes the product harder to use",
        "A teammate taking over your work needs to understand your decisions",
        "Early results contradict the team's assumptions",
        "A dependency becomes unavailable just before launch",
        "Your team must reduce operating costs without losing reliability",
        "Your first solution fails during a customer demonstration",
        "A new stakeholder requests a major change halfway through delivery",
    ]
    probes = [
        "How would you decide what to change about {topic} first?",
        "What evidence would you gather before recommending an approach to {topic}?",
        "How would you test a small change involving {topic} before committing to it?",
        "What lesson from {project} would shape how you handle {topic}?",
        "How would you explain the risks of your approach to {topic} to a nontechnical teammate?",
    ]
    for target in sorted(topics, key=lambda s: topic_counts[s]):
        for probe in probes:
            for scenario in scenarios:
                question = f"{scenario}. " + probe.format(topic=target, project=project)
                if canonical(question) not in seen:
                    return "Role scenario", question, target
    # Numeric planning constraints provide new scenarios when a narrow topic is revisited.
    size = 100
    while True:
        q = f"{company} plans to roll out a change involving {topic} to {size:,} users. How would you stage it and decide whether to continue?"
        if canonical(q) not in seen:
            return "Role scenario", q, topic
        size += 100


def advance(resume, job, current, answer, past, recent, level, enabled):
    """One optional model call handles evaluation and the next question together."""
    if enabled:
        context = context_for(resume, job, level)
        context.update(
            question=current.question,
            focus=current.focus,
            stage=current.turn_type,
            answer=answer,
            previous_turns=recent,
            covered_topics=list(dict.fromkeys(f for _, f in past))[-25:],
        )
        step = generate(
            True,
            InterviewStep,
            "Continue an open-ended interview. Evaluate the current answer for correctness, clarity and "
            "role relevance (0–10 each), and give specific constructive feedback and a short answer guide. "
            "Return exactly one next_question. Use the actual answer, candidate's resume and job details. "
            "Probe an important omission or ask about a specific claim. If the answer is complete, move to a "
            "different relevant area or a harder applied problem. Never require a passing grade. Avoid repeated "
            "questions, introductions, closing remarks and totals. Keep the question conversational and short. "
            "Use an empty feedback.follow_up_question unless next_question is itself a follow-up.",
            context,
            0.35,
        )
        if step:
            result = {**step["feedback"], "method": "Gemini"}
            q = step["next_question"]
            if canonical(q["question"]) and all(
                canonical(q["question"]) != canonical(old) for old, _ in past
            ):
                return result, (q["stage"], q["question"], q["focus"]), "Gemini"
        else:
            result = None
    else:
        result = None
    if result is None:
        result = grade(current.question, current.focus, answer, current.turn_type, job, resume)
    nxt = local_next(resume, job, current, answer, result, past, level)
    result["follow_up_question"] = nxt[1] if nxt[0] == "Follow-up" else ""
    return result, nxt, "Local"
