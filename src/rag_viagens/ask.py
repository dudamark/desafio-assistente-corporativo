"""Interface de linha de comando do assistente.

Uso:
    python -m rag_viagens.ask "Qual é o limite diário para alimentação?"
    python -m rag_viagens.ask --top-k 8 "..."
    python -m rag_viagens.ask            # modo interativo
"""

from __future__ import annotations

import argparse
import logging

from .config import get_settings
from .graph import build_default_graph


def answer_question(app, question: str, top_k: int | None = None) -> dict:
    state = {"question": question, "rewrites": 0, "generation_attempts": 0, "trace": []}
    if top_k:
        state["top_k"] = top_k
    return app.invoke(state)


def print_result(result: dict, verbose: bool) -> None:
    print("\n" + result["answer"])
    cited = set(result.get("cited_chunk_ids") or [])
    sources = [d for d in result.get("relevant", []) if d["chunk_id"] in cited]
    if sources:
        print("\nFontes:")
        for d in sources:
            print(f"  [{d['chunk_id']}] {d['title']} ({d['source']})")
    if verbose:
        print("\nChunks recuperados (busca vetorial):")
        for d in result.get("retrieved", []):
            print(f"  [{d['chunk_id']}] cos={d['score']:.3f}  {d['title']}")
        print("Fluxo:")
        for passo in result.get("trace", []):
            print("  -", passo)


def main() -> None:
    parser = argparse.ArgumentParser(description="Assistente de políticas de viagens (RAG).")
    parser.add_argument("question", nargs="?", help="Pergunta (omita para modo interativo)")
    parser.add_argument("--top-k", type=int, help="Quantidade de chunks na busca (Top-K)")
    parser.add_argument("-v", "--verbose", action="store_true", help="Mostra chunks e fluxo")
    args = parser.parse_args()

    settings = get_settings()
    logging.basicConfig(
        level="INFO" if args.verbose else settings.log_level, format="%(levelname)s %(message)s"
    )
    app = build_default_graph(settings)

    if args.question:
        print_result(answer_question(app, args.question, args.top_k), args.verbose)
        return

    print("Assistente de viagens corporativas. Digite 'sair' para encerrar.")
    while True:
        try:
            question = input("\nPergunta: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if question.lower() in {"sair", "exit", "quit"}:
            break
        if question:
            print_result(answer_question(app, question, args.top_k), args.verbose)


if __name__ == "__main__":
    main()
