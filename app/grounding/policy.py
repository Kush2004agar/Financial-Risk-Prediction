from app.models import REJECTION_TEXT


def enforce_grounding(verification: dict, min_supported_ratio: float = 1.0) -> dict:
    results = verification.get('results', [])
    if not results:
        return {'status': 'reject', 'answer': REJECTION_TEXT, 'citations': []}

    supported = sum(1 for r in results if r.get('label') == 'SUPPORTED')
    ratio = supported / max(1, len(results))
    citations_ok = all(r.get('citations') for r in results if r.get('label') in {'SUPPORTED', 'PARTIAL'})

    if ratio < min_supported_ratio or not citations_ok:
        return {'status': 'reject', 'answer': REJECTION_TEXT, 'citations': []}

    merged = []
    seen = set()
    for r in results:
        for doc_name, page_num in r.get('citations', []):
            k = (doc_name, page_num)
            if k not in seen:
                seen.add(k)
                merged.append({'doc_name': doc_name, 'page_num': page_num})

    return {'status': 'accept', 'citations': merged}
