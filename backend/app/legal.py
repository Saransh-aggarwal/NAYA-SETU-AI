"""Reviewed issue outlines. Only this registry supplies legal authorities."""

import re
from dataclasses import dataclass

from .retrieval_data import GUIDES

URLS = {
    "cp": "https://www.indiacode.nic.in/bitstream/123456789/12808/1/the_consumer_protection_act%2C_2019_no._35_of_2019_date_09.08.2019.pdf#page=21",
    "cp3": "https://static.investindia.gov.in/s3fs-public/2019-08/Consumer%20protection%20act%202019.pdf#page=28",
    "ec": "https://consumeraffairs.gov.in/public/upload/files/E%20commerce%20rules_1732703966.pdf#page=10",
    "w": "https://www.indiacode.nic.in/bitstream/123456789/15274/1/the_code_on_wages.pdf#page=9",
    "we": "https://www.labour.gov.in/static/uploads/2025/12/0fd090d29a4576739079a7b565c8ca9d.pdf#page=2",
    "w2": "https://www.indiacode.nic.in/bitstream/123456789/15793/1/aA2019-29.pdf?v=20260528131811#page=22",
    "rt2": "https://www.indiacode.nic.in/bitstream/123456789/18971/1/rti_act%2C_2005_%28amended%29-english_version_22_pages.pdf#page=7",
    "rt3": "https://www.indiacode.nic.in/bitstream/123456789/18971/1/rti_act%2C_2005_%28amended%29-english_version_22_pages.pdf#page=15",
    "rr": "https://nsb.dgma.gov.in/website/assets/pdfs/rules/The%20Right%20to%20Information%20Rules%2C%202012.pdf#page=2",
    "la": "https://www.indiacode.nic.in/bitstream/123456789/19731/1/book_for_upload.pdf#page=12",
    "la2": "https://www.indiacode.nic.in/bitstream/123456789/19731/1/book_for_upload.pdf#page=13",
    "bn": "https://bprd.mha.gov.in/uploads/pdf/SOP_on_Zero_FIR%20%26%20eFIR%20-%20NCL%202023.pdf#page=10",
    "ni": "https://www.indiacode.nic.in/bitstream/123456789/15327/1/negotiable_instruments_act%2C_1881.pdf#page=28",
    "police": "https://www.indiacode.nic.in/bitstream/123456789/20340/1/bnss%2C_2023.pdf#page=67",
}


@dataclass(frozen=True)
class Issue:
    pattern: str
    title: str
    view: str
    authorities: tuple
    steps: tuple
    clarify: str
    guide: str = ""


def cite(key, title, text):
    return {"title": title, "text": text, "url": URLS[key]}


