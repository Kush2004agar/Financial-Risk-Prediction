from __future__ import annotations


def generate_query_variants(question: str, session_summary: str, n: int = 4) -> list[str]:
    """Deterministic fallback expansion without LLM calls.

    Replace with provider-backed prompt expansion in production.
    """
    seeds = [
        question,
        f'{question} key risk factors',
        f'{question} policy thresholds',
        f'{question} exceptions and caveats',
        f'{session_summary} {question}'.strip(),
    ]
    out: list[str] = []
    seen = set()
    for q in seeds:
        q = ' '.join(q.split())
        if q and q not in seen:
            seen.add(q)
            out.append(q)
        if len(out) >= n + 1:
            break
    return out
