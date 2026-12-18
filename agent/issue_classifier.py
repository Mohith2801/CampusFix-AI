"""Rule-based helpers: categories, urgency, safety, ID parsing, and a fallback
extractor used when the LLM is unavailable. The agent never depends on the LLM
to be *safe*; these rules run on every turn regardless."""
from __future__ import annotations

import re
from typing import Optional

CATEGORIES = [
    "Electrical", "Water & Plumbing", "Internet / Wi-Fi", "Cleaning & Hygiene",
    "Mess & Food", "Furniture & Civil", "Security & Safety", "Other",
]
URGENCIES = ["Low", "Medium", "High", "Critical"]
INTENTS = {"report_issue", "check_status", "confirm", "deny", "cancel", "greeting", "thanks", "other"}

DEFAULT_OPTIONS = {
    "Electrical": ["power outage", "fan or light not working", "faulty switch or socket", "AC not cooling"],
    "Water & Plumbing": ["no water supply", "leaking tap or pipe", "low pressure", "dirty water"],
    "Internet / Wi-Fi": ["no connection", "very slow speed", "router not working"],
    "Cleaning & Hygiene": ["room not cleaned", "dirty bathroom", "garbage not collected", "pests"],
    "Mess & Food": ["food quality", "hygiene", "timing", "quantity"],
    "Furniture & Civil": ["door or window broken", "bed or cupboard damaged", "ceiling or wall damage"],
    "Security & Safety": ["unauthorised entry", "theft", "gate or CCTV problem", "feeling unsafe"],
    "Other": [],
}

CATEGORY_KEYWORDS = {
    "Electrical": ["fan", "light", "lights", "tubelight", "tube light", "bulb", "ac", "air conditioner",
                   "electric", "electricity", "current", "power", "switch", "socket", "plug", "wiring",
                   "mcb", "fuse", "inverter", "cooler", "heater", "కరెంట్", "ఫ్యాన్", "లైట్"],
    "Water & Plumbing": ["water", "tap", "leak", "leaking", "pipe", "drain", "drainage", "toilet", "flush",
                         "washroom", "shower", "sink", "tank", "motor", "borewell", "geyser",
                         "neellu", "nellu", "నీళ్లు", "నీళ్ళు", "నీరు", "ట్యాప్"],
    "Internet / Wi-Fi": ["wifi", "wi-fi", "internet", "network", "router", "lan", "broadband", "ethernet",
                         "వైఫై", "ఇంటర్నెట్"],
    "Cleaning & Hygiene": ["clean", "cleaning", "dirty", "garbage", "dustbin", "trash", "sweep", "mop",
                           "cockroach", "cockroaches", "rat", "rats", "mosquito", "mosquitoes", "pest",
                           "smell", "stink", "bathroom"],
    "Mess & Food": ["mess", "food", "meal", "breakfast", "lunch", "dinner", "canteen", "rice", "curry",
                    "chapati", "tiffin", "snacks", "అన్నం"],
    "Furniture & Civil": ["door", "window", "lock", "key", "bed", "cot", "mattress", "cupboard", "almirah",
                          "table", "chair", "wall", "ceiling", "roof", "crack", "glass", "hinge", "latch", "shelf"],
    "Security & Safety": ["security", "guard", "theft", "stolen", "stole", "cctv", "gate", "unsafe",
                          "stranger", "intruder", "harassment", "ragging"],
}

SYMPTOMS = {
    "working", "avvatledu", "avvadam", "ravatledu", "raledu", "paniledu", "poyindi", "leak", "leaking",
    "broken", "slow", "dirty", "smell", "stink", "flickering", "noise", "stuck", "blocked", "clogged",
    "overflow", "cracked", "damaged", "stolen", "missing", "dripping", "dead", "tripping", "sparking",
    "no", "not", "without", "failed", "fail", "cold", "late", "insects", "cockroaches", "off",
}
GENERIC_WORDS = {"problem", "issue", "complaint", "something", "wrong", "trouble"}

