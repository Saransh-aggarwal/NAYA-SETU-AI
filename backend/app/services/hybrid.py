"""Hybrid retrieval: Okapi BM25 + lightweight semantic synonym/n-gram index + RRF voting."""

import math
import re
from collections import Counter

STOPWORDS = {
    "a",
    "an",
    "the",
    "to",
    "for",
    "on",
    "or",
    "and",
    "of",
    "in",
    "with",
    "is",
    "this",
    "who",
    "what",
    "can",
    "i",
    "how",
    "are",
    "do",
    "my",
    "it",
    "me",
    "from",
    "about",
    "was",
    "were",
    "have",
    "has",
    "had",
    "not",
    "will",
    "would",
    "should",
    "could",
    "if",
    "when",
    "where",
    "which",
    "any",
    "please",
    "help",
}

# Domain synonym expansion for colloquial English & Hinglish legal phrasing.
SYNONYMS: dict[str, tuple[str, ...]] = {
    "boss": ("employer", "salary", "wages"),
    "company": ("employer", "salary", "wages"),
    "income": ("salary", "wages"),
    "pay": ("salary", "wages", "payment"),
    "paid": ("salary", "wages", "payment"),
    "unpaid": ("salary", "wages", "delayed"),
    "tankhwa": ("salary", "wages"),
    "vetan": ("salary", "wages"),
    "broken": ("defective", "faulty"),
    "damaged": ("defective", "faulty"),
    "mobile": ("phone", "product", "consumer"),
    "laptop": ("product", "defective", "consumer"),
    "store": ("seller", "refund", "consumer"),
    "shop": ("seller", "refund", "consumer"),
    "amazon": ("marketplace", "online", "seller"),
    "flipkart": ("marketplace", "online", "seller"),
    "cops": ("police", "fir", "station"),
    "thana": ("police", "station", "fir"),
    "check": ("cheque", "bounce", "dishonour"),
    "dishonored": ("dishonour", "cheque", "bounce"),
    "dishonoured": ("dishonour", "cheque", "bounce"),
    "bounced": ("bounce", "cheque", "dishonour"),
    "lawyer": ("advocate", "legal", "aid"),
    "vakil": ("advocate", "legal", "aid"),
    "free": ("aid", "nalsa", "15100"),
    "stamp": ("notary", "affidavit", "attestation"),
    "attest": ("affidavit", "notary", "attestation"),
    "govt": ("government", "authority", "public"),
    "information": ("rti", "records", "public"),
    "cybercrime": ("cyber", "crime", "portal"),
    "cyber": ("cybercrime", "crime", "portal"),
}


def tokenize(text: str, *, expand_synonyms: bool = False) -> list[str]:
    tokens = [
        t
        for t in re.findall(r"[a-z0-9]+", text.lower())
        if t not in STOPWORDS and (len(t) > 1 or t.isdigit())
    ]
    if not expand_synonyms:
        return tokens
    expanded = list(tokens)
    for tok in tokens:
        expanded.extend(SYNONYMS.get(tok, ()))
    return expanded


def _char_ngrams(text: str, n: int = 3) -> list[str]:
    cleaned = re.sub(r"[^a-z0-9 ]+", " ", text.lower())
    cleaned = " ".join(cleaned.split())
    if len(cleaned) < n:
        return [cleaned] if cleaned else []
    grams = []
    for word in cleaned.split():
        padded = f"<{word}>"
        if len(padded) >= n:
            grams.extend(padded[i : i + n] for i in range(len(padded) - n + 1))
    return grams


