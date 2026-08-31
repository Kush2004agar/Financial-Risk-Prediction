from __future__ import annotations


class CrossEncoderReranker:
    def __init__(self, model_name: str = 'cross-encoder/ms-marco-MiniLM-L-6-v2'):
        self.model_name = model_name
        self._model = None

    def _load(self):
        if self._model is not None:
            return self._model
        try:
            from sentence_transformers import CrossEncoder

            self._model = CrossEncoder(self.model_name)
        except Exception:
            self._model = False
        return self._model

    @staticmethod
    def _fallback_score(query: str, text: str) -> float:
        q_terms = set(query.lower().split())
        t_terms = set(text.lower().split())
        if not q_terms:
            return 0.0
        return len(q_terms & t_terms) / len(q_terms)

    def rerank(self, query: str, candidates: list[dict], top_k: int = 8) -> list[dict]:
        model = self._load()
        if model:
            pairs = [(query, c.get('text', '')) for c in candidates]
            scores = model.predict(pairs)
            for c, s in zip(candidates, scores):
                c['rerank_score'] = float(s)
        else:
            for c in candidates:
                c['rerank_score'] = self._fallback_score(query, c.get('text', ''))
        candidates.sort(key=lambda x: x['rerank_score'], reverse=True)
        return candidates[:top_k]