_CRITICAL = re.compile(
    r"\bfire\b|\bsmoke\b|\bspark(s|ing)?\b|short[- ]?circuit|\bshock\b|electrocut|gas leak|\bsnake\b|"
    r"\bbleeding\b|\binjur|unconscious|\bfainted\b|\bragging\b|harass|\bmolest|stuck in (the )?lift|"
    r"ceiling (fell|collapsed)|\bcollapse|మంటలు|షాక్|పాము|అగ్ని", re.I)
_HIGH = re.compile(
    r"no water|water (is )?not (coming|available)|no electricity|power (cut|outage|failure)|no power|"
    r"\bsewage|\boverflow|\bflood|locked (out|in)|lift (is )?not working", re.I)
_LOW = re.compile(r"\bminor\b|\bslight(ly)?\b|\bpaint|\bsuggest|\bnot urgent|\bcosmetic", re.I)

_TENGLISH = {
    "lo", "avvatledu", "avvadam", "nunchi", "undi", "ledu", "ledhu", "kavali", "poyindi", "cheyyi",
    "ekkada", "emiti", "enti", "naku", "maa", "mee", "chala", "kaadu", "kadu", "vachindi", "ravatledu",
    "paniledu", "raledu", "neellu", "nellu", "avunu", "sare", "vaddu", "cheppandi",
}
YES = {"yes", "yeah", "yep", "ya", "yup", "ok", "okay", "correct", "right", "sure", "confirm", "avunu",
       "avnu", "sare", "haan", "ha", "sahi", "అవును", "సరే", "సరైనదే"}
NO = {"no", "nope", "nah", "kadu", "kaadu", "vaddu", "nahi", "wrong", "కాదు", "వద్దు"}
CANCEL = {"cancel", "stop", "nevermind", "reset", "రద్దు"}
THANKS = {"thanks", "thank", "thankyou", "dhanyavadalu", "ధన్యవాదాలు"}
GREET = {"hi", "hello", "hey", "namaste", "namaskaram", "నమస్తే", "నమస్కారం"}
_BLOCK_STOP = {"in", "is", "no", "of", "at", "to", "on", "and", "or", "the", "we", "it"}


def tokenize(text: str) -> list[str]:
    return re.findall(r"[\w\u0C00-\u0C7F']+", (text or "").lower().replace("a/c", "ac"))


def detect_language(text: str) -> str:
    if re.search(r"[\u0C00-\u0C7F]", text or ""):
        return "te"
    if set(tokenize(text)) & _TENGLISH:
        return "mixed"
    return "en"


def classify_category(text: str) -> Optional[str]:
    low = (text or "").lower().replace("a/c", "ac")
    toks = set(tokenize(low))
    best, best_score = None, 0
    for cat, kws in CATEGORY_KEYWORDS.items():
        score = sum(1 for k in kws if (k in low if " " in k else k in toks))
        if score > best_score:
            best, best_score = cat, score
    return best


def classify_urgency(text: str) -> str:
    if _CRITICAL.search(text or ""):
        return "Critical"
    if _HIGH.search(text or ""):
        return "High"
    if _LOW.search(text or ""):
        return "Low"
    return "Medium"


def detect_safety(text: str) -> bool:
    return bool(_CRITICAL.search(text or ""))


