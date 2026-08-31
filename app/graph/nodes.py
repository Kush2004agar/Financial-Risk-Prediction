from __future__ import annotations

from app.config import settings
from app.grounding.claims import extract_atomic_claims
from app.grounding.policy import enforce_grounding
from app.grounding.verify import verify_claims
from app.models import REJECTION_TEXT
from app.retrieval.expand import generate_query_variants
from app.retrieval.hybrid import reciprocal_rank_fusion


def load_question_row(state):
    return state


def session_memory_load(state):
    runtime = state['runtime']
    record = runtime.store.get(state['session_id'])
    state['session_summary'] = record['rolling_summary']
    state['turn_count'] = record['turn_count']
    state['recent_turns'] = record['recent_turns']
    return state


def query_expand(state):
    state['query_variants'] = generate_query_variants(state['question'], state.get('session_summary', ''), n=4)
    return state


def retrieve_hybrid(state):
    runtime = state['runtime']
    dense_hits: list[dict] = []
    sparse_hits: list[dict] = []
    for q in state['query_variants']:
        if runtime.dense_retrieve:
            dense_hits.extend(runtime.dense_retrieve(q, settings.top_k_dense))
        if runtime.sparse_retrieve:
            sparse_hits.extend(runtime.sparse_retrieve(q, settings.top_k_sparse))

    # dedupe by chunk_id preserve best score
    def dedupe(hits):
        m = {}
        for h in hits:
            cid = h['chunk_id']
            if cid not in m or h.get('score', 0.0) > m[cid].get('score', 0.0):
                m[cid] = h
        return list(m.values())

    state['dense_hits'] = dedupe(dense_hits)
    state['sparse_hits'] = dedupe(sparse_hits)
    state['fused_hits'] = reciprocal_rank_fusion(state['dense_hits'], state['sparse_hits'], top_k=settings.top_k_fused)
    return state


def rerank_cross_encoder(state):
    runtime = state['runtime']
    state['reranked_hits'] = runtime.reranker.rerank(
        query=state['question'],
        candidates=state.get('fused_hits', []),
        top_k=settings.top_k_reranked,
    )
    return state


def compose_grounded_answer(state):
    hits = state.get('reranked_hits', [])
    if not hits:
        state['draft_answer'] = REJECTION_TEXT
        return state

    bullets = []
    for h in hits[:3]:
        bullets.append(f"- {h['text'][:220].strip()} [{h['doc_name']} p.{h['page_num']}]")

    state['draft_answer'] = 'Based on retrieved evidence:\n' + '\n'.join(bullets)
    return state


def extract_claims_node(state):
    if state.get('draft_answer') == REJECTION_TEXT:
        state['claims'] = []
    else:
        state['claims'] = extract_atomic_claims(state['draft_answer'])
    return state


def verify_claims_against_evidence(state):
    state['verification'] = verify_claims(state.get('claims', []), state.get('reranked_hits', []))
    return state


def enforce_grounding_policy(state):
    decision = enforce_grounding(state.get('verification', {}), min_supported_ratio=1.0 if settings.strict_grounding else 0.6)
    if decision['status'] == 'reject':
        state['final_answer'] = REJECTION_TEXT
        state['citations'] = []
        state['status'] = 'reject'
    else:
        state['final_answer'] = state.get('draft_answer', REJECTION_TEXT)
        state['citations'] = decision['citations']
        state['status'] = 'accept'
    return state


def session_memory_update(state):
    runtime = state['runtime']
    rec = runtime.store.get(state['session_id'])
    turns = rec['recent_turns'] + [{'question': state['question'], 'answer': state['final_answer']}]
    turns = turns[-settings.recent_turn_window :]

    turn_count = rec['turn_count'] + 1
    summary = rec['rolling_summary']
    if turn_count % settings.summarize_every_n == 0:
        from app.memory.summarize import summarize_turns

        summary = summarize_turns(summary, turns)

    runtime.store.update(state['session_id'], summary, turn_count, turns)
    return state


def write_excel_row(state):
    return state


def audit_log(state):
    runtime = state['runtime']
    state['audit_trace_id'] = runtime.audit.write(
        {
            'session_id': state['session_id'],
            'row_idx': state['row_idx'],
            'question': state['question'],
            'query_variants': state.get('query_variants', []),
            'dense_hits': state.get('dense_hits', []),
            'sparse_hits': state.get('sparse_hits', []),
            'fused_hits': state.get('fused_hits', []),
            'reranked_hits': state.get('reranked_hits', []),
            'verification': state.get('verification', {}),
            'final_answer': state.get('final_answer', ''),
            'citations': state.get('citations', []),
            'status': state.get('status', 'error'),
        }
    )
    return state
