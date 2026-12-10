import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")
    pubmed_email: str = os.getenv("PUBMED_EMAIL", "research-agent@example.edu")
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    embedding_model: str = os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001")
    chroma_persist_dir: str = os.getenv("CHROMA_PERSIST_DIR", "./chroma_pubmed_db")
    collection_name: str = os.getenv("COLLECTION_NAME", "pubmed_evidence_chunks")
    max_retry: int = int(os.getenv("MAX_RETRY", "2"))
    faithfulness_threshold: float = float(os.getenv("FAITHFULNESS_THRESHOLD", "0.70"))


settings = Settings()
