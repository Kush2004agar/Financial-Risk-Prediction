from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file='.env', extra='ignore')

    # App
    app_name: str = 'Enterprise Batch RAG'
    strict_grounding: bool = True

    # LLM providers (optional wiring)
    llm_model: str = 'gpt-4.1-mini'
    embedding_model: str = 'text-embedding-3-large'

    # OneDrive / Graph
    ms_tenant_id: str = ''
    ms_client_id: str = ''
    ms_client_secret: str = ''
    onedrive_drive_id: str = ''
    onedrive_folder_path: str = '/Shared/RiskPDFs'

    # Pinecone
    pinecone_api_key: str = ''
    pinecone_index: str = 'risk-docs'
    pinecone_namespace: str = 'prod'

    # Elasticsearch
    es_url: str = 'http://localhost:9200'
    es_username: str = ''
    es_password: str = ''
    es_index: str = 'risk_docs_bm25'

    # Retrieval
    top_k_dense: int = 25
    top_k_sparse: int = 25
    top_k_fused: int = 20
    top_k_reranked: int = 8

    # Batch / memory
    max_session_questions: int = 200
    summarize_every_n: int = 10
    recent_turn_window: int = 12

    cache_dir: str = '.cache/embeddings'
    audit_dir: str = 'audit'
    session_db_path: str = '.cache/session_memory.sqlite'


settings = Settings()
