"""Derive searchable locations from the employer location field, never the job description."""

import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

COUNTRIES = json.loads(Path(__file__).with_name("countries.json").read_text(encoding="utf8"))
ALIASES = {
    "US": "usa|u.s.|u.s.a.|us|united states of america|usca|nyc|sf|ssf|san francisco|san francsico|new york|chicago|seattle|seattle metro|austin|los angeles|san diego|santa barbara|denver|phoenix|mountain view|palo alto|sunnyvale|boston|atlanta|bellevue|dallas|detroit|miami|houston|california|texas|arizona|washington|virginia|oregon|maryland|alabama|ohio|illinois|colorado|delaware|new jersey|north carolina|south carolina|pennsylvania|michigan|florida|massachusetts|connecticut|new hampshire|kansas|oklahoma|rhode island|missouri|indiana",
    "GB": "uk|u.k.|england|london|wales|scotland|northern ireland|manchester|edinburgh|belfast|great britain",
    "IN": "bengaluru|bangalore|mumbai|hyderabad|gurgaon|gurugram|delhi|noida|chennai|pune|kolkata|ahmedabad|jaipur|kochi|karnataka|maharashtra|telangana|tamil nadu|gujarat|kerala",
    "CA": "toronto|ontario|montreal|vancouver|ottawa|calgary|quebec|british columbia|alberta|ca-remote",
    "IE": "dublin|cork|galway",
    "AU": "sydney|brisbane|melbourne|perth|adelaide|queensland|new south wales",
    "DE": "munich|berlin|hamburg|frankfurt|cologne",
    "FR": "paris|lyon",
    "ES": "barcelona|madrid",
    "IT": "milan|rome",
    "NL": "amsterdam|rotterdam|utrecht",
    "PT": "lisbon|porto",
    "CZ": "czech republic|prague",
    "PL": "warsaw|krakow",
    "CH": "zurich|geneva",
    "SE": "stockholm|gothenburg",
    "DK": "copenhagen|aarhus",
    "RO": "bucharest",
    "RS": "belgrade",
    "IL": "tel aviv|herzliya",
    "BR": "sao paulo|rio de janeiro",
    "MX": "cdmx|mexico city",
    "AE": "uae|dubai|abu dhabi",
    "KR": "seoul|korea",
    "JP": "tokyo|osaka",
    "TW": "taipei",
    "CN": "shanghai|beijing|shenzhen",
    "HK": "hong kong",
    "SG": "singapore",
    "ID": "jakarta|bali",
    "PH": "manila|cebu",
    "TH": "bangkok",
    "MY": "kuala lumpur",
    "NZ": "auckland|wellington",
    "ZA": "johannesburg|cape town",
    "NG": "lagos|abuja",
    "EG": "cairo",
    "KE": "nairobi",
    "BD": "dhaka",
    "PK": "karachi|lahore|islamabad",
    "AR": "buenos aires",
    "CO": "bogota",
    "TR": "turkey|istanbul",
    "WW": "anywhere in the world|remote worldwide|globally remote|worldwide",
    "SA": "ksa|riyadh|jeddah",
}


def fold(value):
    return "".join(
        c for c in unicodedata.normalize("NFKD", value.casefold()) if not unicodedata.combining(c)
    )


NAMES = {fold(name): code for code, name in COUNTRIES.items() if code != "XX"}
for code, aliases in ALIASES.items():
    NAMES.update({fold(name): code for name in aliases.split("|")})
SEARCH = re.compile(
    r"(?<!\w)(?:" + "|".join(map(re.escape, sorted(NAMES, key=len, reverse=True))) + r")(?!\w)"
)


