"""Transparent keyword extraction and a TF-IDF retrieval model fitted on the job corpus."""

import hashlib
import re
from functools import lru_cache

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sqlalchemy import or_, select

from ..models import Job, Resume

NAMES = [
    "Python",
    "Java",
    "JavaScript",
    "TypeScript",
    "React",
    "Node.js",
    "Express",
    "Next.js",
    "HTML",
    "CSS",
    "Tailwind CSS",
    "Redux",
    "Vue",
    "Angular",
    "Svelte",
    "GraphQL",
    "REST APIs",
    "SQL",
    "PostgreSQL",
    "MySQL",
    "SQLite",
    "MongoDB",
    "Redis",
    "C++",
    "C#",
    ".NET",
    "Go",
    "Rust",
    "Ruby",
    "Rails",
    "Scala",
    "Kotlin",
    "Swift",
    "PHP",
    "C",
    "Bash",
    "Linux",
    "Django",
    "Flask",
    "FastAPI",
    "Spring Boot",
    "Git",
    "Docker",
    "Kubernetes",
    "AWS",
    "Azure",
    "GCP",
    "Terraform",
    "CI/CD",
    "Jenkins",
    "PyTorch",
    "TensorFlow",
    "Scikit-learn",
    "Pandas",
    "NumPy",
    "Machine Learning",
    "Deep Learning",
    "NLP",
    "Computer Vision",
    "LLMs",
    "AI",
    "Data Science",
    "Statistics",
    "Data Analysis",
    "Spark",
    "Kafka",
    "Snowflake",
    "Databricks",
    "Airflow",
    "ETL",
    "Tableau",
    "Power BI",
    "Excel",
    "PowerPoint",
    "Salesforce",
    "Figma",
    "Product Design",
    "UX",
    "UI",
    "Design Systems",
    "Prototyping",
    "User Research",
    "Product Management",
    "Roadmaps",
    "A/B Testing",
    "Accessibility",
    "Testing",
    "Jest",
    "Selenium",
    "Playwright",
    "Agile",
    "Scrum",
    "Jira",
    "System Design",
    "Distributed Systems",
    "Microservices",
    "Data Structures",
    "Algorithms",
    "Performance",
    "Android",
    "iOS",
    "React Native",
    "Flutter",
    "Networking",
    "Security",
    "Cybersecurity",
    "Observability",
    "Data Engineering",
    "Data Visualization",
    "Marketing",
    "SEO",
    "CRM",
    "Sales",
    "Customer Success",
    "Account Management",
    "Recruiting",
    "Accounting",
    "Financial Modeling",
    "Finance",
    "Project Management",
    "Leadership",
    "Communication",
    "Collaboration",
    "Problem Solving",
]
ALIASES = {
    "React": ["reactjs", "react.js"],
    "JavaScript": ["js", "es6"],
    "Node.js": ["nodejs", "node js"],
    "Next.js": ["nextjs"],
    "REST APIs": ["REST", "RESTful", "REST API", "RESTful APIs"],
    "PostgreSQL": ["postgres"],
    "Vue": ["vue.js", "vuejs"],
    "Tailwind CSS": ["tailwind", "tailwindcss"],
    "Go": ["golang"],
    "Machine Learning": ["ml"],
    "LLMs": ["llm", "large language models"],
    "NLP": ["natural language processing"],
    "AI": ["artificial intelligence"],
    "AWS": ["Amazon Web Services"],
    "GCP": ["Google Cloud"],
    "CI/CD": ["ci cd", "continuous integration"],
    "Scikit-learn": ["sklearn"],
    "Figma": ["figma design"],
    "Kubernetes": ["k8s"],
    "HTML": ["html5"],
    "CSS": ["css3"],
    "Testing": ["unit tests", "unit testing", "automated tests"],
    "Problem Solving": ["problem-solving"],
    "UX": ["user experience"],
    "UI": ["user interface"],
}
patterns = {}
for name in NAMES:
    keys = [name] + ALIASES.get(name, [])
    variants = [re.escape(s) if s in ("Go", "C") else "(?i:" + re.escape(s) + ")" for s in keys]
    patterns[name] = re.compile(r"(?<![\w.])(?:" + "|".join(variants) + r")(?![\w#+])")


def skills(text):
    return [s for s, pattern in patterns.items() if pattern.search(text)]


def job_skills(title, description):
    # A frequency cap prevents long lists of incidental mentions dominating the score.
    text = description.replace("Go-to-market", "GTM")
    hits = {s: len(p.findall(text)) + int(bool(p.search(title))) * 4 for s, p in patterns.items()}
    return sorted((s for s, v in hits.items() if v), key=lambda s: -hits[s])[:12]


def active_resume(db, uid):
    return db.scalar(
        select(Resume)
        .where(Resume.user_id == uid)
        .order_by(Resume.updated_at.desc(), Resume.id.desc())
    )


def visible(uid):
    return or_(Job.owner_id.is_(None), Job.owner_id == uid)


def corpus(jobs):
    return [
        (" ".join([j.title] * 3 + j.required_skills * 4) + " " + j.description[:5000]) for j in jobs
    ]


@lru_cache(maxsize=3)
def model(documents):
    tf = TfidfVectorizer(
        stop_words="english", sublinear_tf=True, ngram_range=(1, 2), max_features=22000
    )
    return tf, tf.fit_transform(documents)


def rank(db, uid, resume=None):
    jobs = list(db.scalars(select(Job).where(Job.active, visible(uid)).order_by(Job.id)))
    if not resume or not jobs:
        return jobs, {}
    version = hashlib.sha256(("2" + str([(j.id, j.synced) for j in jobs])).encode()).hexdigest()
    if resume.matches and resume.matches.get("version") == version:
        return jobs, resume.matches["scores"]
    parsed = resume.parsed_json
    known = {s.casefold() for s in parsed["core_skills"]}
    doc = resume.raw_text + " " + " ".join(parsed["core_skills"] * 4)
    try:
        tf, matrix = model(tuple(corpus(jobs)))
        similarities = cosine_similarity(tf.transform([doc]), matrix)[0]
    except ValueError:
        similarities = [0] * len(jobs)
    scores = {}
    for j, sim in zip(jobs, similarities):
        matched = [s for s in j.required_skills if s.casefold() in known]
        coverage = len(matched) / len(j.required_skills) if j.required_skills else 0
        similarity = float(max(0, min(1, sim)))
        # Sparse listings need supporting evidence beyond one generic term.
        title_words = set(re.findall(r"[a-z]{3,}", j.title.lower())) - {
            "the",
            "and",
            "for",
            "senior",
            "junior",
            "intern",
            "new",
            "grad",
            "staff",
        }
        role_hit = bool(title_words.intersection(re.findall(r"[a-z]{3,}", doc.lower())))
        evidence = min(1, len(j.required_skills) / 5)
        # Sparse bigram vectors rarely approach 1. Saturate the text subscore at 0.30.
        value = (
            0.65 * coverage * (0.55 + 0.45 * evidence)
            + 0.2 * min(1, similarity / 0.30)
            + 0.15 * role_hit
            if j.required_skills
            else 0.8 * similarity + 0.2 * role_hit
        )
        scores[str(j.id)] = {
            "score": round(value * 100),
            "matched": matched,
            "missing": [s for s in j.required_skills if s not in matched],
            "coverage": round(coverage * 100),
            "similarity": round(similarity * 100),
            "title_overlap": role_hit,
        }
    resume.matches = {"version": version, "scores": scores}
    db.commit()
    return jobs, scores
