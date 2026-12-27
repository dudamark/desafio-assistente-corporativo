"""Testes offline (sem chamadas à API): parsing dos chunks e roteamento do grafo."""

from __future__ import annotations

from types import SimpleNamespace

from rag_viagens.config import PROJECT_ROOT, Settings
from rag_viagens.documents import load_chunks, parse_filename
from rag_viagens.graph import GenerateOutput, GradeOutput, VerifyOutput, build_graph
from rag_viagens.prompts import NO_ANSWER_MESSAGE
from rag_viagens.retrieval import RetrievedChunk


def test_parse_filename():
    assert parse_filename("006_alimentacao.txt") == ("006", "Alimentacao")
    assert parse_filename("010_prazo_para_prestacao_de_contas.txt") == (
        "010",
        "Prazo para prestacao de contas",
    )
    assert parse_filename("7 - Transporte terrestre.md") == ("007", "Transporte terrestre")


def test_load_chunks_reads_all_files_verbatim():
    chunks = load_chunks(PROJECT_ROOT / "chunks")
    assert len(chunks) == 15
    by_id = {c.chunk_id: c for c in chunks}
    assert "R$ 120,00" in by_id["006"].text
    raw = (PROJECT_ROOT / "chunks" / "006_alimentacao.txt").read_text(encoding="utf-8").strip()
    assert by_id["006"].text == raw


# ----------------------------------------------------------------- fakes
CHUNK = RetrievedChunk("006", "Alimentacao", "Limite de R$ 120,00 por dia.", "006.txt", 0.8)


class FakeRetriever:
    def __init__(self):
        self.queries = []

    def search(self, query, top_k=None):
        self.queries.append(query)
        return [RetrievedChunk(**CHUNK.to_dict())]


class FakeLLM:
    """Devolve respostas programadas por esquema de saída estruturada."""

    def __init__(self, grades, generations=(), verifications=()):
        self.outputs = {
            GradeOutput: list(grades),
            GenerateOutput: list(generations),
            VerifyOutput: list(verifications),
        }

    def with_structured_output(self, schema):
        queue = self.outputs[schema]
        return SimpleNamespace(invoke=lambda _messages: queue.pop(0))

    def invoke(self, _messages):  # usado pelo rewrite_query
        return SimpleNamespace(content="limite de reembolso de alimentação")


def run(llm, retriever=None, **settings):
    retriever = retriever or FakeRetriever()
    app = build_graph(retriever=retriever, llm=llm, settings=Settings(**settings))
    return app.invoke({"question": "Qual o limite?", "trace": []}), retriever


def test_happy_path_generates_and_verifies():
    llm = FakeLLM(
        grades=[GradeOutput(relevant_chunk_ids=["006"], reasoning="ok")],
        generations=[GenerateOutput(answerable=True, answer="R$ 120,00 [006]", cited_chunk_ids=["006", "999"])],
        verifications=[VerifyOutput(grounded=True, unsupported_claims=[])],
    )
    result, _ = run(llm)
    assert result["answer"] == "R$ 120,00 [006]"
    assert result["cited_chunk_ids"] == ["006"]  # ID inexistente no contexto é descartado
    assert [t.split(":")[0] for t in result["trace"]] == [
        "retrieve", "rerank", "grade_documents", "generate", "verify",
    ]


def test_no_relevant_docs_rewrites_then_refuses():
    llm = FakeLLM(grades=[GradeOutput(relevant_chunk_ids=[], reasoning="nada")] * 2)
    result, retriever = run(llm, max_rewrites=1)
    assert result["answer"] == NO_ANSWER_MESSAGE
    assert result["answerable"] is False
    assert retriever.queries == ["Qual o limite?", "limite de reembolso de alimentação"]


def test_ungrounded_answer_is_regenerated_then_refused():
    llm = FakeLLM(
        grades=[GradeOutput(relevant_chunk_ids=["006"], reasoning="ok")],
        generations=[GenerateOutput(answerable=True, answer="R$ 500 [006]", cited_chunk_ids=["006"])] * 2,
        verifications=[VerifyOutput(grounded=False, unsupported_claims=["R$ 500"])] * 2,
    )
    result, _ = run(llm, max_generation_retries=1)
    assert result["answer"] == NO_ANSWER_MESSAGE
    assert sum(t.startswith("generate") for t in result["trace"]) == 2


def test_model_declares_unanswerable():
    llm = FakeLLM(
        grades=[GradeOutput(relevant_chunk_ids=["006"], reasoning="parcial")],
        generations=[GenerateOutput(answerable=False, answer="", cited_chunk_ids=[])],
    )
    result, _ = run(llm)
    assert result["answer"] == NO_ANSWER_MESSAGE
    assert "verify" not in " ".join(result["trace"])


def test_index_and_search_with_chroma(tmp_path, monkeypatch):
    """Indexa no ChromaDB com um embedder falso (bag of words) e busca."""
    import hashlib

    import rag_viagens.indexing as indexing
    import rag_viagens.retrieval as retrieval

    def bow(text):
        vec = [0.0] * 64
        for word in text.lower().split():
            vec[int(hashlib.md5(word.encode()).hexdigest(), 16) % 64] += 1
        norm = sum(v * v for v in vec) ** 0.5 or 1
        return [v / norm for v in vec]

    class FakeEmbedder:
        def __init__(self, model_name):
            pass

        def embed_documents(self, texts):
            return [bow(t) for t in texts]

        def embed_query(self, text):
            return bow(text)

    settings = Settings(chroma_dir=tmp_path)
    monkeypatch.setattr(indexing, "EmbeddingModel", FakeEmbedder)
    monkeypatch.setattr(indexing, "get_settings", lambda: settings)
    monkeypatch.setattr(retrieval, "EmbeddingModel", FakeEmbedder)

    assert indexing.build_index("fake-model") == 15
    hits = retrieval.Retriever(settings, embedding_model="fake-model").search("alimentação", top_k=3)
    assert len(hits) == 3
    assert all(h.text and h.chunk_id and h.title for h in hits)  # texto original recuperável
