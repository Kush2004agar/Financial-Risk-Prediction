import hashlib
import json
from pathlib import Path
from typing import Optional


class EmbeddingCache:
    def __init__(self, cache_dir: str):
        self.root = Path(cache_dir)
        self.root.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _key(model: str, text: str) -> str:
        return hashlib.sha256(f'{model}::{text}'.encode('utf-8')).hexdigest()

    def get(self, model: str, text: str) -> Optional[list[float]]:
        path = self.root / f'{self._key(model, text)}.json'
        if not path.exists():
            return None
        return json.loads(path.read_text())

    def set(self, model: str, text: str, vector: list[float]) -> None:
        path = self.root / f'{self._key(model, text)}.json'
        path.write_text(json.dumps(vector))
