from __future__ import annotations

from dataclasses import dataclass, field

from app.audit.trace import AuditLogger
from app.config import settings
from app.memory.session_store import SessionStore
from app.retrieval.rerank import CrossEncoderReranker


@dataclass
class Runtime:
    store: SessionStore = field(default_factory=lambda: SessionStore(settings.session_db_path))
    audit: AuditLogger = field(default_factory=lambda: AuditLogger(settings.audit_dir))
    reranker: CrossEncoderReranker = field(default_factory=lambda: CrossEncoderReranker())

    # Plug in your actual backends
    dense_retrieve: callable | None = None
    sparse_retrieve: callable | None = None
