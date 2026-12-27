"""Configuração central lida de variáveis de ambiente (.env)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")


def _env(name: str, default: str) -> str:
    value = os.getenv(name)
    return value if value not in (None, "") else default


def _env_bool(name: str, default: bool) -> bool:
    return _env(name, str(default)).strip().lower() in {"1", "true", "yes", "sim", "on"}


@dataclass(frozen=True)
class Settings:
    # Dados e índice
    chunks_dir: Path = field(default_factory=lambda: PROJECT_ROOT / _env("CHUNKS_DIR", "chunks"))
    chroma_dir: Path = field(default_factory=lambda: PROJECT_ROOT / _env("CHROMA_DIR", ".chroma"))
    collection: str = field(default_factory=lambda: _env("CHROMA_COLLECTION", "politica_viagens"))

    # Credenciais (lidas do .env; nunca versionadas)
    cohere_api_key: str = field(default_factory=lambda: _env("COHERE_API_KEY", ""))

    # Embeddings
    embedding_model: str = field(
        default_factory=lambda: _env("EMBEDDING_MODEL", "embed-multilingual-v3.0")
    )

    # Recuperação
    top_k: int = field(default_factory=lambda: int(_env("TOP_K", "6")))

    # Reranking
    use_reranker: bool = field(default_factory=lambda: _env_bool("USE_RERANKER", True))
    reranker_model: str = field(
        default_factory=lambda: _env("RERANKER_MODEL", "rerank-v3.5")
    )
    rerank_top_n: int = field(default_factory=lambda: int(_env("RERANK_TOP_N", "4")))

    # Avaliação de relevância / reformulação / verificação
    max_rewrites: int = field(default_factory=lambda: int(_env("MAX_REWRITES", "1")))
    max_generation_retries: int = field(
        default_factory=lambda: int(_env("MAX_GENERATION_RETRIES", "1"))
    )
    verify_answer: bool = field(default_factory=lambda: _env_bool("VERIFY_ANSWER", True))

    # LLM
    llm_provider: str = field(default_factory=lambda: _env("LLM_PROVIDER", "cohere").lower())
    llm_model: str = field(default_factory=lambda: _env("LLM_MODEL", ""))
    llm_temperature: float = field(default_factory=lambda: float(_env("LLM_TEMPERATURE", "0")))

    # Logs
    log_level: str = field(default_factory=lambda: _env("LOG_LEVEL", "INFO"))


DEFAULT_LLM_MODELS = {
    "cohere": "command-a-03-2025",
    "anthropic": "claude-sonnet-5-5",
    "openai": "gpt-4o-mini",
    "ollama": "llama3.1:8b",
}


def get_settings() -> Settings:
    return Settings()
