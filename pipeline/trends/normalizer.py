import re
from typing import Optional
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import numpy as np
from ..utils.text import normalize_text, remove_stopwords
from ..utils.logger import get_logger

logger = get_logger(__name__)

SIMILARITY_THRESHOLD = 0.85


def normalize_topic(topic: str) -> str:
    text = normalize_text(topic)
    tokens = text.split()
    tokens = remove_stopwords(tokens)
    return " ".join(tokens)


def cluster_and_deduplicate(topics: list[dict], threshold: float = SIMILARITY_THRESHOLD) -> list[dict]:
    if not topics:
        return []

    normalized = [normalize_topic(t["topic"]) for t in topics]
    non_empty = [(i, n) for i, n in enumerate(normalized) if n.strip()]

    if len(non_empty) < 2:
        return topics

    indices = [i for i, _ in non_empty]
    texts = [n for _, n in non_empty]

    try:
        vectorizer = TfidfVectorizer(ngram_range=(1, 2), max_features=5000)
        tfidf_matrix = vectorizer.fit_transform(texts)
        sim_matrix = cosine_similarity(tfidf_matrix)
    except Exception as e:
        logger.warning("Clustering failed, returning deduplicated by text", error=str(e))
        seen = set()
        result = []
        for t in topics:
            key = normalize_topic(t["topic"])
            if key not in seen:
                seen.add(key)
                result.append(t)
        return result

    kept = set()
    merged: list[dict] = []
    n = len(texts)

    for i in range(n):
        orig_idx = indices[i]
        if orig_idx in kept:
            continue
        kept.add(orig_idx)
        best = dict(topics[orig_idx])

        for j in range(i + 1, n):
            orig_j = indices[j]
            if orig_j in kept:
                continue
            if sim_matrix[i, j] >= threshold:
                kept.add(orig_j)
                if topics[orig_j]["score"] > best["score"]:
                    best = dict(topics[orig_j])

        merged.append(best)

    merged.sort(key=lambda x: x["score"], reverse=True)
    logger.info("Topics after clustering", before=len(topics), after=len(merged))
    return merged


def rank_topics(topics: list[dict], top_n: int = 15) -> list[dict]:
    source_weight = {"google": 1.0, "reddit": 0.9, "rss": 0.75}
    scored = []
    for t in topics:
        weight = source_weight.get(t.get("source", "rss"), 0.7)
        final_score = t.get("score", 0.5) * weight
        scored.append({**t, "final_score": final_score})
    scored.sort(key=lambda x: x["final_score"], reverse=True)
    return scored[:top_n]
