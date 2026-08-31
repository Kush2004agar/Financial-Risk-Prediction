# Enterprise Batch-Mode, Session-Aware RAG Guide

This guide provides a production-oriented implementation blueprint for a **batch-mode, session-aware RAG system** using:
- **LangGraph** orchestration
- **LlamaIndex** indexing abstractions
- **Pinecone** vector retrieval
- **Elasticsearch** BM25 retrieval
- **FastAPI** service runtime

It is designed for:
1. Ingesting ~100 PDFs from Microsoft OneDrive.
2. Building hybrid retrieval (dense + BM25).
3. Sequentially processing Excel questions.
4. Maintaining rolling memory across up to 200 related questions.
5. Writing citation-grounded answers back to Excel.

---

## 1) Architecture (Reliability + Auditability First)

## 1.1 Data plane
- **Source**: OneDrive folder with PDFs.
- **Ingestion**: Pull files via Microsoft Graph API.
- **Parsing/chunking**: Extract page-aware text and metadata.
- **Indexes**:
  - Dense embeddings → Pinecone.
  - Sparse BM25 docs → Elasticsearch.
- **Question source**: Excel file rows processed sequentially.
- **Output sink**: Excel columns for answer, citations, status, confidence, audit trace id.

## 1.2 Control plane (LangGraph)
Graph nodes:
1. `load_question_row`
2. `session_memory_load`
3. `query_expand`
4. `retrieve_hybrid`
5. `rerank_cross_encoder`
6. `extract_claims`
7. `verify_claims_against_evidence`
8. `compose_grounded_answer`
9. `enforce_grounding_policy`
10. `session_memory_update`
11. `write_excel_row`
12. `audit_log`

Strict policy: if grounding checks fail, output exactly:

`INSUFFICIENT EVIDENCE IN DOCUMENTS.`

---

## 2) Recommended Project Structure

```text
rag_enterprise/
  app/
    main.py
    config.py
    logging.py
    models.py
    graph/
      state.py
      nodes.py
      flow.py
    ingest/
      onedrive_client.py
      pdf_ingest.py
      chunking.py
      embedding_cache.py
      index_dense_pinecone.py
      index_sparse_es.py
    retrieval/
      hybrid.py
      expand.py
      rerank.py
    grounding/
      claims.py
      verify.py
      policy.py
    memory/
      session_store.py
      summarize.py
    batch/
      excel_io.py
      processor.py
    audit/
      trace.py
  scripts/
    run_ingest.py
    run_batch.py
  requirements.txt
```

---

## 3) Configuration Skeleton

```python
# app/config.py
from pydantic import BaseSettings, Field

class Settings(BaseSettings):
    # Microsoft Graph
    ms_tenant_id: str
    ms_client_id: str
    ms_client_secret: str
    onedrive_site_id: str
    onedrive_drive_id: str
    onedrive_folder_path: str = "/Shared/RiskPDFs"

    # Embeddings / LLM
    embedding_model: str = "text-embedding-3-large"
    llm_model: str = "gpt-4.1"
    cross_encoder_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"

    # Pinecone
    pinecone_api_key: str
    pinecone_index: str = "risk-docs"
    pinecone_namespace: str = "prod"

    # Elasticsearch
    es_url: str
    es_username: str
    es_password: str
    es_index: str = "risk_docs_bm25"

    # Batch
    max_session_questions: int = 200
    top_k_dense: int = 25
    top_k_sparse: int = 25
    top_k_fused: int = 20
    top_k_reranked: int = 8

    # Paths
    cache_dir: str = "./.cache"
    audit_dir: str = "./audit"

    class Config:
        env_file = ".env"

settings = Settings()
```

---

## 4) OneDrive PDF Ingestion (Microsoft Graph)

