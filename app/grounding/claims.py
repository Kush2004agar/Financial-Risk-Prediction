from __future__ import annotations


def extract_atomic_claims(answer: str) -> list[str]:
    # deterministic claim split fallback
    claims = []
    for part in answer.replace('\n', ' ').split('.'):
        p = part.strip()
        if p:
            claims.append(p)
    return claims[:12]
