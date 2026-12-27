"""Acesso ao banco vetorial (ChromaDB persistente em disco)."""

from __future__ import annotations

import re
from pathlib import Path

import chromadb


def collection_name_for(base: str, embedding_model: str) -> str:
    """Uma coleção por modelo de embedding, para que trocar de modelo não misture
    vetores de dimensões/espaços diferentes."""
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", embedding_model.split("/")[-1]).strip("-").lower()
    return f"{base}__{slug}"[:63]


def get_collection(chroma_dir: Path, name: str, *, reset: bool = False):
    client = chromadb.PersistentClient(path=str(chroma_dir))
    if reset:
        try:
            client.delete_collection(name)
        except Exception:  # coleção ainda não existe
            pass
    # Distância de cosseno: os vetores são normalizados, então score = 1 - distância.
    return client.get_or_create_collection(name=name, metadata={"hnsw:space": "cosine"})
