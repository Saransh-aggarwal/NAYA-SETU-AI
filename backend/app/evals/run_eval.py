"""Offline RAG evaluation runner computing routing, Recall@3, MRR, abstention, and context metrics."""

import json
import sys
from pathlib import Path

from ..core.config import Settings
from ..retrieval import answer, retrieve_passages

DATASET_PATH = Path(__file__).with_name("golden_dataset.json")


def run_eval(dataset_path: Path = DATASET_PATH) -> dict:
    cfg = Settings(_env_file=None, enable_ai=False, embedding_model=None)
    items = json.loads(dataset_path.read_text())

    topic_total = topic_hits = 0
    paraphrase_total = paraphrase_hits = 0
    passage_total = passage_recall3 = 0
    passage_mrr_sum = 0.0
    abstain_total = abstain_hits = 0
    multiturn_total = multiturn_hits = 0
    failures: list[dict] = []

    for case in items:
        kind = case["kind"]
        q = case["question"]
        if kind in ("topic", "paraphrase"):
            res = answer(cfg, q)
            ok = res.get("topic") == case["expected_topic"] and (
                case["expected_term"] in res.get("answer", "")
            )
            topic_total += 1
            topic_hits += int(ok)
            if kind == "paraphrase":
                paraphrase_total += 1
                paraphrase_hits += int(ok)
            if not ok:
                failures.append({"id": case["id"], "got": res.get("topic"), "expected": case["expected_topic"]})
        elif kind == "passage":
            ids, _ = retrieve_passages(cfg, q, top_k=3)
            from ..retrieval import PASSAGES

            urls = [PASSAGES[i]["url"] for i in ids]
            hit_rank = next(
                (rank for rank, u in enumerate(urls, 1) if case["expected_url_substr"] in u),
                None,
            )
            passage_total += 1
            if hit_rank is not None:
                passage_recall3 += 1
                passage_mrr_sum += 1.0 / hit_rank
            else:
                failures.append({"id": case["id"], "got": urls, "expected": case["expected_url_substr"]})
        elif kind == "abstain":
            res = answer(cfg, q)
            ok = not res.get("sources")
            abstain_total += 1
            abstain_hits += int(ok)
            if not ok:
                failures.append({"id": case["id"], "got": res.get("topic"), "expected": "abstain"})
        elif kind in ("multiturn", "topic_switch"):
            if "expected_topic" not in case:
                continue
            res = answer(cfg, q, previous=case.get("previous", ""))
            ok = res.get("topic") == case["expected_topic"]
            multiturn_total += 1
            multiturn_hits += int(ok)
            if not ok:
                failures.append({"id": case["id"], "got": res.get("topic"), "expected": case["expected_topic"]})

    metrics = {
        "topic_accuracy": round(topic_hits / max(topic_total, 1), 3),
        "paraphrase_accuracy": round(paraphrase_hits / max(paraphrase_total, 1), 3),
        "passage_recall_at_3": round(passage_recall3 / max(passage_total, 1), 3),
        "passage_mrr": round(passage_mrr_sum / max(passage_total, 1), 3),
        "abstention_accuracy": round(abstain_hits / max(abstain_total, 1), 3),
        "multiturn_accuracy": round(multiturn_hits / max(multiturn_total, 1), 3),
        "counts": {
            "topic": f"{topic_hits}/{topic_total}",
            "paraphrase": f"{paraphrase_hits}/{paraphrase_total}",
            "passage": f"{passage_recall3}/{passage_total}",
            "abstain": f"{abstain_hits}/{abstain_total}",
            "multiturn": f"{multiturn_hits}/{multiturn_total}",
        },
        "failures": failures,
    }
    return metrics


def main() -> int:
    metrics = run_eval()
    print(json.dumps(metrics, indent=2))
    thresholds = [
        metrics["topic_accuracy"],
        metrics["passage_recall_at_3"],
        metrics["abstention_accuracy"],
        metrics["multiturn_accuracy"],
    ]
    return 0 if all(score >= 0.90 for score in thresholds) else 1


if __name__ == "__main__":
    sys.exit(main())
