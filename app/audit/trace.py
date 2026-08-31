from __future__ import annotations

import json
import uuid
from pathlib import Path


class AuditLogger:
    def __init__(self, audit_dir: str):
        self.root = Path(audit_dir)
        self.root.mkdir(parents=True, exist_ok=True)

    def write(self, payload: dict) -> str:
        trace_id = payload.get('audit_trace_id') or str(uuid.uuid4())
        payload['audit_trace_id'] = trace_id
        (self.root / f'{trace_id}.json').write_text(json.dumps(payload, indent=2, default=str))
        return trace_id
