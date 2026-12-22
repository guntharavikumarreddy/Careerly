"""Confirm a role via its publisher. Never fetch a URL provided by an applicant."""

import re
from urllib.parse import parse_qs, urlsplit

import requests

BOARDS = {"Figma", "Reddit", "Discord", "GitLab", "Cloudflare"}
SITES = {
    "Stripe": ("stripe.com", "/jobs/search"),
    "Dropbox": ("jobs.dropbox.com", "/listing/{id}"),
    "Coinbase": ("www.coinbase.com", "/careers/positions/{id}"),
    "Airbnb": ("careers.airbnb.com", "/positions/{id}"),
    "Databricks": ("databricks.com", "/company/careers/open-positions/job"),
    "Pinterest": ("www.pinterestcareers.com", "/jobs"),
}
COMPANIES = BOARDS.union(SITES)


def approved_url(company, identifier, url):
    """Only the expected board or employer path for this specific posting is allowed."""
    if company not in COMPANIES or not re.fullmatch(r"[1-9]\d*", str(identifier)):
        return False
    try:
        parsed = urlsplit(url)
        query = parse_qs(parsed.query, keep_blank_values=True)
        if parsed.scheme != "https" or parsed.fragment or parsed.netloc != parsed.hostname:
            return False
        if query and query != {"gh_jid": [str(identifier)]}:
            return False
        path = parsed.path.rstrip("/")
        if parsed.hostname in {"job-boards.greenhouse.io", "boards.greenhouse.io"}:
            return path == f"/{company.lower()}/jobs/{identifier}"
        if company in SITES:
            host, template = SITES[company]
            return (
                parsed.hostname == host
                and path == template.format(id=identifier)
                and ("{id}" in template or bool(query))
            )
    except (ValueError, TypeError, AttributeError):
        return False
    return False


def valid_post(company, post):
    return (
        isinstance(post, dict)
        and post.get("internal_job_id") is not None
        and bool(str(post.get("title") or "").strip())
        and approved_url(company, post.get("id"), post.get("absolute_url", ""))
        and not re.search(
            r"\b(?:talent (?:pool|community|network)|general application|expression of interest|future opportunities)\b",
            post["title"],
            re.I,
        )
    )


def confirm(company, external_id):
    """Return a trusted current destination or a status explaining why it is withheld."""
    ident = external_id.rsplit(":", 1)[-1]
    if (
        company not in COMPANIES
        or external_id != f"gh:{company}:{ident}"
        or not re.fullmatch(r"[1-9]\d*", ident)
    ):
        return "untrusted", None
    try:
        res = requests.get(
            f"https://boards-api.greenhouse.io/v1/boards/{company.lower()}/jobs/{ident}",
            timeout=(3, 6),
            allow_redirects=False,
            headers={"Cache-Control": "no-cache"},
        )
        if res.status_code in (404, 410):
            return "closed", None
        if res.status_code != 200:
            return "unavailable", None
        current = res.json()
        if not valid_post(company, current) or str(current["id"]) != ident:
            return "untrusted", None
        return "confirmed", current
    except (requests.RequestException, ValueError, TypeError, KeyError):
        return "unavailable", None
