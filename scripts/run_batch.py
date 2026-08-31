from __future__ import annotations

import argparse

from app.batch.processor import process_excel
from app.graph.flow import build_graph
from app.local_backend import LocalCorpusBackend
from app.runtime import Runtime


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--input', required=True)
    ap.add_argument('--output', required=True)
    ap.add_argument('--session-id', required=True)
    args = ap.parse_args()

    graph = build_graph()
    runtime = Runtime()
    backend = LocalCorpusBackend()
    runtime.dense_retrieve = backend.dense_retrieve
    runtime.sparse_retrieve = backend.sparse_retrieve

    metrics = process_excel(graph, runtime, args.input, args.output, args.session_id)
    print(metrics)


if __name__ == '__main__':
    main()