def normalize_ticket_id(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    m = re.search(r"C\s*F[\s\-_.]*((?:\d[\s\-_.]*){4,6})", str(value), re.I)
    if not m:
        return None
    digits = re.sub(r"\D", "", m.group(1))
    return f"CF-{digits}" if digits else None


def find_ticket_id(text: str) -> Optional[str]:
    """Tolerates speech-to-text variants: 'CF-1004', 'cf 1004', 'C F 1 0 0 4', 'C.F. 1004'."""
    return normalize_ticket_id((text or "").replace(".", " "))


def extract_block(text: str) -> Optional[str]:
    low = (text or "").lower()
    m = re.search(r"\b([a-z0-9]{1,2})\s*[-]?\s*(?:block|blk)\b", low)
    if m and m.group(1) not in _BLOCK_STOP:
        return m.group(1).upper()
    m = re.search(r"\b(?:block|blk)\s*(?:no\.?|number|num)?\s*[-:]?\s*([a-z0-9]{1,3})\b", low)
    if m and m.group(1) not in _BLOCK_STOP:
        return m.group(1).upper()
    return None


def extract_room(text: str, bare_ok: bool = False) -> Optional[str]:
    low = (text or "").lower()
    m = re.search(r"\b(?:room|rm)\s*(?:no\.?|number|num|#)?\s*[-:]?\s*(\d{1,4}[a-z]?)\b", low)
    if m:
        return m.group(1).upper()
    if bare_ok:
        m = re.fullmatch(r"\D*(\d{1,4}[a-z]?)\D*", low.strip())
        if m:
            return m.group(1).upper()
    return None


def _clean_str(v) -> Optional[str]:
    if v is None:
        return None
    s = str(v).strip()
    if not s or s.lower() in {"null", "none", "unknown", "n/a", "na", "not provided", "unspecified"}:
        return None
    return s


def normalize_extraction(raw: dict) -> dict:
    """Coerce whatever the LLM (or rules) returned into a safe, fully-populated dict."""
    raw = raw if isinstance(raw, dict) else {}
    intent = raw.get("intent") if raw.get("intent") in INTENTS else "other"
    cat = next((c for c in CATEGORIES if str(raw.get("category", "")).strip().lower() == c.lower()), None)
    urg = next((u for u in URGENCIES if str(raw.get("urgency", "")).strip().lower() == u.lower()), None)
    clear = raw.get("issue_clear")
    opts = raw.get("clarify_options")
    lang = raw.get("user_language")
    return {
        "intent": intent,
        "language": lang if lang in ("en", "te", "mixed") else None,
        "category": cat,
        "issue_summary": _clean_str(raw.get("issue_summary")),
        "issue_summary_te": _clean_str(raw.get("issue_summary_te")),
        "issue_clear": clear if isinstance(clear, bool) else None,
        "clarify_options": [str(o) for o in opts][:4] if isinstance(opts, list) else [],
        "block": _clean_str(raw.get("block")),
        "room": _clean_str(raw.get("room")),
        "urgency": urg,
        "ticket_id": normalize_ticket_id(_clean_str(raw.get("ticket_id"))),
    }


def rule_based_extract(text: str, stage: str = "collecting") -> dict:
    """Degraded-mode understanding. Crude, but keeps the agent useful if the LLM is down."""
    toks = tokenize(text)
    tokset = set(toks)
    category = classify_category(text)
    out = {"user_language": detect_language(text), "category": category, "urgency": classify_urgency(text),
           "block": extract_block(text), "room": extract_room(text), "ticket_id": find_ticket_id(text)}
    short = len(toks) <= 6
    if tokset & CANCEL:
        intent = "cancel"
    elif out["ticket_id"] or (tokset & {"status", "track", "tracking", "స్థితి"} and
                              tokset & {"ticket", "complaint", "request"}):
        intent = "check_status"
    elif short and not category and tokset & NO:
        intent = "deny"
    elif short and not category and tokset & YES:
        intent = "confirm"
    elif tokset & THANKS and not category:
        intent = "thanks"
    elif tokset & GREET and not category:
        intent = "greeting"
    elif category or len(toks) >= 3:
        intent = "report_issue"
    else:
        intent = "other"
    out["intent"] = intent
    if intent == "report_issue" and category:
        # only treat the message as an issue description if it actually names a problem area;
        # "block B room 204" must not overwrite a good summary collected earlier
        out["issue_summary"] = (text or "").strip()[:160]
        out["issue_clear"] = bool(category and (tokset & SYMPTOMS) and not (tokset & GENERIC_WORDS))
        out["clarify_options"] = DEFAULT_OPTIONS.get(category or "Other", [])
    return out