```python
# app/ingest/onedrive_client.py
import requests
from typing import List, Dict

class OneDriveClient:
    def __init__(self, tenant_id: str, client_id: str, client_secret: str, drive_id: str):
        self.tenant_id = tenant_id
        self.client_id = client_id
        self.client_secret = client_secret
        self.drive_id = drive_id
        self._token = None

    def _get_token(self) -> str:
        if self._token:
            return self._token
        url = f"https://login.microsoftonline.com/{self.tenant_id}/oauth2/v2.0/token"
        data = {
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "grant_type": "client_credentials",
            "scope": "https://graph.microsoft.com/.default",
        }
        r = requests.post(url, data=data, timeout=30)
        r.raise_for_status()
        self._token = r.json()["access_token"]
        return self._token

    def list_pdfs(self, folder_path: str) -> List[Dict]:
        token = self._get_token()
        url = (
            f"https://graph.microsoft.com/v1.0/drives/{self.drive_id}"
            f"/root:{folder_path}:/children"
        )
        headers = {"Authorization": f"Bearer {token}"}
        r = requests.get(url, headers=headers, timeout=30)
        r.raise_for_status()
        items = r.json().get("value", [])
        return [x for x in items if x.get("name", "").lower().endswith(".pdf")]

    def download_file(self, item_id: str) -> bytes:
        token = self._get_token()
        url = f"https://graph.microsoft.com/v1.0/drives/{self.drive_id}/items/{item_id}/content"
        headers = {"Authorization": f"Bearer {token}"}
        r = requests.get(url, headers=headers, timeout=60)
        r.raise_for_status()
        return r.content
```

---

## 5) PDF Parsing + Chunking with Citation Metadata

```python
# app/ingest/chunking.py
from dataclasses import dataclass
from typing import List
from pypdf import PdfReader

@dataclass
class ChunkRecord:
    chunk_id: str
    text: str
    doc_name: str
    page_num: int
    start_char: int
    end_char: int


def parse_pdf_to_chunks(pdf_bytes: bytes, doc_name: str, chunk_size: int = 1200, overlap: int = 150) -> List[ChunkRecord]:
    reader = PdfReader(io.BytesIO(pdf_bytes))
    out: List[ChunkRecord] = []
    for page_idx, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        if not text:
            continue
        i = 0
        while i < len(text):
            j = min(len(text), i + chunk_size)
            chunk = text[i:j]
            chunk_id = f"{doc_name}::p{page_idx}::{i}-{j}"
            out.append(ChunkRecord(
                chunk_id=chunk_id,
                text=chunk,
                doc_name=doc_name,
                page_num=page_idx,
                start_char=i,
                end_char=j,
            ))
            if j == len(text):
                break
            i = max(0, j - overlap)
    return out
```

> Note: `import io` is required.

---

## 6) Embedding Cache (Deterministic + Reproducible)

```python
# app/ingest/embedding_cache.py
import hashlib
import json
from pathlib import Path
from typing import List, Optional

class EmbeddingCache:
    def __init__(self, cache_dir: str):
        self.root = Path(cache_dir)
        self.root.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _key(model: str, text: str) -> str:
        payload = f"{model}::{text}".encode("utf-8")
        return hashlib.sha256(payload).hexdigest()

    def get(self, model: str, text: str) -> Optional[List[float]]:
        key = self._key(model, text)
        fp = self.root / f"{key}.json"
        if not fp.exists():
            return None
        return json.loads(fp.read_text())

    def set(self, model: str, text: str, vector: List[float]) -> None:
        key = self._key(model, text)
        fp = self.root / f"{key}.json"
        fp.write_text(json.dumps(vector))
```

Use cache in ingestion and query-time expansion embeddings to reduce cost and increase determinism.

---

## 7) Indexing: Pinecone (Dense) + Elasticsearch (BM25)

