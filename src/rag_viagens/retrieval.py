"""RF02: busca semântica no ChromaDB com Top-K configurável."""

from __future__ import annotations

from dataclasses import asdict, dataclass

from .config import Settings, get_settings
from .embeddings import EmbeddingModel
from .vectorstore import collection_name_for, get_collection


@dataclass
class RetrievedChunk:
    chunk_id: str
    title: str
    text: str
    source: str
    score: float  # similaridade de cosseno (0..1)
    rerank_score: float | None = None

    def to_dict(self) -> dict:
        return asdict(self)


class Retriever:
    def __init__(self, settings: Settings | None = None, embedding_model: str | None = None):
        self.settings = settings or get_settings()
        model_name = embedding_model or self.settings.embedding_model
        self.embedder = EmbeddingModel(model_name)
        name = collection_name_for(self.settings.collection, model_name)
        self.collection = get_collection(self.settings.chroma_dir, name)
        if self.collection.count() == 0:
            raise RuntimeError(
                f"A coleção '{name}' está vazia. Rode `python -m rag_viagens.indexing` antes."
            )

    def search(self, query: str, top_k: int | None = None) -> list[RetrievedChunk]:
        k = min(top_k or self.settings.top_k, self.collection.count())
        result = self.collection.query(
            query_embeddings=[self.embedder.embed_query(query)],
            n_results=k,
            include=["documents", "metadatas", "distances"],
        )
        chunks = []
        for doc, meta, dist in zip(
            result["documents"][0], result["metadatas"][0], result["distances"][0]
        ):
            chunks.append(
                RetrievedChunk(
                    chunk_id=meta["chunk_id"],
                    title=meta["title"],
                    text=doc,
                    source=meta["source"],
                    score=round(1.0 - float(dist), 4),
                )
            )
        return chunks
