import re
from typing import Any

from app.auth import CallerContext
from app.data_store import DataStore
from app.exceptions import InvalidRequestError
from app.schemas import SearchFaqsArgs

_STOP_WORDS = {
    "a",
    "an",
    "the",
    "is",
    "are",
    "was",
    "were",
    "do",
    "does",
    "did",
    "i",
    "my",
    "me",
    "we",
    "our",
    "you",
    "your",
    "to",
    "of",
    "in",
    "for",
    "on",
    "at",
    "by",
    "with",
    "from",
    "and",
    "or",
    "what",
    "how",
    "when",
    "where",
    "who",
    "which",
    "can",
    "could",
    "will",
    "would",
    "there",
    "if",
    "it",
    "this",
    "that",
}


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def search_faqs(
    store: DataStore,
    caller: CallerContext,
    args: SearchFaqsArgs,
) -> dict[str, Any]:
    raw_query = args.query.strip()
    if not raw_query:
        raise InvalidRequestError("query must be a non-empty string.")

    all_tokens = _tokenize(raw_query)
    if not all_tokens:
        return {"results": []}

    meaningful_tokens = [t for t in all_tokens if t not in _STOP_WORDS]
    query_tokens = meaningful_tokens if meaningful_tokens else all_tokens
    unique_query_tokens = list(dict.fromkeys(query_tokens))
    normalized_query = " ".join(all_tokens)

    scored: list[tuple[float, str, dict[str, Any]]] = []
    for faq in store.get_faqs():
        audience = str(faq.get("audience") or "all").lower()
        if audience == "internal" and caller.role != "coach":
            continue

        question = str(faq.get("question") or "")
        answer = str(faq.get("answer") or "")
        category = str(faq.get("category") or "")

        q_lower = " ".join(_tokenize(question))
        a_lower = " ".join(_tokenize(answer))
        q_tokens = set(_tokenize(question))
        a_tokens = set(_tokenize(answer))
        c_tokens = set(_tokenize(category))

        score = 0.0
        matched_count = 0

        if normalized_query and normalized_query in q_lower:
            score += 10.0
        elif normalized_query and normalized_query in a_lower:
            score += 5.0

        for tok in unique_query_tokens:
            hit = False
            if tok in q_tokens:
                score += 3.0
                hit = True
            if tok in c_tokens:
                score += 2.0
                hit = True
            if tok in a_tokens:
                score += 1.5
                hit = True
            if hit:
                matched_count += 1

        if matched_count == 0:
            continue

        ratio = matched_count / len(unique_query_tokens)
        if len(unique_query_tokens) >= 3 and ratio < 0.4 and score < 5.0:
            continue
        if score < 3.0:
            continue

        updated_at = str(faq.get("updated_at") or "")
        scored.append(
            (
                score,
                updated_at,
                {
                    "faq_id": faq.get("faq_id"),
                    "question": question,
                    "answer": answer,
                    "updated_at": faq.get("updated_at"),
                },
            )
        )

    # Sort descending by score, then descending by updated_at
    scored.sort(key=lambda item: (item[0], item[1]), reverse=True)

    return {"results": [item[2] for item in scored]}
