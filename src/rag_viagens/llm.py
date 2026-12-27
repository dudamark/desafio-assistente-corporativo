"""Fábrica do LLM. O provedor é escolhido pela variável LLM_PROVIDER (padrão: cohere)."""

from __future__ import annotations

from langchain_core.language_models.chat_models import BaseChatModel

from .config import DEFAULT_LLM_MODELS, Settings, get_settings


def get_llm(settings: Settings | None = None) -> BaseChatModel:
    settings = settings or get_settings()
    provider = settings.llm_provider
    model = settings.llm_model or DEFAULT_LLM_MODELS.get(provider, "")
    temperature = settings.llm_temperature

    if provider == "cohere":
        from langchain_cohere import ChatCohere

        if not settings.cohere_api_key:
            raise RuntimeError("COHERE_API_KEY não definida no .env.")
        return ChatCohere(
            model=model, temperature=temperature, cohere_api_key=settings.cohere_api_key
        )
    raise ValueError(f"LLM_PROVIDER inválido: {provider!r} (use cohere)")