ISSUES = {
    "consumer": Issue(
        r"consumer (complaint|forum|court|protection|commission|dispute|rights)|defective|faulty (phone|product)|seller|refund|e[- ]?commerce|consumer helpline",
        "Defective goods and consumer remedies",
        "If a product bought for personal use was defective, you can ask for repair, replacement or a refund. The key issue is whether the evidence establishes a defect. A change of mind alone is different.",
        (
            cite(
                "cp",
                "Consumer Protection Act, 2019 · Section 39(1)(a)–(c)",
                "The District Commission can order removal of a proven defect, replacement or return of the price. A particular remedy is not automatic.",
            ),
            cite(
                "ec",
                "Consumer Protection (E-Commerce) Rules, 2020 · Rule 6(3)",
                "For a marketplace sale, a seller cannot refuse a return or refund for defective goods under the conditions in this rule. Confirm who sold the goods before relying on it.",
            ),
            cite(
                "cp3",
                "Consumer Protection Act, 2019 · Section 69",
                "Generally, file within two years of the cause of action. A Commission may allow delay for sufficient cause and must record its reasons. Do not assume correspondence restarts time.",
            ),
        ),
        (
            "Save the invoice, listing, defect photos and seller’s replies. Write down the purchase, discovery and refusal dates.",
            "Request a specific remedy in writing. For pre-litigation help call the National Consumer Helpline on 1915. Check the appropriate Commission and filing period promptly.",
        ),
        "Was the purchase for personal use? When did you discover the defect, and was the seller a marketplace vendor or the store itself?",
        "consumer_complaint",
    ),
    "wages": Issue(
        r"unpaid (salary|wages|pay)|salary|wages?|paycheck|code on wages|employer.{0,24}(pay|paid)|not (been )?paid (me|my)",
        "Delayed or unpaid wages",
        "Separate earned wages from disputed bonuses or other dues. The payment period, employment status and date the amount became payable determine which rules to examine.",
        (
            cite(
                "we",
                "Labour Ministry · S.O. 5322(E), 21 November 2025",
                "Sections 17 and 45 came into force on 21 November 2025. Earlier dues require a separate check of the applicable law.",
            ),
            cite(
                "w",
                "Code on Wages, 2019 · Section 17(1)(iv), (2)–(4)",
                "For covered monthly wages the ordinary payment deadline is the end of the seventh day of the following month. Separation from employment and other applicable time limits can change this.",
            ),
            cite(
                "w2",
                "Code on Wages, 2019 · Section 45(1), (4) and (6)",
                "An employee can apply to the appointed claims authority. The ordinary period is three years from the claim arising, with possible extension for sufficient cause.",
            ),
        ),
        (
            "Compare salary slips, attendance and bank credits month by month. Separate amounts due, amounts paid and the balance.",
            "Send a dated reconciliation to payroll. Check the competent labour authority for the establishment and preserve proof of delivery.",
        ),
        "Which state is the establishment in, which pay periods are unpaid, and are you still employed?",
        "salary_notice",
    ),
    "rti": Issue(
        r"rti|right to information|public information officer|cpio",
        "Access to public records",
        "Identify the public authority holding the records. If you have already applied, the date of receipt and any reply determine whether a first appeal is the next step.",
        (
            cite(
                "rt2",
                "Right to Information Act, 2005 · Sections 6(1)–(2) and 7(1)–(2)",
                "Specify the information sought. Reasons are not required. The ordinary response period is 30 days from receipt, or 48 hours for life or liberty. Failure to decide in time is deemed refusal.",
            ),
            cite(
                "rt3",
                "Right to Information Act, 2005 · Section 19(1)",
                "A first appeal goes to the senior officer in the same authority, ordinarily within 30 days of the response period expiring or receiving the decision. Delay may be excused for sufficient cause.",
            ),
            cite(
                "rr",
                "Central RTI Rules, 2012 · Rules 3 and 5",
                "For central authorities the application fee is ₹10. Below-poverty-line applicants can claim exemption with the prescribed certificate. Check separate rules for state authorities.",
            ),
        ),
        (
            "List specific records, date ranges and the format you want. Keep submission and payment receipts.",
            "If challenging a refusal or delay, attach the request, receipt and any reply. Explain what information remains outstanding.",
        ),
        "Is this a central or state authority? When was the request received, and did you get a fee notice, transfer or refusal?",
        "rti_application",
    ),
    "police": Issue(
        r"fir|police (complaint|station|refused|refusing|will not|won.t)|cognizable|cognisable|bnss|zero fir",
        "Reporting a cognizable offence",
        "First establish whether the facts disclose a cognizable offence. The following reporting route depends on that classification. A complaint draft alone does not establish that an FIR was registered.",
        (
            cite(
                "police",
                "Bharatiya Nagarik Suraksha Sanhita, 2023 · Section 173(1)",
                "Information about a cognizable offence can be given regardless of where it occurred. Electronic information must be signed within three days for recording under this provision.",
            ),
            cite(
                "bn",
                "BNSS, 2023 · Section 173(4) · BPR&D guidance",
                "If the officer in charge refuses to record such information, its substance can be sent in writing by post to the Superintendent of Police concerned. If that route fails, an application may be made to the Magistrate.",
            ),
        ),
        (
            "Prepare a factual timeline and preserve copies of communications and supporting evidence.",
            "Keep the station details and acknowledgement or postal receipt. Ask a local advocate about the next procedural step if recording is refused.",
        ),
        "What happened, when and where, and did the station refuse to record the report or provide a reference number?",
        "police_complaint",
    ),
    "cheque": Issue(
        r"cheque|check bounce|negotiable instruments|ni act",
        "Dishonoured cheque and demand notice",
        "A returned cheque alone does not establish liability. Check for a legally enforceable debt, timely presentation and a qualifying reason recorded by the bank.",
        (
            cite(
                "ni",
                "Negotiable Instruments Act, 1881 · Section 138, provisos (a)–(c)",
                "For a qualifying dishonour, the payee or holder in due course must make a written demand within 30 days of receiving the bank’s information. The drawer has 15 days from receipt of the notice to pay. These are separate periods.",
            ),
        ),
        (
            "Preserve the cheque, bank return memo, proof of the underlying debt and proof of service.",
            "Have an advocate check presentation, notice and any separate complaint deadline immediately. Do not calculate them all from the cheque date.",
        ),
        "What was the bank’s return reason, when did you learn of it, and when was any written demand delivered?",
    ),
    "affidavit": Issue(
        r"affidavits?|notary|notari[sz]ation",
        "Affidavit and attestation",
        "The receiving authority and purpose control the format. A power to take affidavits does not mean that every document requires notarisation.",
        (
            {
                **GUIDES["affidavit"],
                "title": "Notaries Act, 1952 · Section 8(1)(e)",
                "text": "A notary may administer an oath or take an affidavit. An unsigned generated draft has no such attestation.",
            },
        ),
        (
            "Obtain the recipient’s current specimen and check who may attest it.",
            "Separate facts known personally from information received from others. Confirm the verification, signing and stamp requirements locally.",
        ),
        "Which court, institution or department will receive the affidavit, in which state, and for what purpose?",
    ),
    "aid": Issue(
        r"legal aid|free (lawyer|advocate|legal services)|legal services authorities act",
        "Eligibility for legal aid",
        "Check both the eligibility category and the case itself. Income is only one possible route to eligibility.",
        (
            cite(
                "la",
                "Legal Services Authorities Act, 1987 · Section 12",
                "Qualifying categories include women, children and persons in custody, among others. Income-based limits depend on the applicable criteria.",
            ),
            cite(
                "la2",
                "Legal Services Authorities Act, 1987 · Section 13(1)",
                "The authority must also be satisfied that there is a prima facie case to bring or defend.",
            ),
        ),
        (
            "Call NALSA on 15100 or contact your District Legal Services Authority.",
            "Bring your case papers, hearing dates and available proof of eligibility.",
        ),
        "Where is the matter pending and which eligibility category might apply?",
    ),
}


