from collections import defaultdict


def reciprocal_rank_fusion(
    dense_hits: list[dict],
    sparse_hits: list[dict],
    k: int = 60,
    top_k: int = 20,
) -> list[dict]:
    fused = defaultdict(float)
    meta: dict[str, dict] = {}

    for rank, hit in enumerate(dense_hits, start=1):
        cid = hit['chunk_id']
        fused[cid] += 1.0 / (k + rank)
        meta[cid] = {**hit, 'source': 'dense'}

    for rank, hit in enumerate(sparse_hits, start=1):
        cid = hit['chunk_id']
        fused[cid] += 1.0 / (k + rank)
        if cid in meta:
            meta[cid]['source'] = 'hybrid'
        else:
            meta[cid] = {**hit, 'source': 'sparse'}

    ranked = sorted(fused.items(), key=lambda it: it[1], reverse=True)[:top_k]
    return [{**meta[cid], 'fused_score': score} for cid, score in ranked]
