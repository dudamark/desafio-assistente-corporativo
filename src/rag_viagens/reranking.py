"""RF04: reranking com o Rerank da Cohere (um cross-encoder servido por API).

O embedding (bi-encoder) compara vetores calculados separadamente para a
pergunta e para o chunk. O reranker lê o par (pergunta, chunk) junto e estima
a relevância com mais precisão, ao custo de ser mais lento. Por isso ele só é
aplicado aos Top-K candidatos já recuperados pela busca vetorial.
"""

from __future__ import annotations

import cohere

from .embeddings import get_cohere_client
from .retrieval import RetrievedChunk


class Reranker:
    def __init__(self, model_name: str, client: cohere.ClientV2 | None = None):
        self.model_name = model_name
        self._client = client or get_cohere_client()

    def rerank(
        self, query: str, chunks: list[RetrievedChunk], top_n: int | None = None
    ) -> list[RetrievedChunk]:
        if not chunks:
            return []
        response = self._client.rerank(
            model=self.model_name,
            query=query,
            documents=[f"{c.title}\n{c.text}" for c in chunks],
            top_n=top_n or len(chunks),
        )
        ranked = []
        for result in response.results:  # já vem ordenado por relevância (0..1)
            chunk = chunks[result.index]
            chunk.rerank_score = round(float(result.relevance_score), 4)
            ranked.append(chunk)
        return ranked
