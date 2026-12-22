import json
import time
from io import BytesIO
from types import SimpleNamespace
from zipfile import ZipFile

from fastapi import HTTPException
from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from backend.app.documents import extract, render, review
from backend.app.evals.run_eval import run_eval
from backend.app.main import create_app
from backend.app.retrieval import answer
from backend.app.services.context import CaseState, extract_case_state
from backend.app.services.hybrid import BM25Index, SemanticFallbackIndex, rrf_fuse
from backend.app.services.ratelimit import MemoryRateLimiter

API = "/api/v1"
AUTH = {"Authorization": "Bearer " + "d" * 64}


def test_hybrid_bm25_semantic_rrf_and_paraphrase():
    docs = [
        "Employer withheld unpaid monthly salary and wages",
        "Defective mobile phone bought online from seller refusing refund",
        "Free legal aid and advocate helpline 15100",
    ]
    bm25 = BM25Index(docs)
    sem = SemanticFallbackIndex(docs)
    fused = rrf_fuse(
        [
            [i for i, _ in bm25.rank("boss income unpaid", top_k=3)],
            [i for i, _ in sem.rank("boss income unpaid", top_k=3)],
        ]
    )
    assert fused and fused[0][0] == 0

    cfg = Settings(_env_file=None, enable_ai=False, embedding_model=None)
    assert (
        answer(cfg, "Online store sent a broken mobile and refuses return")["topic"]
        == "consumer"
    )
    assert answer(cfg, "My boss has not given my monthly income or tankhwa")["topic"] == "wages"
    assert answer(cfg, "The cops at the local thana won't register my crime report")["topic"] == "police"


def test_case_state_accumulation_and_topic_switch():
    state, switched = extract_case_state(
        "My employer in Delhi withheld INR 50,000 salary for two months",
        "wages",
        None,
    )
    assert not switched
    assert state.topic == "wages" and state.state == "Delhi"
    assert "INR 50,000" in state.amounts
    assert any("two months" in d.lower() for d in state.dates)

    # Switching topic resets prior unrelated facts cleanly.
    switched_state, switched = extract_case_state(
        "My cheque bounced yesterday", "cheque", state
    )
    assert switched is True
    assert switched_state.topic == "cheque"
    assert switched_state.state is None and switched_state.amounts == []

    # Carryover works from structured CaseState.
    cfg = Settings(_env_file=None, enable_ai=False, embedding_model=None)
    res = answer(
        cfg,
        "What evidence should I keep?",
        case_state=CaseState(topic="wages", state="Delhi"),
    )
    assert res["topic"] == "wages" and res["retrieval"]["carried_over"] is True


def test_multiturn_disambiguation_candidates():
    cfg = Settings(_env_file=None, enable_ai=False, embedding_model=None)
    res = answer(cfg, "unpaid salary and defective goods")
    assert not res["sources"]
    topics = {c["topic"] for c in res.get("candidates", [])}
    assert {"wages", "consumer"}.issubset(topics)


def test_source_scoped_assess_verifier(monkeypatch):
    cfg = Settings(
        _env_file=None,
        enable_ai=True,
        ai_provider="gemini",
        ai_model="gemini-mock",
        gemini_api_key="dummy",
        embedding_model=None,
    )
    payloads = [
        # Grounded reference to 30 days & Section 19(1) must be ACCEPTED now.
        {
            "relevant": True,
            "application": "Because 40 days passed without a decision, Section 19(1) may allow a first appeal after the ordinary 30 days period.",
            "followup": "When was your RTI application received?",
        },
        # Ungrounded section 999 or guarantee must be REJECTED.
        {
            "relevant": True,
            "application": "Under Section 999 you are guaranteed a refund immediately.",
            "followup": "Do you have the receipt?",
        },
        # External URL must be REJECTED.
        {
            "relevant": True,
            "application": "Please check https://evil.example.com for your RTI appeal.",
            "followup": "Was this a central authority?",
        },
    ]
    idx = {"n": 0}

    def create(**_kwargs):
        data = payloads[idx["n"]]
        idx["n"] += 1
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(data)))]
        )

    monkeypatch.setattr(
        "backend.app.retrieval.client_for",
        lambda _cfg: SimpleNamespace(
            chat=SimpleNamespace(completions=SimpleNamespace(create=create))
        ),
    )
    q = "My central RTI request had no reply after 40 days"
    ok = answer(cfg, q, consent=True)
    assert "AI-assisted" in ok["answer"] and "fallback" not in ok["mode"]
    bad_cite = answer(cfg, q, consent=True)
    assert "999" not in bad_cite["answer"] and "fallback" in bad_cite["mode"]
    bad_url = answer(cfg, q, consent=True)
    assert "evil.example.com" not in bad_url["answer"] and "fallback" in bad_url["mode"]