@lru_cache(maxsize=4096)
def countries(location):
    text = fold(location).replace("new-york", "new york")
    text = re.sub(r"\blondon,\s*(?:ontario|on)\b", "toronto", text)
    text = re.sub(r"\bdublin,\s*(?:ca|california|ohio)\b", "california", text)
    text = re.sub(r"\b(?:atlanta, |savannah, )georgia\b", "atlanta", text)
    # Do not interpret general words like "in" or the US state abbreviations CA/IL as countries.
    found = {NAMES[m.group()] for m in SEARCH.finditer(text)}
    if "GE" in found and "US" in found and "remote - georgia" in text:
        found.discard("GE")
    found.update(
        re.findall(r"\b(?:IE|SG|AE|MX|BR|JP|CH|GB|DE|NL|FR|AU|NZ|ES|PT|DK|SE|PL)\b", location)
    )
    if not found and re.search(
        r"\b(?:NY|NYC|SEA|CHI|ATL|TX|MA|FL|WA|NJ|VA|MD|MI|DC|IL|NC|GA)\b", location
    ):
        found.add("US")
    if not found and location.strip() in {"IN", "CA", "TOR"}:
        found.add("IN" if location.strip() == "IN" else "CA")
    return tuple(sorted(found)) or ("XX",)


CATEGORIES = [
    (
        "Legal, risk & compliance",
        r"intellectual property|licensing|money laundering|critical harms|abuse|financial crime",
    ),
    ("Finance & accounting", r"accounts payable|accounts receivable|pricing|finsys"),
    (
        "Sales & partnerships",
        r"partner (?:development|manager)|client partner|solutions consultants?|solutions architects?|deal desk|accounts manager|revenue strategist|business development",
    ),
    ("People & recruiting", r"candidate experience"),
    (
        "Customer support & success",
        r"inbound specialist|concierge|partner service|professional services|implementation specialist|product adoption|enterprise services",
    ),
    (
        "Operations & strategy",
        r"market (?:manager|coordinator|associate)|chief of staff|country lead|supply|corporate development|deployment strategist|quality manager",
    ),
    ("Design & UX", r"design(?:er|ing)?|ux|ui|illustrator|user research|creative director"),
    (
        "Data & AI",
        r"data|ai|genai|ml|machine learning|applied scientist|analytics|artificial intelligence|research scientist|statistician|bi analyst",
    ),
    (
        "Security & IT",
        r"cybersecurity|security|it|network administrator|technology support|systems administrator|infosec",
    ),
    (
        "Sales & partnerships",
        r"sales|business development|account (?:executive|manager|director)|partnerships?|alliances|solutions (?:engineer|architect)|presales|commercial|account director",
    ),
    (
        "Marketing & communications",
        r"marketing|content|communications?|growth|advertising|campaigns?|public relations|social media|copywriter|brand|events?",
    ),
    (
        "Finance & accounting",
        r"financial|finance|accounting|accountant|accountancy|payroll|treasury|tax|billing|fp&a|auditor|audit|collections|procurement|controller",
    ),
    (
        "Legal, risk & compliance",
        r"legal|counsel|risk|policy|compliance|fraud|trust (?:and|&) safety|privacy|regulatory|lawyer|aml|kyc",
    ),
    (
        "People & recruiting",
        r"talent|people|human resources|hr|recruit(?:er|ing|ment)|workplace|compensation|benefits|employee relations",
    ),
    (
        "Customer support & success",
        r"customer|support|client services|community|success|onboarding|technical account manager",
    ),
    (
        "Product & program management",
        r"product (?:manager|management|lead|owner|director)|program|project management|project manager|scrum|product strategy",
    ),
    (
        "Engineering",
        r"engineer(?:s|ing)?|developer|software|frontend|backend|full.?stack|devops|sre|architect|infrastructure|qa|programmer|quality assurance|platform",
    ),
    (
        "Operations & strategy",
        r"operations?|strategy|business|supply chain|facilities|strategic|logistics|administrative|executive assistant|planning|analyst|management",
    ),
]
RULES = [
    (category, re.compile(r"\b(?:" + pattern + r")\b", re.I)) for category, pattern in CATEGORIES
]


@lru_cache(maxsize=8192)
def category(title):
    # Prefer the actual function over the team name after a separator.
    function = re.split(r",| [–—-] | \| ", title, 1)[0]
    for part in (function, title):
        if re.search(r"\b(?:software|backend|frontend|full.?stack) engineer", part, re.I):
            return "Engineering"
        for name, pattern in RULES:
            if pattern.search(part):
                return name
    return "Other roles"