class BM25Index:
    """In-memory Okapi BM25 lexical retriever (exact statutory terms, numbers, codes)."""

    def __init__(self, documents: list[str], k1: float = 1.5, b: float = 0.75):
        self.k1 = k1
        self.b = b
        self.docs = [tokenize(d, expand_synonyms=False) for d in documents]
        self.n = len(self.docs)
        self.avgdl = (sum(len(d) for d in self.docs) / self.n) if self.n else 0.0
        self.df: Counter[str] = Counter()
        self.tfs: list[Counter[str]] = []
        for doc in self.docs:
            tf = Counter(doc)
            self.tfs.append(tf)
            for term in tf:
                self.df[term] += 1

    def score(self, query: str) -> list[float]:
        # Split known compound words (e.g. cybercrime -> cyber, crime) so BM25 finds exact phrases.
        raw_terms = tokenize(query, expand_synonyms=False)
        q_terms = list(raw_terms)
        for t in raw_terms:
            if t == "cybercrime":
                q_terms.extend(["cyber", "crime"])
        if not q_terms or not self.n:
            return [0.0] * self.n
        scores = [0.0] * self.n
        for term in q_terms:
            df = self.df.get(term, 0)
            if not df:
                continue
            idf = math.log(1.0 + (self.n - df + 0.5) / (df + 0.5))
            for idx, tf_map in enumerate(self.tfs):
                tf = tf_map.get(term, 0)
                if not tf:
                    continue
                dl = len(self.docs[idx])
                denom = tf + self.k1 * (
                    1.0 - self.b + self.b * (dl / (self.avgdl or 1.0))
                )
                scores[idx] += idf * (tf * (self.k1 + 1.0)) / denom
        return scores

    def rank(self, query: str, top_k: int = 5) -> list[tuple[int, float]]:
        scored = [
            (i, s) for i, s in enumerate(self.score(query)) if s > 0.0
        ]
        scored.sort(key=lambda item: item[1], reverse=True)
        return scored[:top_k]


class SemanticFallbackIndex:
    """Zero-dependency TF-IDF + synonym + char-3gram cosine index for serverless parity."""

    def __init__(self, documents: list[str]):
        self.n = len(documents)
        self.docs_features: list[Counter[str]] = []
        df: Counter[str] = Counter()
        for doc in documents:
            toks = tokenize(doc, expand_synonyms=True)
            feats = Counter(toks)
            feats.update(_char_ngrams(" ".join(toks), n=3))
            self.docs_features.append(feats)
            for f in feats:
                df[f] += 1
        self.idf = {
            f: math.log((1.0 + self.n) / (1.0 + count)) + 1.0
            for f, count in df.items()
        }
        self.doc_vecs = [self._to_vec(feats) for feats in self.docs_features]

    def _to_vec(self, feats: Counter[str]) -> tuple[dict[str, float], float]:
        vec = {
            f: (1.0 + math.log(count)) * self.idf[f]
            for f, count in feats.items()
            if f in self.idf
        }
        norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
        return vec, norm

    def rank(self, query: str, top_k: int = 5) -> list[tuple[int, float]]:
        toks = tokenize(query, expand_synonyms=True)
        if not toks or not self.n:
            return []
        q_feats = Counter(toks)
        q_feats.update(_char_ngrams(" ".join(toks), n=3))
        q_vec, q_norm = self._to_vec(q_feats)
        if not q_vec:
            return []
        scored: list[tuple[int, float]] = []
        for idx, (d_vec, d_norm) in enumerate(self.doc_vecs):
            dot = sum(val * d_vec.get(f, 0.0) for f, val in q_vec.items())
            if dot > 0.0:
                cos = dot / (q_norm * d_norm)
                scored.append((idx, cos))
        scored.sort(key=lambda item: item[1], reverse=True)
        return scored[:top_k]


def rrf_fuse(
    ranked_lists: list[list[int]],
    k: int = 60,
) -> list[tuple[int, float]]:
    """Reciprocal Rank Fusion (RRF) voting across multiple retriever rankings."""
    scores: dict[int, float] = {}
    for ranked in ranked_lists:
        for rank_idx, doc_id in enumerate(ranked, start=1):
            scores[doc_id] = scores.get(doc_id, 0.0) + 1.0 / (k + rank_idx)
    return sorted(scores.items(), key=lambda item: item[1], reverse=True)


def confidence_level(
    bm25_top: float,
    sem_top: float,
    matched_count: int,
) -> str:
    """Corrective RAG confidence gate classification."""
    if matched_count == 0:
        return "low"
    if bm25_top >= 1.5 or sem_top >= 0.35:
        return "high"
    return "medium"
