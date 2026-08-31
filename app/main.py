from __future__ import annotations

from fastapi import FastAPI
from pydantic import BaseModel

from app.batch.processor import process_excel
from app.config import settings
from app.graph.flow import build_graph
from app.local_backend import LocalCorpusBackend
from app.runtime import Runtime

app = FastAPI(title=settings.app_name)
graph = build_graph()
runtime = Runtime()
backend = LocalCorpusBackend()
runtime.dense_retrieve = backend.dense_retrieve
runtime.sparse_retrieve = backend.sparse_retrieve


class BatchRequest(BaseModel):
    input_xlsx: str
    output_xlsx: str
    session_id: str


@app.get('/health')
def health():
    return {'status': 'ok'}


@app.post('/batch/run')
def run_batch(req: BatchRequest):
    return process_excel(graph, runtime, req.input_xlsx, req.output_xlsx, req.session_id)
