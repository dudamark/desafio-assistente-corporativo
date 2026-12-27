"""Modelo de embedding via API da Cohere.

O modelo ``embed-multilingual-v3.0`` foi treinado para mais de 100 idiomas,
incluindo português, e diferencia o tipo de entrada: ``search_document`` para
os chunks indexados e ``search_query`` para a pergunta. Essa assimetria melhora
a busca semântica em relação a usar o mesmo tipo para os dois lados.
"""

from __future__ import annotations

from functools import lru_cache

import cohere

from .config import get_settings


@lru_cache(maxsize=1)
def get_cohere_client() -> cohere.ClientV2:
    api_key = get_settings().cohere_api_key
    if not api_key:
        raise RuntimeError("COHERE_API_KEY não definida. Verifique o .env e preencha.")
    return cohere.ClientV2(api_key=api_key)


class EmbeddingModel:
    def __init__(self, model_name: str, client: cohere.ClientV2 | None = None):
        self.model_name = model_name
        self._client = client or get_cohere_client()

    def _embed(self, texts: list[str], input_type: str) -> list[list[float]]:
        vectors: list[list[float]] = []
        for start in range(0, len(texts), 96):  # limite de 96 textos por chamada
            response = self._client.embed(
                model=self.model_name,
                input_type=input_type,
                texts=texts[start : start + 96],
                embedding_types=["float"],
            )
            vectors.extend(response.embeddings.float_)
        return vectors

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._embed(texts, "search_document")

    def embed_query(self, text: str) -> list[float]:
        return self._embed([text], "search_query")[0]