def test_versioned_expiring_hmac_receipts():
    cfg = Settings(
        _env_file=None,
        hosted=True,
        receipt_secret="s" * 32,
        receipt_ttl_seconds=60,
    )
    with TestClient(create_app(cfg), headers=AUTH) as c:
        pdf_bytes = render("Affidavit Draft\nDate: 01-01-2026\nVerification\nSignature of deponent:", "pdf")
        analysis = c.post(
            API + "/analysis?type_id=affidavit",
            files={"file": ("a.pdf", pdf_bytes)},
        ).json()
        receipt = analysis["original_id"]
        assert receipt.startswith("v1.affidavit.")

        # Wrong type_id rejected
        assert (
            c.post(
                API + "/corrections",
                json={
                    "original_id": receipt,
                    "text": analysis["text"],
                    "confirm": True,
                    "format": "pdf",
                    "type_id": "rti_application",
                },
            ).status_code
            == 404
        )
        # Wrong owner rejected
        assert (
            c.post(
                API + "/corrections",
                headers={"Authorization": "Bearer " + "e" * 64},
                json={
                    "original_id": receipt,
                    "text": analysis["text"],
                    "confirm": True,
                    "format": "pdf",
                },
            ).status_code
            == 404
        )
        # Matching owner + type succeeds
        assert (
            c.post(
                API + "/corrections",
                json={
                    "original_id": receipt,
                    "text": analysis["text"],
                    "confirm": True,
                    "format": "pdf",
                    "type_id": "affidavit",
                },
            ).status_code
            == 200
        )

    # Expired receipt rejected
    expired_cfg = Settings(
        _env_file=None,
        hosted=True,
        receipt_secret="s" * 32,
        receipt_ttl_seconds=60,
    )
    import hashlib

    from backend.app.services.storage import HostedStatelessStorage

    owner_hash = hashlib.sha256(AUTH["Authorization"].encode()).hexdigest()
    store = HostedStatelessStorage(expired_cfg)
    old_exp = int(time.time()) - 10
    digest = hashlib.sha256(b"abc").hexdigest()
    mac = store._sign(owner_hash, "affidavit", digest, old_exp)
    old_receipt = f"v1.affidavit.{digest}.{old_exp}.{mac}"
    with TestClient(create_app(expired_cfg), headers=AUTH) as c:
        assert (
            c.post(
                API + "/corrections",
                json={
                    "original_id": old_receipt,
                    "text": "Test",
                    "confirm": True,
                    "format": "pdf",
                },
            ).status_code
            == 404
        )


def test_feedback_voting_and_health_head(tmp_path):
    cfg = Settings(
        _env_file=None,
        storage=tmp_path,
        database_url=f"sqlite:///{tmp_path}/fb.db",
        enable_ai=False,
    )
    with TestClient(create_app(cfg), headers=AUTH) as c:
        assert c.head(API + "/health").status_code == 200
        res = c.post(
            API + "/feedback",
            json={
                "question": "My cheque bounced",
                "rating": "down",
                "topic": "cheque",
                "mode": "Reviewed sources",
                "reason": "missing_state_rule",
            },
        )
        assert res.status_code == 200 and res.json()["status"] == "recorded"
        summary = c.get(API + "/feedback").json()
        assert summary["total"] == 1 and summary["down"] == 1
        # Verify raw question text is NOT stored in feedback summary.
        assert "cheque bounced" not in json.dumps(summary).lower()


def test_memory_rate_limiter_lru_and_dedup():
    limiter = MemoryRateLimiter(max_keys=3, max_dedup=2)
    assert limiter.allow("post", "ip1", limit=1, window_s=60)
    assert not limiter.allow("post", "ip1", limit=1, window_s=60)
    limiter.allow("post", "ip2", limit=1, window_s=60)
    limiter.allow("post", "ip3", limit=1, window_s=60)
    limiter.allow("post", "ip4", limit=1, window_s=60)
    assert len(limiter._hits) == 3

    assert limiter.dedup_claim("m1", ttl_s=60)
    assert not limiter.dedup_claim("m1", ttl_s=60)
    limiter.dedup_release("m1")
    assert limiter.dedup_claim("m1", ttl_s=60)


def test_docx_external_rels_blocked_and_type_review_checks():
    buf = BytesIO()
    with ZipFile(buf, "w") as z:
        z.writestr(
            "word/_rels/document.xml.rels",
            '<Relationships><Relationship Target="https://evil.example/x" TargetMode="External"/></Relationships>',
        )
    try:
        extract("bad.docx", buf.getvalue())
        raise AssertionError("Expected HTTPException for External TargetMode")
    except HTTPException as exc:
        assert exc.status_code == 422

    # Type-specific check catches missing Verification in affidavit.
    issues = review("Date: 01-01-2026\nSignature of deponent:", type_id="affidavit")["issues"]
    assert any("Verification" in msg for msg in issues)


def test_unicode_pdf_rendering_fallback():
    data = render("Legal Notice\nName: नमस्ते भारत\nSignature of sender:", "pdf")
    assert data.startswith(b"%PDF")


def test_golden_rag_eval_thresholds():
    metrics = run_eval()
    assert metrics["topic_accuracy"] >= 0.90, metrics
    assert metrics["passage_recall_at_3"] >= 0.90, metrics
    assert metrics["abstention_accuracy"] >= 0.90, metrics
    assert metrics["multiturn_accuracy"] >= 0.90, metrics
