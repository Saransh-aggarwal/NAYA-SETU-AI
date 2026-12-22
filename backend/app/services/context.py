"""Structured multi-turn case memory and standalone query rewriting."""

import re

from pydantic import BaseModel, ConfigDict, Field

STATES_AND_ALIASES = {
    "andhra pradesh": "Andhra Pradesh",
    "arunachal pradesh": "Arunachal Pradesh",
    "assam": "Assam",
    "bihar": "Bihar",
    "chhattisgarh": "Chhattisgarh",
    "goa": "Goa",
    "gujarat": "Gujarat",
    "haryana": "Haryana",
    "himachal pradesh": "Himachal Pradesh",
    "jharkhand": "Jharkhand",
    "karnataka": "Karnataka",
    "bengaluru": "Karnataka",
    "bangalore": "Karnataka",
    "kerala": "Kerala",
    "kochi": "Kerala",
    "madhya pradesh": "Madhya Pradesh",
    "bhopal": "Madhya Pradesh",
    "indore": "Madhya Pradesh",
    "maharashtra": "Maharashtra",
    "mumbai": "Maharashtra",
    "pune": "Maharashtra",
    "nagpur": "Maharashtra",
    "manipur": "Manipur",
    "meghalaya": "Meghalaya",
    "mizoram": "Mizoram",
    "nagaland": "Nagaland",
    "odisha": "Odisha",
    "bhubaneswar": "Odisha",
    "punjab": "Punjab",
    "chandigarh": "Chandigarh",
    "rajasthan": "Rajasthan",
    "jaipur": "Rajasthan",
    "sikkim": "Sikkim",
    "tamil nadu": "Tamil Nadu",
    "chennai": "Tamil Nadu",
    "telangana": "Telangana",
    "hyderabad": "Telangana",
    "tripura": "Tripura",
    "uttar pradesh": "Uttar Pradesh",
    "noida": "Uttar Pradesh",
    "lucknow": "Uttar Pradesh",
    "uttarakhand": "Uttarakhand",
    "west bengal": "West Bengal",
    "kolkata": "West Bengal",
    "delhi": "Delhi",
    "new delhi": "Delhi",
    "gurugram": "Haryana",
    "gurgaon": "Haryana",
    "jammu and kashmir": "Jammu and Kashmir",
    "ladakh": "Ladakh",
    "puducherry": "Puducherry",
}

_STATE_RE = re.compile(
    r"\b("
    + "|".join(
        sorted((re.escape(k) for k in STATES_AND_ALIASES), key=len, reverse=True)
    )
    + r")\b",
    re.IGNORECASE,
)

_AMOUNT_RE = re.compile(
    r"(?:₹|rs\.?|inr)\s*\d[\d,]*(?:\.\d{1,2})?",
    re.IGNORECASE,
)

_DATE_OR_DURATION_RE = re.compile(
    r"\b(?:\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}|\d{1,3}\s+(?:days?|months?|years?|weeks?)|(?:two|three|four|five|six)\s+(?:months?|weeks?|days?)|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\s+\d{4})\b",
    re.IGNORECASE,
)

_FOLLOWUP_RE = re.compile(
    r"\b(it|this|that|them|they|those|appeal|time limit|deadline|next step|which section|what evidence|how long|what fee|how much|where to file|where do i file|what documents|what if|company shut down|refuses?|escalate|still unpaid|same issue)\b",
    re.IGNORECASE,
)

_STATUS_PATTERNS = [
    (r"\b(resigned|resignation)\b", "resigned"),
    (r"\b(terminated|dismissed|fired)\b", "terminated"),
    (r"\b(online|marketplace|e[- ]?commerce)\b", "online_marketplace"),
    (r"\b(central\s+(?:rti|government|authority|govt))\b", "central_authority"),
    (r"\b(state\s+(?:rti|government|authority|govt))\b", "state_authority"),
    (r"\b(refus(?:ed|ing|al)?|declin(?:ed|ing)|won'?t\s+(?:register|file|refund))\b", "refused"),
    (r"\b(company\s+(?:shut|closed)|shut\s+down)\b", "employer_closed"),
]


class CaseState(BaseModel):
    """Compact structured fact memory maintained across turns without storing raw transcripts."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    topic: str | None = Field(default=None, max_length=40)
    state: str | None = Field(default=None, max_length=60)
    dates: list[str] = Field(default_factory=list, max_length=6)
    amounts: list[str] = Field(default_factory=list, max_length=6)
    status: str | None = Field(default=None, max_length=40)
    facts: list[str] = Field(default_factory=list, max_length=4)


def _merge_unique(existing: list[str], additions: list[str], limit: int) -> list[str]:
    merged = list(dict.fromkeys([*existing, *(a.strip() for a in additions if a.strip())]))
    return merged[:limit]


def extract_case_state(
    question: str,
    detected_topic: str | None,
    previous_state: CaseState | None = None,
) -> tuple[CaseState, bool]:
    """Update structured case memory. Resets cleanly on topic switch to avoid context bleed."""
    switched = False
    if (
        previous_state
        and detected_topic
        and previous_state.topic
        and detected_topic != previous_state.topic
    ):
        base = CaseState(topic=detected_topic)
        switched = True
    else:
        base = previous_state.model_copy(deep=True) if previous_state else CaseState()
        if detected_topic:
            base.topic = detected_topic

    state_match = _STATE_RE.search(question)
    if state_match:
        base.state = STATES_AND_ALIASES[state_match.group(1).lower()]

    dates = [m.group(0) for m in _DATE_OR_DURATION_RE.finditer(question)]
    if dates:
        base.dates = _merge_unique(base.dates, dates, 6)

    amounts = [m.group(0) for m in _AMOUNT_RE.finditer(question)]
    if amounts:
        base.amounts = _merge_unique(base.amounts, amounts, 6)

    for pattern, label in _STATUS_PATTERNS:
        if re.search(pattern, question, re.IGNORECASE):
            base.status = label
            break

    snippet = " ".join(question.strip().split())
    if snippet and detected_topic:
        compact = snippet[:140]
        if compact not in base.facts:
            base.facts = (base.facts + [compact])[-4:]

    return base, switched


def is_followup(question: str) -> bool:
    return bool(_FOLLOWUP_RE.search(question))


def rewrite_query(
    question: str,
    previous: str = "",
    case_state: CaseState | None = None,
) -> tuple[str, bool]:
    """Rewrite a follow-up query locally using structured case state or previous question."""
    if not is_followup(question):
        return question, False
    parts = [question.strip()]
    used_context = False
    if case_state and case_state.topic:
        context_bits = [case_state.topic]
        if case_state.state:
            context_bits.append(case_state.state)
        if case_state.status:
            context_bits.append(case_state.status.replace("_", " "))
        if case_state.dates:
            context_bits.extend(case_state.dates[:2])
        parts.append(" ".join(context_bits))
        used_context = True
    if previous.strip():
        parts.append(previous.strip()[:300])
        used_context = True
    return " ".join(parts), used_context
