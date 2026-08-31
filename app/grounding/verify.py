from __future__ import annotations


def _coverage(claim: str, text: str) -> float:
    c = set(claim.lower().split())
    t = set(text.lower().split())
    if not c:
        return 0.0
    return len(c & t) / len(c)


def verify_claims(claims: list[str], evidence_chunks: list[dict], support_threshold: float = 0.5) -> dict:
    results = []
    for claim in claims:
        best = []
        best_score = 0.0
        for ev in evidence_chunks:
            score = _coverage(claim, ev.get('text', ''))
            if score > best_score:
                best_score = score
                best = [[ev.get('doc_name', 'UNKNOWN'), int(ev.get('page_num', -1))]]
        label = 'SUPPORTED' if best_score >= support_threshold else 'UNSUPPORTED'
        results.append({'claim': claim, 'label': label, 'citations': best if label == 'SUPPORTED' else []})
    return {'results': results}
