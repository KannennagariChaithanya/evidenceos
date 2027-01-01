import os
from dataclasses import dataclass

@dataclass
class Settings:
    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./evidenceos.db")
    api_keys: str = os.getenv("EVIDENCEOS_API_KEYS", "dev-admin-key:admin,dev-reader-key:reader")
    max_upload_mb: int = int(os.getenv("MAX_UPLOAD_MB", "20"))
    rate_limit_per_minute: int = int(os.getenv("RATE_LIMIT_PER_MINUTE", "120"))
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    openai_base_url: str = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    qdrant_url: str = os.getenv("QDRANT_URL", "")
    neo4j_uri: str = os.getenv("NEO4J_URI", "")
    embedding_model: str = os.getenv("EMBEDDING_MODEL", "")  # e.g. all-MiniLM-L6-v2 if sentence-transformers installed

    def key_roles(self) -> dict:
        out = {}
        for part in self.api_keys.split(","):
            if ":" in part:
                k, r = part.rsplit(":", 1)
                out[k.strip()] = r.strip()
        return out

settings = Settings()