```python
# app/ingest/index_dense_pinecone.py
from pinecone import Pinecone

def upsert_dense(pc_api_key: str, index_name: str, namespace: str, records: list[dict]):
    pc = Pinecone(api_key=pc_api_key)
    idx = pc.Index(index_name)
    vectors = []
    for r in records:
        vectors.append({
            "id": r["chunk_id"],
            "values": r["embedding"],
            "metadata": {
                "text": r["text"],
                "doc_name": r["doc_name"],
                "page_num": r["page_num"],
            },
        })
    idx.upsert(vectors=vectors, namespace=namespace)
```

```python
# app/ingest/index_sparse_es.py
from elasticsearch import Elasticsearch

def ensure_index(es: Elasticsearch, index_name: str):
    if es.indices.exists(index=index_name):
        return
    es.indices.create(
        index=index_name,
        mappings={
            "properties": {
                "chunk_id": {"type": "keyword"},
                "text": {"type": "text"},
                "doc_name": {"type": "keyword"},
                "page_num": {"type": "integer"},
            }
        },
    )


def bulk_index(es: Elasticsearch, index_name: str, records: list[dict]):
    ops = []
    for r in records:
        ops.extend([
            {"index": {"_index": index_name, "_id": r["chunk_id"]}},
            {
                "chunk_id": r["chunk_id"],
                "text": r["text"],
                "doc_name": r["doc_name"],
                "page_num": r["page_num"],
            },
        ])
    es.bulk(operations=ops, refresh=True)
```

---

## 8) Hybrid Retrieval + Fusion

```python
# app/retrieval/hybrid.py
from collections import defaultdict

def reciprocal_rank_fusion(dense_hits, sparse_hits, k=60):
    # dense_hits/sparse_hits: list[dict] with keys: chunk_id, rank, score, metadata
    fused = defaultdict(float)
    meta = {}
    for rank, hit in enumerate(dense_hits, start=1):
        cid = hit["chunk_id"]
        fused[cid] += 1.0 / (k + rank)
        meta[cid] = hit
    for rank, hit in enumerate(sparse_hits, start=1):
        cid = hit["chunk_id"]
        fused[cid] += 1.0 / (k + rank)
        meta[cid] = hit

    ranked = sorted(fused.items(), key=lambda x: x[1], reverse=True)
    return [{**meta[cid], "fused_score": score} for cid, score in ranked]
```

Guidelines:
- Use larger initial recall (`top_k_dense=25`, `top_k_sparse=25`).
- Re-rank top ~20 fused with cross-encoder.

---

## 9) Multi-Query Expansion

```python
# app/retrieval/expand.py
from typing import List

def generate_query_variants(llm, question: str, session_summary: str, n: int = 4) -> List[str]:
    prompt = f"""
Generate {n} semantically diverse retrieval queries.
- Preserve original meaning.
- Include likely synonyms and domain-specific terminology.
- Keep each query <= 20 words.
Question: {question}
Session context: {session_summary}
Return one query per line.
"""
    raw = llm.complete(prompt)
    variants = [q.strip("- ") for q in raw.text.splitlines() if q.strip()]
    variants = [question] + variants
    return variants[: n + 1]
```

Retrieve for each variant, union results by `chunk_id`, then apply fusion.

---

## 10) Cross-Encoder Re-ranking

```python
# app/retrieval/rerank.py
from sentence_transformers import CrossEncoder

class CrossEncoderReranker:
    def __init__(self, model_name: str):
        self.model = CrossEncoder(model_name)

    def rerank(self, query: str, candidates: list[dict], top_k: int = 8) -> list[dict]:
        pairs = [(query, c["text"]) for c in candidates]
        scores = self.model.predict(pairs)
        for c, s in zip(candidates, scores):
            c["rerank_score"] = float(s)
        candidates.sort(key=lambda x: x["rerank_score"], reverse=True)
        return candidates[:top_k]
```

---

## 11) Claim Extraction + Evidence Verification Loop

```python
# app/grounding/claims.py
from typing import List

def extract_atomic_claims(llm, draft_answer: str) -> List[str]:
    prompt = f"""
Extract atomic factual claims from this answer.
Return JSON array of strings.
Answer:\n{draft_answer}
"""
    return llm.complete_json(prompt)
```

