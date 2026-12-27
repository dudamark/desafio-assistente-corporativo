"""RF03: fluxo RAG orquestrado com LangGraph.

Nós: retrieve → rerank → grade_documents → generate → verify → END
  - grade_documents sem chunks relevantes: rewrite_query → retrieve (até MAX_REWRITES)
    e, esgotadas as tentativas, no_answer → END
  - verify reprovando a resposta: generate de novo (até MAX_GENERATION_RETRIES)
    e, esgotadas as tentativas, no_answer → END

Todos os nós leem e escrevem no mesmo ``RAGState``; o LangGraph aplica as
atualizações devolvidas por cada nó ao estado compartilhado.
"""

from __future__ import annotations

import logging
import operator
from typing import Annotated, Any, Literal, TypedDict

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field

from . import prompts
from .config import Settings, get_settings
from .retrieval import RetrievedChunk

logger = logging.getLogger(__name__)


# --------------------------------------------------------------------------- estado
class RAGState(TypedDict, total=False):
    question: str  # pergunta original do colaborador
    query: str  # consulta usada na busca (pode ser reformulada)
    top_k: int
    retrieved: list[dict]  # saída da busca vetorial (Top-K)
    documents: list[dict]  # após reranking
    relevant: list[dict]  # após avaliação de relevância
    rewrites: int
    generation_attempts: int
    answer: str
    answerable: bool
    cited_chunk_ids: list[str]
    verification: dict
    feedback: str
    trace: Annotated[list[str], operator.add]  # histórico dos nós executados


# ----------------------------------------------------------- saídas estruturadas
class GradeOutput(BaseModel):
    relevant_chunk_ids: list[str] = Field(description="IDs dos trechos relevantes; vazio se nenhum")
    reasoning: str = Field(description="Justificativa curta")


class GenerateOutput(BaseModel):
    answerable: bool = Field(description="false se o contexto não permite responder")
    answer: str = Field(description="Resposta ao colaborador, com citações [ID]")
    cited_chunk_ids: list[str] = Field(description="IDs dos trechos usados na resposta")


class VerifyOutput(BaseModel):
    grounded: bool = Field(description="true se todas as afirmações estão nos trechos")
    unsupported_claims: list[str] = Field(description="Afirmações sem respaldo; vazio se nenhuma")


# ------------------------------------------------------------------- utilidades
def format_context(chunks: list[dict]) -> str:
    return "\n\n".join(f"[{c['chunk_id']}] {c['title']}\n{c['text']}" for c in chunks)


def _ids(chunks: list[dict]) -> list[str]:
    return [c["chunk_id"] for c in chunks]