def match_issue(question):
    text = question.lower()
    matches = [
        key
        for key, item in ISSUES.items()
        if re.search(r"\b(?:" + item.pattern + r")\b", text)
    ]
    return matches


_TOPIC_KEYS = list(ISSUES.keys())
_TOPIC_HINTS = {
    "consumer": "online store broken damaged mobile phone laptop electronics defective return refund marketplace warranty seller buyer",
    "wages": "boss company employer income salary wages pay unpaid delayed tankhwa vetan paycheck payroll final settlement dues",
    "rti": "right to information rti public authority cpio pio government records application appeal delay central state fee",
    "police": "cops thana police station fir zero fir cognizable offence complaint report refused register crime harassment threat",
    "cheque": "cheque check bounce bounced dishonoured dishonored bank return memo negotiable instruments debt demand notice",
    "affidavit": "affidavit sworn declaration oath notary attest attestation stamp paper verification deponent",
    "aid": "free lawyer advocate vakil legal aid nalsa 15100 dlsa indigent women children custody eligibility",
}
_TOPIC_DOCS = [
    f"{k} | {ISSUES[k].title} | {_TOPIC_HINTS[k]} | "
    + " ".join(a["title"] + " " + a["text"] for a in ISSUES[k].authorities)
    for k in _TOPIC_KEYS
]


def _topic_indexes():
    from .services.hybrid import BM25Index, SemanticFallbackIndex

    return BM25Index(_TOPIC_DOCS), SemanticFallbackIndex(_TOPIC_DOCS)


_BM25_TOPICS, _SEM_TOPICS = _topic_indexes()


