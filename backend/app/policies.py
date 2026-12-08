"""Versioned lexical retrieval over the synthetic financial policy corpus."""

import math
import re
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

POLICY_PATH = Path(__file__).resolve().parents[2] / "fixtures" / "policies"
WORD = re.compile(r"[a-z0-9]+(?:\.[0-9]+)?")
STOP_WORDS = set(
    "a above all an and any are as at be before by can could do does for from had has "
    "have how i if in is it its me must my of on one or our should that the their "
    "this to two under use was we what when where which who why will with without you".split()
)
ALIASES = {
    "accounts": "account",
    "ap": "invoice",
    "approval": "approve",
    "approvals": "approve",
    "approved": "approve",
    "approving": "approve",
    "authorization": "authorize",
    "authorized": "authorize",
    "changed": "change",
    "changes": "change",
    "discrepancies": "discrepancy",
    "duplicates": "duplicate",
    "invoices": "invoice",
    "mandatory": "require",
    "orders": "order",
    "payments": "payment",
    "permitted": "tolerance",
    "po": "order",
    "pricing": "price",
    "prices": "price",
    "receipt": "receipt",
    "receipts": "receipt",
    "required": "require",
    "requirements": "require",
    "requisition": "order",
    "suppliers": "supplier",
    "thresholds": "threshold",
    "tolerances": "tolerance",
    "vendors": "supplier",
    "vendor": "supplier",
    "verified": "verify",
    "verification": "verify",
}


@dataclass(frozen=True)
class PolicyChunk:
    id: str
    title: str
    version: str
    section: str
    excerpt: str
    words: Counter[str]


def _tokens(text: str) -> list[str]:
    cleaned = re.sub(r"(?<=\d),(?=\d{3}\b)", "", text.lower())
    return [ALIASES.get(word, word) for word in WORD.findall(cleaned) if word not in STOP_WORDS]


@lru_cache(maxsize=1)
def policy_chunks() -> tuple[PolicyChunk, ...]:
    """Ingest Markdown policy files into versioned heading-based evidence chunks."""
    chunks = []
    for path in sorted(POLICY_PATH.glob("*.md")):
        metadata, *sections = path.read_text(encoding="utf-8").split("\n## ")
        title, version = metadata.strip().splitlines()
        title = title.removeprefix("# ")
        version = version.removeprefix("Version: ")
        for content in sections:
            section, _, body = content.strip().partition("\n")
            excerpt = " ".join(body.split())
            words = Counter(_tokens(f"{title} {section} {excerpt}"))
            chunks.append(PolicyChunk(path.stem, title, version, section, excerpt, words))
    return tuple(chunks)


def _evidence_rank(query: str, chunks: tuple[PolicyChunk, ...]) -> list[tuple[float, PolicyChunk]]:
    if not chunks:
        return []
    terms = set(_tokens(query))
    sizes = [sum(chunk.words.values()) for chunk in chunks]
    average_size = sum(sizes) / len(sizes)
    frequencies = Counter(term for chunk in chunks for term in chunk.words.keys() & terms)
    ranked = []
    for chunk, size in zip(chunks, sizes, strict=True):
        matched = chunk.words.keys() & terms
        # A generic topic word alone provides weak evidence for a multi-term question.
        if not matched or (len(terms) > 2 and len(matched) < 2):
            continue
        score = 0.0
        for term in sorted(matched):
            frequency = frequencies[term]
            idf = math.log1p((len(chunks) - frequency + 0.5) / (frequency + 0.5))
            occurrences = chunk.words[term]
            denominator = occurrences + 1.2 * (0.25 + 0.75 * size / average_size)
            score += idf * occurrences * 2.2 / denominator
        ranked.append((score, chunk))
    return sorted(ranked, key=lambda entry: (-entry[0], entry[1].id, entry[1].section))


def search_policies(query: str, limit: int = 3) -> dict:
    """Return ranked evidence and an extractive response, or explicitly abstain."""
    ranked = _evidence_rank(query, policy_chunks())
    evidence = []
    if ranked:
        for score, chunk in ranked[: max(1, min(limit, 8))]:
            if score < ranked[0][0] * 0.35:
                break
            evidence.append(
                {
                    "id": chunk.id,
                    "title": chunk.title,
                    "version": chunk.version,
                    "section": chunk.section,
                    "excerpt": chunk.excerpt,
                    "score": round(score, 3),
                }
            )
    return {
        "method": "lexical",
        "query": query,
        "answer": evidence[0]["excerpt"]
        if evidence
        else "The indexed policies do not provide enough evidence.",
        "abstained": not evidence,
        "results": evidence,
    }
