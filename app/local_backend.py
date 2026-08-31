from __future__ import annotations

import json
from pathlib import Path


class LocalCorpusBackend:
    def __init__(self, corpus_path: str = 'data/corpus.jsonl'):
        self.docs = []
        path = Path(corpus_path)
        if path.exists():
            for line in path.read_text().splitlines():
                if line.strip():
                    self.docs.append(json.loads(line))

    def _score(self, query: str, text: str) -> float:
        q = set(query.lower().split())
        t = set(text.lower().split())
        return (len(q & t) / len(q)) if q else 0.0

    def dense_retrieve(self, query: str, top_k: int):
        return self._retrieve(query, top_k, source='dense')

    def sparse_retrieve(self, query: str, top_k: int):
        return self._retrieve(query, top_k, source='sparse')

    def _retrieve(self, query: str, top_k: int, source: str):
        hits = []
        for d in self.docs:
            score = self._score(query, d.get('text', ''))
            if score <= 0:
                continue
            hits.append(
                {
                    'chunk_id': d['chunk_id'],
                    'text': d['text'],
                    'doc_name': d['doc_name'],
                    'page_num': d['page_num'],
                    'score': score,
                    'source': source,
                }
            )
        hits.sort(key=lambda x: x['score'], reverse=True)
        return hits[:top_k]