```python
# app/grounding/verify.py
from typing import Dict, List

def verify_claims(llm, claims: List[str], evidence_chunks: List[dict]) -> Dict:
    evidence_text = "\n\n".join(
        [f"[{c['doc_name']} p.{c['page_num']}] {c['text']}" for c in evidence_chunks]
    )
    prompt = f"""
Given claims and evidence, classify each claim as SUPPORTED, PARTIAL, or UNSUPPORTED.
If SUPPORTED/PARTIAL, include citations as [doc_name, page_num].
Return strict JSON:
{{"results": [{{"claim": "...", "label": "...", "citations": [["doc", 3]]}}]}}
Claims: {claims}
Evidence:\n{evidence_text}
"""
    return llm.complete_json(prompt)
```

Loop policy:
1. Generate draft answer from top reranked chunks.
2. Extract claims.
3. Verify claims against retrieved evidence.
4. If any critical claim is `UNSUPPORTED`, either:
   - run one targeted retrieval retry, then re-verify, or
   - fail closed with `INSUFFICIENT EVIDENCE IN DOCUMENTS.`

---

## 12) Strict Grounding Enforcement

```python
# app/grounding/policy.py
REJECTION_TEXT = "INSUFFICIENT EVIDENCE IN DOCUMENTS."

def enforce_grounding(verification: dict, min_supported_ratio: float = 1.0):
    results = verification.get("results", [])
    if not results:
        return {"status": "reject", "answer": REJECTION_TEXT, "citations": []}

    supported = sum(1 for r in results if r.get("label") == "SUPPORTED")
    ratio = supported / max(1, len(results))
    all_have_citations = all(r.get("citations") for r in results if r.get("label") in {"SUPPORTED", "PARTIAL"})

    if ratio < min_supported_ratio or not all_have_citations:
        return {"status": "reject", "answer": REJECTION_TEXT, "citations": []}

    return {"status": "accept"}
```

Enterprise default: `min_supported_ratio=1.0` for strict mode.

---

## 13) Session Memory (Rolling up to 200 Questions)

### Strategy
- Store only compact, auditable memory, not raw full transcripts.
- Keep:
  1. `recent_turns` (last N=12 full Q/A records)
  2. `rolling_summary` (high-level distilled context)
  3. `entity_facts` (key-value stable facts with citation refs)

```python
# app/memory/summarize.py

def update_session_summary(llm, prior_summary: str, new_turns: list[dict], max_tokens: int = 800) -> str:
    prompt = f"""
Update rolling summary for retrieval context.
Preserve stable entities, definitions, assumptions, and unresolved items.
Avoid speculative content.
Prior summary:\n{prior_summary}
New turns:\n{new_turns}
Return concise summary <= {max_tokens} tokens.
"""
    return llm.complete(prompt).text.strip()
```

Compression policy:
- Every 10 questions: refresh summary.
- At 200 questions: archive session and start new session id (link parent session id).

---

## 14) LangGraph State + Flow

```python
# app/graph/state.py
from typing import TypedDict, List, Dict, Any

class RAGState(TypedDict, total=False):
    session_id: str
    row_idx: int
    question: str
    session_summary: str
    query_variants: List[str]
    dense_hits: List[Dict[str, Any]]
    sparse_hits: List[Dict[str, Any]]
    fused_hits: List[Dict[str, Any]]
    reranked_hits: List[Dict[str, Any]]
    draft_answer: str
    claims: List[str]
    verification: Dict[str, Any]
    final_answer: str
    citations: List[Dict[str, Any]]
    status: str
    audit_trace_id: str
```

