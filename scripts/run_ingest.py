from __future__ import annotations

import json
from pathlib import Path

from app.config import settings
from app.ingest.chunking import parse_pdf_to_chunks
from app.ingest.onedrive_client import OneDriveClient


def main():
    out_path = Path('data/corpus.jsonl')
    out_path.parent.mkdir(parents=True, exist_ok=True)

    client = OneDriveClient(
        settings.ms_tenant_id,
        settings.ms_client_id,
        settings.ms_client_secret,
        settings.onedrive_drive_id,
    )

    items = client.list_pdfs(settings.onedrive_folder_path)
    with out_path.open('w') as f:
        for item in items:
            doc_name = item['name']
            pdf_bytes = client.download_file(item['id'])
            chunks = parse_pdf_to_chunks(pdf_bytes, doc_name)
            for ch in chunks:
                f.write(
                    json.dumps(
                        {
                            'chunk_id': ch.chunk_id,
                            'text': ch.text,
                            'doc_name': ch.doc_name,
                            'page_num': ch.page_num,
                        }
                    )
                    + '\n'
                )
            print(f'Indexed {doc_name} with {len(chunks)} chunks')


if __name__ == '__main__':
    main()
