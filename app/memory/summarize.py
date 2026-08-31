from __future__ import annotations


def summarize_turns(prior_summary: str, turns: list[dict], max_chars: int = 2000) -> str:
    snippets = []
    for t in turns[-12:]:
        q = str(t.get('question', ''))[:180]
        a = str(t.get('answer', ''))[:220]
        snippets.append(f'Q:{q} | A:{a}')
    merged = (prior_summary + '\n' + '\n'.join(snippets)).strip()
    if len(merged) <= max_chars:
        return merged
    return merged[-max_chars:]