```python
# app/graph/flow.py
from langgraph.graph import StateGraph, END
from app.graph.state import RAGState
from app.graph import nodes


def build_graph():
    g = StateGraph(RAGState)
    g.add_node("load_question_row", nodes.load_question_row)
    g.add_node("session_memory_load", nodes.session_memory_load)
    g.add_node("query_expand", nodes.query_expand)
    g.add_node("retrieve_hybrid", nodes.retrieve_hybrid)
    g.add_node("rerank_cross_encoder", nodes.rerank_cross_encoder)
    g.add_node("extract_claims", nodes.extract_claims)
    g.add_node("verify_claims_against_evidence", nodes.verify_claims_against_evidence)
    g.add_node("compose_grounded_answer", nodes.compose_grounded_answer)
    g.add_node("enforce_grounding_policy", nodes.enforce_grounding_policy)
    g.add_node("session_memory_update", nodes.session_memory_update)
    g.add_node("write_excel_row", nodes.write_excel_row)
    g.add_node("audit_log", nodes.audit_log)

    g.set_entry_point("load_question_row")
    g.add_edge("load_question_row", "session_memory_load")
    g.add_edge("session_memory_load", "query_expand")
    g.add_edge("query_expand", "retrieve_hybrid")
    g.add_edge("retrieve_hybrid", "rerank_cross_encoder")
    g.add_edge("rerank_cross_encoder", "compose_grounded_answer")
    g.add_edge("compose_grounded_answer", "extract_claims")
    g.add_edge("extract_claims", "verify_claims_against_evidence")
    g.add_edge("verify_claims_against_evidence", "enforce_grounding_policy")

    def route_after_policy(state: RAGState):
        return "session_memory_update" if state.get("status") in {"accept", "reject"} else "audit_log"

    g.add_conditional_edges("enforce_grounding_policy", route_after_policy)
    g.add_edge("session_memory_update", "write_excel_row")
    g.add_edge("write_excel_row", "audit_log")
    g.add_edge("audit_log", END)

    return g.compile()
```

---

## 15) Excel Batch Processor (Sequential)

```python
# app/batch/processor.py
import pandas as pd


def process_excel(graph, input_xlsx: str, output_xlsx: str, session_id: str):
    df = pd.read_excel(input_xlsx)
    # Required input column: question
    for i, row in df.iterrows():
        state = {
            "session_id": session_id,
            "row_idx": int(i),
            "question": str(row["question"]),
        }
        result = graph.invoke(state)
        df.loc[i, "answer"] = result.get("final_answer", "")
        df.loc[i, "citations"] = str(result.get("citations", []))
        df.loc[i, "status"] = result.get("status", "error")
        df.loc[i, "audit_trace_id"] = result.get("audit_trace_id", "")

    df.to_excel(output_xlsx, index=False)
```

Recommended extra columns:
- `grounding_pass` (bool)
- `supported_claim_ratio`
- `latency_ms`
- `retrieved_chunk_ids`

---

## 16) FastAPI Service Skeleton

```python
# app/main.py
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="Enterprise Batch RAG")

class BatchRequest(BaseModel):
    input_xlsx: str
    output_xlsx: str
    session_id: str

@app.post("/batch/run")
def run_batch(req: BatchRequest):
    # load graph + dependencies
    # process excel sequentially
    # return summary metrics
    return {"status": "ok", "output": req.output_xlsx}
```

---

## 17) Ingestion Runner Script

```python
# scripts/run_ingest.py
from app.config import settings
from app.ingest.onedrive_client import OneDriveClient
from app.ingest.chunking import parse_pdf_to_chunks


def main():
    client = OneDriveClient(
        settings.ms_tenant_id,
        settings.ms_client_id,
        settings.ms_client_secret,
        settings.onedrive_drive_id,
    )
    items = client.list_pdfs(settings.onedrive_folder_path)

    for item in items:
        doc_name = item["name"]
        pdf_bytes = client.download_file(item["id"])
        chunks = parse_pdf_to_chunks(pdf_bytes, doc_name)
        # embed with cache
        # upsert pinecone + elastic
        print(f"Indexed {doc_name} with {len(chunks)} chunks")

if __name__ == "__main__":
    main()
```

