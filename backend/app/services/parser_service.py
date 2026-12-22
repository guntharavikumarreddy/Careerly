import io
import re
from datetime import date
from zipfile import ZipFile

from docx import Document
from fastapi import HTTPException
from pypdf import PdfReader

from ..schemas import Parsed
from .ai import generate
from .matcher_service import skills


def extract(filename, data):
    if len(data) > 5 * 1024 * 1024:
        raise HTTPException(
            413, "Your file exceeds 5 MB. Upload a smaller resume or paste its text."
        )
    buffer = io.BytesIO(data)
    try:
        if filename.lower().endswith(".pdf") and data.startswith(b"%PDF"):
            reader = PdfReader(buffer, strict=False)
            if reader.is_encrypted or len(reader.pages) > 15:
                raise HTTPException(422, "Use an unlocked PDF with at most 15 pages.")
            text = "\n".join((p.extract_text() or "") for p in reader.pages)
        elif filename.lower().endswith(".docx") and data.startswith(b"PK"):
            with ZipFile(buffer) as z:
                if sum(x.file_size for x in z.infolist()) > 25000000 or len(z.infolist()) > 800:
                    raise HTTPException(413, "This document is too large when unpacked.")
            doc = Document(buffer)
            text = "\n".join(
                [p.text for p in doc.paragraphs]
                + [cell.text for t in doc.tables for row in t.rows for cell in row.cells]
            )
        else:
            raise HTTPException(422, "Please choose a valid PDF or DOCX file.")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            422, "Could not read this document. Try exporting it again, or paste the text."
        )
    text = text.replace("\x00", "").strip()
    if len(text) < 40:
        raise HTTPException(
            422, "Too little readable text. For a scanned PDF, paste the resume text instead."
        )
    return text[:60000]


def parse(text, enabled):
    ai = generate(
        enabled,
        Parsed,
        "Extract the applicant's skills, projects with technologies and a short summary, education, level, and paid years of experience. Default to zero years and fresher when unclear. Never invent details.",
        {"resume": text[:24000]},
    )
    if ai:
        # Keep technology names comparable with the local job vocabulary.
        normalized = skills(", ".join(ai["core_skills"]))
        ai["core_skills"] = list(
            dict.fromkeys(normalized + [s for s in ai["core_skills"] if not skills(s)])
        )[:100]
        return ai, "Gemini"
    lines = [line.strip(" \t•") for line in text.splitlines() if line.strip()]
    section = ""
    groups = {"projects": [], "education": [], "experience": [], "other": []}
    for line in lines:
        heading = re.match(
            r"^(?:my |key |relevant |personal |selected |technical |academic |professional |work |side )?(projects?|education|experience|internships?|skills|profile|summary|achievements|certifications|interests|languages|awards)\s*(?::\s*(.*)|$)",
            line,
            re.IGNORECASE,
        )
        if heading:
            label = heading[1].lower()
            section = (
                "projects"
                if label.startswith("project")
                else "experience"
                if label.startswith(("experience", "internship"))
                else label
            )
            line = heading[2] or ""
        if line:
            groups.get(section, groups["other"]).append(line)
    projects = []
    for item in groups["projects"]:
        name = re.split(r"\s*[:|–—]\s*| - | \(", item, 1)[0].strip()
        if (
            len(name) > 85
            or re.match(
                r"^(?:[-*]|built |developed |implemented |designed |used |created |stack )",
                item,
                re.IGNORECASE,
            )
        ) and projects:
            projects[-1]["summary"] = (projects[-1]["summary"] + " " + item)[:960]
            projects[-1]["tech_stack"] = skills(projects[-1]["summary"])[:40]
            continue
        if name and len(projects) < 12:
            projects.append(
                {"name": name[:85], "summary": item[:960], "tech_stack": skills(item)[:40]}
            )
    exp = "\n".join(groups["experience"])
    years = re.search(
        r"(\d{1,2}(?:\.\d+)?)\+?\s*(?:years?|yrs?)\b(?: of)?(?: professional| work| industry)? experience",
        text,
        re.IGNORECASE,
    )
    intervals = re.findall(
        r"((?:19|20)\d\d)\s*(?:-|–|—|to)\s*(?:[a-z]{3,9}\s*)?((?:19|20)\d\d|present|current|now)",
        exp,
        re.IGNORECASE,
    )
    periods = set()
    for a, b in intervals:
        periods.update(
            range(int(a), min(date.today().year, int(b) if b.isdigit() else date.today().year))
        )
    total = min(85, float(years[1]) if years else len(periods))
    education = groups["education"] or [
        s
        for s in lines
        if re.search("college|university|b[.]?tech|bachelor|master", s, re.IGNORECASE)
    ]
    result = Parsed(
        candidate_level="experienced" if total >= 1 else "fresher",
        core_skills=skills(text)[:100],
        years_experience=total,
        projects=projects,
        education=" · ".join(education)[:1200],
    )
    return result.model_dump(), "Local"
