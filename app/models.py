from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


REJECTION_TEXT = 'INSUFFICIENT EVIDENCE IN DOCUMENTS.'


@dataclass
class ChunkRecord:
    chunk_id: str
    text: str
    doc_name: str
    page_num: int
    start_char: int
    end_char: int


@dataclass
class RetrievalHit:
    chunk_id: str
    text: str
    doc_name: str
    page_num: int
    score: float = 0.0
    fused_score: float = 0.0
    rerank_score: float = 0.0
    source: str = ''
    extra: dict[str, Any] = field(default_factory=dict)
