from __future__ import annotations

import pandas as pd

from app.batch.excel_io import read_questions, write_answers


def process_excel(graph, runtime, input_xlsx: str, output_xlsx: str, session_id: str) -> dict:
    df = read_questions(input_xlsx)
    accepted = 0
    rejected = 0

    for i, row in df.iterrows():
        state = {
            'runtime': runtime,
            'session_id': session_id,
            'row_idx': int(i),
            'question': str(row['question']),
        }
        result = graph.invoke(state)
        df.loc[i, 'answer'] = result.get('final_answer', '')
        df.loc[i, 'citations'] = str(result.get('citations', []))
        df.loc[i, 'status'] = result.get('status', 'error')
        df.loc[i, 'audit_trace_id'] = result.get('audit_trace_id', '')

        if result.get('status') == 'accept':
            accepted += 1
        else:
            rejected += 1

    write_answers(df, output_xlsx)
    return {
        'rows': int(len(df)),
        'accepted': accepted,
        'rejected': rejected,
        'output_xlsx': output_xlsx,
    }