def match_issue_hybrid(question: str) -> tuple[list[str], str]:
    """Tiered router: exact regex first, then BM25 + semantic synonym RRF voting."""
    exact = match_issue(question)
    if exact:
        return exact, "high"
    # Avoid routing vague standalone notice requests or unknown domains.
    if re.search(
        r"\b(legal notice|send a notice|demand notice|rent|eviction|divorce|custody|property tax|astronomy|weather|recipe)\b",
        question,
        re.IGNORECASE,
    ):
        return [], "low"
    from .services.hybrid import rrf_fuse

    bm25_hits = _BM25_TOPICS.rank(question, top_k=3)
    sem_hits = _SEM_TOPICS.rank(question, top_k=3)
    if not bm25_hits and not sem_hits:
        return [], "low"
    sem_top = sem_hits[0][1] if sem_hits else 0.0
    bm25_top = bm25_hits[0][1] if bm25_hits else 0.0
    # Strict threshold to preserve high abstention accuracy on out-of-scope queries.
    if sem_top < 0.22 and bm25_top < 2.5:
        return [], "low"
    fused = rrf_fuse(
        [
            [i for i, _ in bm25_hits],
            [i for i, _ in sem_hits],
        ]
    )
    if not fused:
        return [], "low"
    best_idx, best_score = fused[0]
    # Ensure semantic hit clearly supports the top candidate.
    if len(fused) > 1 and fused[1][1] >= best_score * 0.96 and sem_top < 0.35:
        return [_TOPIC_KEYS[i] for i, _ in fused[:2]], "medium"
    if sem_top >= 0.22 or bm25_top >= 2.5:
        return [_TOPIC_KEYS[best_idx]], "medium" if sem_top < 0.35 else "high"
    return [], "low"


def brief(issue, application="", followup=""):
    sources = list(issue.authorities)
    if issue.guide:
        sources.append(GUIDES[issue.guide])
    sections = [{"heading": "Initial assessment", "text": issue.view}]
    if application:
        sections.append(
            {"heading": "How this may apply · AI-assisted", "text": application}
        )
    sections.extend(
        [
            {
                "heading": "Relevant provisions",
                "text": "\n\n".join(
                    f"[{i}] {p['title']}\n{p['text']}"
                    for i, p in enumerate(issue.authorities, 1)
                ),
            },
            {
                "heading": "Practical next steps",
                "text": "\n".join(
                    f"{i}. {step}" for i, step in enumerate(issue.steps, 1)
                ),
            },
            {"heading": "What to clarify", "text": followup or issue.clarify},
        ]
    )
    return {
        "issue": issue.title,
        "sections": sections,
        "sources": sources,
        "answer": "\n\n".join(p["heading"] + "\n" + p["text"] for p in sections),
    }


# Authority identifiers are scoped to a topic and a type of instrument.
REFERENCES = {
    "consumer": {"section": {"39", "39(1)", "69"}, "rule": {"6", "6(3)"}},
    "wages": {
        "section": {
            "17",
            "17(1)",
            "17(2)",
            "17(3)",
            "17(4)",
            "45",
            "45(1)",
            "45(4)",
            "45(6)",
        }
    },
    "police": {"section": {"173", "173(1)", "173(4)"}},
    "affidavit": {"section": {"8", "8(1)", "8(1)(e)"}},
    "cheque": {"section": {"138"}},
    "aid": {"section": {"12", "13", "13(1)"}},
    "rti": {
        "section": {"6", "6(1)", "6(2)", "7", "7(1)", "7(2)", "19", "19(1)"},
        "rule": {"3", "5"},
    },
}


def unsupported(key, question):
    requested = re.findall(
        r"\b(section|rule|article|sec\.?|s\.)s?\s*(\d+[a-z]*(?:\([a-z0-9]+\))*)",
        question.lower(),
    )
    return any(
        n
        not in REFERENCES[key].get("section" if label.startswith("s") else label, set())
        for label, n in requested
    )


def focus(key, question):
    """Respond to common fact patterns even with AI disabled."""
    lower = question.lower()
    if key == "rti" and re.search(
        r"no (reply|response)|unanswered|appeal|not received|delay", lower
    ):
        return "Check the receipt date first. If the ordinary response period has expired without a decision, consider a first appeal under Section 19(1). Document any transfer or fee request before counting time."
    if key == "consumer" and re.search("online|marketplace|e-commerce", lower):
        return "Identify the seller on the invoice. For defective goods sold through a marketplace, Rule 6(3) directly addresses a seller’s refusal to take them back or refund payment. If the platform sold its own stock, check the separate rules for that business model."
    if key == "wages" and re.search("resigned|terminated|dismissed|resignation", lower):
        return "Separation from employment can change the payment deadline. Check Section 17(2) and distinguish earned wages from other final-settlement items before applying an ordinary payroll deadline."
    if key == "police" and re.search("refus|declin|would not|won.t", lower):
        return "If the station refused to record information disclosing a cognizable offence, the written escalation route in Section 173(4) is particularly relevant. Preserve evidence of what you reported and when."
    return ISSUES[key].view