# ---------------------------------------------------------------------- grafo
def build_graph(
    *,
    retriever: Any,
    llm: BaseChatModel,
    reranker: Any | None = None,
    settings: Settings | None = None,
):
    settings = settings or get_settings()
    grader = llm.with_structured_output(GradeOutput)
    generator = llm.with_structured_output(GenerateOutput)
    verifier = llm.with_structured_output(VerifyOutput)

    def retrieve(state: RAGState) -> dict:
        query = state.get("query") or state["question"]
        k = state.get("top_k") or settings.top_k
        results: list[RetrievedChunk] = retriever.search(query, top_k=k)
        logger.info(
            "retrieve(k=%d) '%s' → %s", k, query,
            [(r.chunk_id, r.score) for r in results],
        )
        return {
            "query": query,
            "retrieved": [r.to_dict() for r in results],
            "trace": [f"retrieve: {[r.chunk_id for r in results]}"],
        }

    def rerank(state: RAGState) -> dict:
        retrieved = state["retrieved"]
        if reranker is None:
            return {"documents": retrieved, "trace": ["rerank: desativado"]}
        chunks = [RetrievedChunk(**c) for c in retrieved]
        ranked = reranker.rerank(state["question"], chunks, top_n=settings.rerank_top_n)
        docs = [c.to_dict() for c in ranked]
        logger.info("rerank → %s", [(d["chunk_id"], d["rerank_score"]) for d in docs])
        return {"documents": docs, "trace": [f"rerank: {_ids(docs)}"]}

    def grade_documents(state: RAGState) -> dict:
        docs = state["documents"]
        result: GradeOutput = grader.invoke(
            [
                SystemMessage(prompts.GRADE_SYSTEM),
                HumanMessage(
                    prompts.GRADE_USER.format(
                        question=state["question"], context=format_context(docs)
                    )
                ),
            ]
        )
        keep = set(result.relevant_chunk_ids)
        relevant = [d for d in docs if d["chunk_id"] in keep]
        logger.info("grade_documents → relevantes %s (%s)", _ids(relevant), result.reasoning)
        return {"relevant": relevant, "trace": [f"grade_documents: {_ids(relevant)}"]}

    def rewrite_query(state: RAGState) -> dict:
        msg = llm.invoke(
            [
                SystemMessage(prompts.REWRITE_SYSTEM),
                HumanMessage(
                    prompts.REWRITE_USER.format(question=state["question"], query=state["query"])
                ),
            ]
        )
        new_query = str(msg.content).strip().strip('"')
        logger.info("rewrite_query → '%s'", new_query)
        return {
            "query": new_query,
            "rewrites": state.get("rewrites", 0) + 1,
            "trace": [f"rewrite_query: {new_query}"],
        }

    def generate(state: RAGState) -> dict:
        relevant = state["relevant"]
        feedback = state.get("feedback", "")
        result: GenerateOutput = generator.invoke(
            [
                SystemMessage(prompts.GENERATE_SYSTEM),
                HumanMessage(
                    prompts.GENERATE_USER.format(
                        context=format_context(relevant),
                        question=state["question"],
                        feedback=feedback,
                    )
                ),
            ]
        )
        valid_ids = set(_ids(relevant))
        cited = [i for i in result.cited_chunk_ids if i in valid_ids]
        answer = result.answer.strip() if result.answerable else prompts.NO_ANSWER_MESSAGE
        logger.info("generate (answerable=%s, citações=%s)", result.answerable, cited)
        return {
            "answer": answer,
            "answerable": result.answerable,
            "cited_chunk_ids": cited if result.answerable else [],
            "generation_attempts": state.get("generation_attempts", 0) + 1,
            "trace": [f"generate: answerable={result.answerable} cited={cited}"],
        }

    def verify(state: RAGState) -> dict:
        result: VerifyOutput = verifier.invoke(
            [
                SystemMessage(prompts.VERIFY_SYSTEM),
                HumanMessage(
                    prompts.VERIFY_USER.format(
                        context=format_context(state["relevant"]),
                        question=state["question"],
                        answer=state["answer"],
                    )
                ),
            ]
        )
        logger.info("verify → grounded=%s %s", result.grounded, result.unsupported_claims)
        update: dict = {
            "verification": result.model_dump(),
            "trace": [f"verify: grounded={result.grounded}"],
        }
        if not result.grounded:
            update["feedback"] = prompts.RETRY_FEEDBACK.format(
                unsupported="; ".join(result.unsupported_claims) or "não especificadas"
            )
        return update

    def no_answer(state: RAGState) -> dict:
        return {
            "answer": prompts.NO_ANSWER_MESSAGE,
            "answerable": False,
            "cited_chunk_ids": [],
            "trace": ["no_answer"],
        }

    # ------------------------------------------------------------- roteamento
    def route_after_grading(state: RAGState) -> Literal["generate", "rewrite_query", "no_answer"]:
        if state["relevant"]:
            return "generate"
        if state.get("rewrites", 0) < settings.max_rewrites:
            return "rewrite_query"
        return "no_answer"

    def route_after_generate(state: RAGState) -> Literal["verify", "__end__"]:
        if settings.verify_answer and state.get("answerable"):
            return "verify"
        return END

    def route_after_verify(state: RAGState) -> Literal["generate", "no_answer", "__end__"]:
        if state["verification"]["grounded"]:
            return END
        if state.get("generation_attempts", 0) <= settings.max_generation_retries:
            return "generate"
        return "no_answer"

    graph = StateGraph(RAGState)
    graph.add_node("retrieve", retrieve)
    graph.add_node("rerank", rerank)
    graph.add_node("grade_documents", grade_documents)
    graph.add_node("rewrite_query", rewrite_query)
    graph.add_node("generate", generate)
    graph.add_node("verify", verify)
    graph.add_node("no_answer", no_answer)

    graph.add_edge(START, "retrieve")
    graph.add_edge("retrieve", "rerank")
    graph.add_edge("rerank", "grade_documents")
    graph.add_conditional_edges("grade_documents", route_after_grading)
    graph.add_edge("rewrite_query", "retrieve")
    graph.add_conditional_edges("generate", route_after_generate)
    graph.add_conditional_edges("verify", route_after_verify)
    graph.add_edge("no_answer", END)
    return graph.compile()


def build_default_graph(settings: Settings | None = None):
    """Monta o grafo com os componentes reais definidos no .env."""
    from .llm import get_llm
    from .retrieval import Retriever

    settings = settings or get_settings()
    reranker = None
    if settings.use_reranker:
        from .reranking import Reranker

        reranker = Reranker(settings.reranker_model)
    return build_graph(
        retriever=Retriever(settings), llm=get_llm(settings), reranker=reranker, settings=settings
    )