---

## 18) Prompting Rules for Minimal Hallucination Risk

Use system prompt constraints in answer generation node:
1. Only use provided evidence snippets.
2. Every factual sentence must map to citation(s).
3. If evidence missing/ambiguous, output `INSUFFICIENT EVIDENCE IN DOCUMENTS.`
4. Never cite a doc/page not present in retrieved context.
5. Prefer extractive style over abstractive paraphrasing for numeric/legal content.

---

## 19) Auditability Checklist

- Persist per-row trace:
  - input question
  - expanded queries
  - retrieved chunk ids + scores (dense/sparse/fused/rerank)
  - draft answer
  - extracted claims
  - verification JSON
  - final answer + citations
  - model/version and prompt hash
- Store immutable run manifest (code commit SHA + config snapshot).
- Enable deterministic retries with fixed seeds where model/provider supports it.

---

## 20) Production Hardening Recommendations

- **Idempotent ingestion**: chunk IDs stable by `doc_name/page/range`.
- **Change detection**: hash PDFs, re-index only changed docs.
- **Timeouts + retry budgets** on all external calls.
- **Circuit breaker** for provider outages.
- **PII controls**: redact logs where required.
- **Canary runs** on small Excel slices before full 200-question jobs.
- **Evaluation set** with known answers and citation expectations.

---

## 21) Minimal End-to-End Node Function Skeleton

```python
# app/graph/nodes.py
from app.grounding.policy import enforce_grounding, REJECTION_TEXT


def load_question_row(state):
    return state


def session_memory_load(state):
    # fetch from session store
    state["session_summary"] = "..."
    return state


def query_expand(state):
    state["query_variants"] = [state["question"]]  # + variants
    return state


def retrieve_hybrid(state):
    # dense + sparse + fusion
    state["fused_hits"] = []
    return state


def rerank_cross_encoder(state):
    state["reranked_hits"] = state.get("fused_hits", [])[:8]
    return state


def compose_grounded_answer(state):
    if not state.get("reranked_hits"):
        state["draft_answer"] = REJECTION_TEXT
    else:
        state["draft_answer"] = "Grounded draft..."
    return state


def extract_claims(state):
    state["claims"] = [] if state.get("draft_answer") == REJECTION_TEXT else ["..."]
    return state


def verify_claims_against_evidence(state):
    state["verification"] = {"results": []}
    return state


def enforce_grounding_policy(state):
    decision = enforce_grounding(state.get("verification", {}), min_supported_ratio=1.0)
    if decision["status"] == "reject":
        state["final_answer"] = REJECTION_TEXT
        state["citations"] = []
        state["status"] = "reject"
    else:
        state["final_answer"] = state.get("draft_answer", REJECTION_TEXT)
        state["citations"] = [{"doc_name": "...", "page_num": 1}]
        state["status"] = "accept"
    return state


def session_memory_update(state):
    # update rolling summary + recent turns
    return state


def write_excel_row(state):
    return state


def audit_log(state):
    return state
```

---

## 22) Deployment Steps (Pragmatic Sequence)

1. Stand up managed Pinecone + Elasticsearch clusters.
2. Configure OneDrive app registration + least-privilege Graph scopes.
3. Implement ingestion and run initial indexing.
4. Validate retrieval quality with 20 representative test questions.
5. Add reranker + claim verification and measure rejection rate.
6. Integrate LangGraph orchestration and Excel processor.
7. Add audit tracing and failure dashboards.
8. Run staged batch jobs (10 → 50 → 200 rows).
9. Lock prompts/config versions and publish SOP for operations.

---

## 23) Definition of Done

- Every answer row either:
  - grounded answer with citations `[doc_name, page_num]`, or
  - exact fallback: `INSUFFICIENT EVIDENCE IN DOCUMENTS.`
- Reproducible audit trace exists for each row.
- Session memory remains bounded and summarized.
- Batch of 200 related questions completes sequentially with retry safety.
