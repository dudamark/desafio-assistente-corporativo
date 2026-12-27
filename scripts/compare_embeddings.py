"""Desafio adicional 5: compara modelos de embedding na qualidade da recuperação.

Indexa os chunks com cada modelo e mede, só com a busca vetorial (sem LLM):
    Hit@1, Hit@3, Hit@5  fração das perguntas com todos os chunks esperados no Top-K
    MRR                  posição média (recíproca) do primeiro chunk esperado

Uso:
    python scripts/compare_embeddings.py
    python scripts/compare_embeddings.py --models embed-multilingual-v3.0 embed-v4.0
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rag_viagens.indexing import build_index  # noqa: E402
from rag_viagens.retrieval import Retriever  # noqa: E402

DEFAULT_MODELS = ["embed-multilingual-v3.0", "embed-multilingual-light-v3.0", "embed-v4.0"]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--models", nargs="+", default=DEFAULT_MODELS)
    args = parser.parse_args()

    questions = [
        q
        for q in json.loads((ROOT / "tests" / "perguntas.json").read_text(encoding="utf-8"))
        if q["chunks_esperados"]
    ]
    lines = [
        "# Comparação de modelos de embedding",
        "",
        "| Modelo | Hit@1 | Hit@3 | Hit@5 | MRR |",
        "|---|---|---|---|---|",
    ]
    detail = ["", "## Ranking por pergunta (Top-5)", ""]
    for model in args.models:
        build_index(model)
        retriever = Retriever(embedding_model=model)
        hits = {1: 0, 3: 0, 5: 0}
        rr = 0.0
        detail.append(f"**{model}**\n")
        for q in questions:
            ranking = [c.chunk_id for c in retriever.search(q["pergunta"], top_k=5)]
            expected = set(q["chunks_esperados"])
            for k in hits:
                hits[k] += expected.issubset(ranking[:k])
            first = next((i for i, cid in enumerate(ranking, 1) if cid in expected), None)
            rr += 1 / first if first else 0
            detail.append(f"- P{q['id']} (esperado {', '.join(expected)}): {', '.join(ranking)}")
        detail.append("")
        n = len(questions)
        lines.append(
            f"| `{model}` | {hits[1] / n:.0%} | {hits[3] / n:.0%} | {hits[5] / n:.0%} | {rr / n:.3f} |"
        )
        print(lines[-1])

    out = ROOT / "results" / "comparacao_embeddings.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(lines + detail) + "\n", encoding="utf-8")
    print(f"Relatório salvo em {out.relative_to(ROOT)}")
    # Deixa o índice do modelo configurado no .env como o mais recente.
    build_index()


if __name__ == "__main__":
    main()
