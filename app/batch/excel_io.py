from __future__ import annotations

import pandas as pd


def read_questions(path: str) -> pd.DataFrame:
    df = pd.read_excel(path)
    if 'question' not in df.columns:
        raise ValueError("Input Excel must contain a 'question' column")
    return df


def write_answers(df: pd.DataFrame, output_path: str) -> None:
    df.to_excel(output_path, index=False)
