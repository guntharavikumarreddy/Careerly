"""Shared topic guides and the local practice rubric."""

import re

from sklearn.feature_extraction.text import TfidfVectorizer

from ..schemas import Grade
from .ai import generate

# Prompts and concept anchors support useful local feedback even without network access.
GUIDES = {
    "React": (
        "A search page re-renders on every keystroke. How would you find and fix the bottleneck?",
        "Profile renders, isolate state changes, debounce requests and measure latency again.",
    ),
    "Python": (
        "A Python script slows down on a file that no longer fits in memory. How would you redesign it?",
        "Stream rows with a generator, aggregate in batches and compare peak memory on the same input.",
    ),
    "JavaScript": (
        "Two search requests return out of order. How would you avoid showing stale data?",
        "Use an abort signal or sequence ID, handle errors, and test both response orders.",
    ),
    "TypeScript": (
        "How would you handle an API that returns either a successful result or a validation error?",
        "Model a discriminated union, validate incoming data at runtime, and narrow the type before use.",
    ),
    "SQL": (
        "How would you investigate a slow query that joins two large tables?",
        "Read the execution plan, inspect join cardinality and indexes, then compare timings on realistic data.",
    ),
    "Machine Learning": (
        "Your validation accuracy is high but production performance is poor. What would you investigate first?",
        "Check for data leakage, compare feature distributions and evaluate on a recent holdout sample.",
    ),
    "Testing": (
        "How would you decide which tests to automate for a checkout flow?",
        "Cover the critical path, edge cases and failure states. Combine fast unit tests with a small end-to-end suite.",
    ),
    "Performance": (
        "A release doubles the time it takes a page to load. How would you isolate the cause?",
        "Compare traces before and after release, check network and rendering costs, and verify a fix against a latency target.",
    ),
    "REST APIs": (
        "How would you prevent duplicate orders when a client retries a timed-out request?",
        "Use an idempotency key with a unique database constraint and replay the original result on retries.",
    ),
    "Figma": (
        "How would you turn a one-off design into a reusable component?",
        "Identify shared properties, create variants and tokens, and validate accessibility with developers.",
    ),
    "Docker": (
        "An app runs locally but fails inside its container. How would you diagnose it?",
        "Inspect logs, environment, ports and file permissions. Reproduce with a minimal image before updating the build.",
    ),
    "Git": (
        "How would you undo a faulty change on a shared branch?",
        "Revert the commit, resolve conflicts, run tests and submit the fix for review.",
    ),
    "Communication": (
        "How would you explain a delay to a stakeholder who has already promised a delivery date?",
        "Explain the impact, offer options with trade-offs, and agree on an owner and next update.",
    ),
    "Leadership": (
        "What would you do if two teammates proposed competing solutions?",
        "Clarify constraints, agree on criteria, compare a small prototype and document the decision.",
    ),
    "CSS": (
        "How would you find the cause of horizontal overflow on a mobile page?",
        "Inspect computed widths and flex children, check fixed dimensions and test across narrow viewports.",
    ),
    "AWS": (
        "How would you keep a web service available if one availability zone failed?",
        "Distribute instances across zones, route traffic with health checks and test database failover.",
    ),
}


def prompt(skill):
    return GUIDES.get(
        skill,
        (
            f"Describe a practical use for {skill}. How would you verify that it solved the problem?",
            f"Name a specific problem, explain a decision involving {skill}, and compare the outcome against a baseline.",
        ),
    )


def grade(question, focus, answer, stage, job=None, resume=None, enabled=False):
    context = {"question": question, "focus": focus, "answer": answer, "stage": stage}
    if job:
        context.update(
            role=job.title, description=job.description[:3500], resume=resume.parsed_json
        )
    result = generate(
        enabled,
        Grade,
        "Assess the answer strictly for correctness, clarity, and role relevance, each out of 10. Give specific constructive feedback and a concise ideal answer hint. Ask one follow-up only if incomplete, otherwise return an empty follow_up_question.",
        context,
    )
    if result:
        return {**result, "method": "Gemini"}
    hint = prompt(focus)[1]
    if stage == "Introduction":
        hint = "Open with your current focus, give one concrete example of your work, and connect its result to this role."
    elif stage in ("Project deep dive", "Behavioral"):
        hint = "Describe the situation and goal, the action you personally took, and a measurable result. Explain what you learned."
    elif stage == "Skill gap":
        hint = f"Start with a related skill, plan a small {focus} exercise, seek feedback and set a measurable milestone."
    words = re.findall(r"[\w+#]+", answer.lower())
    length = len(words)
    reference = (
        question
        + " "
        + focus
        + " "
        + hint
        + (" " + job.title + " " + " ".join(job.required_skills) if job else "")
    )
    try:
        mat = TfidfVectorizer(stop_words="english", sublinear_tf=True).fit_transform(
            [reference, answer]
        )
        relevance = float((mat[0] @ mat[1].T).toarray()[0, 0])
    except ValueError:
        relevance = 0
    concepts = set(re.findall(r"[a-z]{4,}", hint.lower())) & set(words)
    action = bool(
        re.search(
            r"\b(built|used|implemented|added|tested|chose|designed|would|created|measured|compared|fixed|analyzed|resolved|developed|reduced|led|wrote)\b",
            answer,
            re.IGNORECASE,
        )
    )
    result = bool(
        re.search(
            r"\d+|result|improve|reduc|faster|latency|increas|outcome|because|verify|validat",
            answer,
            re.IGNORECASE,
        )
    )
    detail = min(1, len(set(words)) / 36)
    fit = round(min(10, 1 + min(7, 34 * relevance) + detail * 2))
    content = round(min(10, 1 + detail * 3 + action * 1.5 + result * 1.5 + min(3, len(concepts))))
    sentences = max(1, len(re.findall("[.!?]", answer)))
    clarity = round(
        min(
            10,
            1 + 6 * detail + int(5 <= length / sentences <= 32) + int(sentences > 1) + int(action),
        )
    )
    if length < 5 or len(set(words)) < 4:
        content, clarity, fit = 1, 1, min(fit, 2)
    if fit <= 3:
        content = min(content, 3)
    total = round((content + clarity + fit) / 3, 1)
    strength = (
        "You describe an action and its impact."
        if action and result
        else "You identify a concrete action."
        if action
        else "You make a connection to the question."
        if fit >= 5
        else "You made a start. Give a more specific example on your next attempt."
    )
    missing = (
        f"Explain how your example relates to {focus}."
        if fit < 5
        else "Explain your own decision and why you made it."
        if not action
        else "Include a measurable outcome or validation step."
        if not result
        else "Discuss one alternative and why you ruled it out."
    )
    return {
        "correctness": content,
        "clarity": clarity,
        "relevance_to_jd": fit,
        "overall_score": total,
        "strengths": strength,
        "missing_points": missing,
        "ideal_answer_hint": hint,
        "method": "Local",
        "follow_up_question": f"What specific action would you take in this situation, and how would you check its impact on {focus}?"
        if total < 6.5
        else "",
    }
