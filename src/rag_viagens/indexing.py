"""RF01: gera embeddings dos chunks e os armazena no ChromaDB.

Uso:
    python -m rag_viagens.indexing            # indexa com o modelo do .env
    python -m rag_viagens.indexing --model intfloat/multilingual-e5-small
"""

from __future__ import annotations

import argparse
import logging

from .config import get_settings
from .documents import load_chunks
from .embeddings import EmbeddingModel
from .vectorstore import collection_name_for, get_collection

logger = logging.getLogger(__name__)


def build_index(embedding_model: str | None = None, *, reset: bool = True) -> int:
    settings = get_settings()
    model_name = embedding_model or settings.embedding_model
    chunks = load_chunks(settings.chunks_dir)
    logger.info("%d chunks carregados de %s", len(chunks), settings.chunks_dir)

    embedder = EmbeddingModel(model_name)
    # Embedding do título + texto: o título carrega o assunto do trecho e ajuda a busca.
    vectors = embedder.embed_documents([f"{c.title}\n{c.text}" for c in chunks])

    name = collection_name_for(settings.collection, model_name)
    collection = get_collection(settings.chroma_dir, name, reset=reset)
    collection.upsert(
        ids=[c.chunk_id for c in chunks],
        embeddings=vectors,
        documents=[c.text for c in chunks],  # texto original, sem o título
        metadatas=[c.metadata for c in chunks],
    )
    logger.info("Coleção '%s' com %d vetores (modelo %s)", name, collection.count(), model_name)
    return collection.count()


def main() -> None:
    parser = argparse.ArgumentParser(description="Indexa os chunks no ChromaDB.")
    parser.add_argument("--model", help="Modelo de embedding (padrão: EMBEDDING_MODEL do .env)")
    args = parser.parse_args()
    logging.basicConfig(level=get_settings().log_level, format="%(levelname)s %(message)s")
    total = build_index(args.model)
    print(f"Indexação concluída: {total} chunks.")


if __name__ == "__main__":
    main()
