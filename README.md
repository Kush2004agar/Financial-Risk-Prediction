# Financial Risk Prediction - Batch Session-Aware RAG Program

This repository now contains a runnable Python program for batch-mode, session-aware RAG with strict grounding behavior.

## Quickstart

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. (Optional) Create `.env` for OneDrive ingestion credentials.
3. Build local corpus from OneDrive PDFs:
   ```bash
   python scripts/run_ingest.py
   ```
4. Run batch processing:
   ```bash
   python scripts/run_batch.py --input questions.xlsx --output answers.xlsx --session-id session-001
   ```
5. Or run API:
   ```bash
   uvicorn app.main:app --reload
   ```

## Output policy

Each answer is either citation-grounded (`doc_name` + `page_num`) or exactly:

`INSUFFICIENT EVIDENCE IN DOCUMENTS.`
