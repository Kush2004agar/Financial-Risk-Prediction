from typing import Any, TypedDict


class RAGState(TypedDict, total=False):
    session_id: str
    row_idx: int
    question: str
    session_summary: str
    query_variants: list[str]
    dense_hits: list[dict[str, Any]]
    sparse_hits: list[dict[str, Any]]
    fused_hits: list[dict[str, Any]]
    reranked_hits: list[dict[str, Any]]
    draft_answer: str
    claims: list[str]
    verification: dict[str, Any]
    final_answer: str
    citations: list[dict[str, Any]]
    status: str
    audit_trace_id: str
