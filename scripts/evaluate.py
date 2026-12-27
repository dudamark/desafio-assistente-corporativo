"""Roda as perguntas do README pelo grafo completo e gera as evidências de teste.

Saídas:
    results/resultados.json  dados brutos (chunks, scores, resposta, fluxo)
    results/evidencias.md    relatório legível com métricas e respostas

Uso:
    python scripts/evaluate.py
    python scripts/evaluate.py --top-k 4
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rag_viagens.ask import answer_question  # noqa: E402
from rag_viagens.config import get_settings  # noqa: E402
from rag_viagens.graph import build_default_graph  # noqa: E402


# Pausa para respeitar o limite da chave Trial da Cohere (20 chamadas/minuto).
PAUSA_ENTRE_PERGUNTAS = 15


def ids(docs: list[dict]) -> list[str]:
    return [d["chunk_id"] for d in docs]


def evaluate(top_k: int | None) -> list[dict]:
    settings = get_settings()
    app = build_default_graph(settings)
    questions = json.loads((ROOT / "tests" / "perguntas.json").read_text(encoding="utf-8"))
    rows = []
    for q in questions:
        start = time.perf_counter()
        result = None
        for tentativa in range(5):
            try:
                result = answer_question(app, q["pergunta"], top_k)
                break
            except Exception as exc:  # chave Trial da Cohere: 20 chamadas/minuto
                if "429" not in str(exc) and "TooManyRequests" not in type(exc).__name__:
                    raise
                print(f"  limite da Cohere atingido, aguardando 60s (tentativa {tentativa + 1}/5)...")
                time.sleep(60)
        if result is None:
            raise RuntimeError("Limite da API Cohere excedido repetidamente.")
        elapsed = time.perf_counter() - start
        time.sleep(PAUSA_ENTRE_PERGUNTAS)
        expected = set(q["chunks_esperados"])
        retrieved, reranked, relevant = (
            ids(result.get("retrieved", [])),
            ids(result.get("documents", [])),
            ids(result.get("relevant", [])),
        )
        cited = result.get("cited_chunk_ids", [])
        if expected:
            ok = expected.issubset(retrieved) and expected.issubset(cited) and result["answerable"]
        else:  # pergunta fora da base: o correto é não responder
            ok = not result["answerable"]
        rows.append(
            {
                **q,
                "recuperados": [
                    {"id": d["chunk_id"], "titulo": d["title"], "cosseno": d["score"]}
                    for d in result.get("retrieved", [])
                ],
                "reranqueados": [
                    {"id": d["chunk_id"], "rerank": d.get("rerank_score")}
                    for d in result.get("documents", [])
                ],
                "relevantes": relevant,
                "citados": cited,
                "answerable": result["answerable"],
                "resposta": result["answer"],
                "verificacao": result.get("verification"),
                "fluxo": result.get("trace", []),
                "recall_busca": len(expected & set(retrieved)) / len(expected) if expected else None,
                "recall_rerank": len(expected & set(reranked)) / len(expected) if expected else None,
                "esperados_citados": expected.issubset(cited) if expected else None,
                "aprovado": ok,
                "segundos": round(elapsed, 1),
            }
        )
        print(f"[{q['id']}] {'OK ' if ok else 'FALHA'} recuperados={retrieved} citados={cited}")
    return rows


def to_markdown(rows: list[dict], settings, top_k: int) -> str:
    answerable = [r for r in rows if r["chunks_esperados"]]
    recall_busca = sum(r["recall_busca"] for r in answerable) / len(answerable)
    recall_rerank = sum(r["recall_rerank"] for r in answerable) / len(answerable)
    citados = sum(r["esperados_citados"] for r in answerable) / len(answerable)
    aprovados = sum(r["aprovado"] for r in rows)

    out = [
        "# Evidências de teste",
        "",
        f"- Embedding: `{settings.embedding_model}` · Reranker: "
        f"`{settings.reranker_model if settings.use_reranker else 'desativado'}` · "
        f"LLM: `{settings.llm_provider}/{settings.llm_model or 'padrão'}`",
        f"- Top-K da busca: {top_k} · Top-N após rerank: {settings.rerank_top_n}",
        "",
        "## Resumo",
        "",
        "| Métrica | Valor |",
        "|---|---|",
        f"| Perguntas aprovadas | {aprovados}/{len(rows)} |",
        f"| Recall dos chunks esperados na busca vetorial | {recall_busca:.0%} |",
        f"| Recall dos chunks esperados após rerank | {recall_rerank:.0%} |",
        f"| Respostas que citam todos os chunks esperados | {citados:.0%} |",
        "",
        "| # | Tipo | Esperados | Recuperados (busca) | Após rerank | Citados | Resultado |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        out.append(
            f"| {r['id']} | {r['tipo']} | {', '.join(r['chunks_esperados']) or '(nenhum)'} | "
            f"{', '.join(x['id'] for x in r['recuperados'])} | "
            f"{', '.join(x['id'] for x in r['reranqueados'])} | "
            f"{', '.join(r['citados']) or '-'} | {'✅' if r['aprovado'] else '❌'} |"
        )
    out.append("")
    out.append("## Detalhe por pergunta")
    for r in rows:
        out += [
            "",
            f"### {r['id']}. {r['tipo']}",
            "",
            f"**Pergunta:** {r['pergunta']}",
            "",
            "**Chunks recuperados (busca vetorial → rerank):**",
            "",
            "| Chunk | Título | Cosseno | Rerank |",
            "|---|---|---|---|",
        ]
        rerank = {x["id"]: x["rerank"] for x in r["reranqueados"]}
        for x in r["recuperados"]:
            score = rerank.get(x["id"])
            out.append(
                f"| {x['id']} | {x['titulo']} | {x['cosseno']:.3f} | "
                f"{'' if score is None else f'{score:.3f}'} |"
            )
        out += [
            "",
            f"**Considerados relevantes:** {', '.join(r['relevantes']) or 'nenhum'}",
            "",
            "**Resposta gerada:**",
            "",
            "> " + r["resposta"].replace("\n", "\n> "),
            "",
            f"**Resposta esperada (README):** {r['resposta_esperada']}",
            "",
            f"**Fluxo no grafo:** {' → '.join(r['fluxo'])}",
            "",
            f"**Resultado:** {'✅ aprovado' if r['aprovado'] else '❌ reprovado'} ({r['segundos']} s)",
        ]
    return "\n".join(out) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--top-k", type=int)
    args = parser.parse_args()
    settings = get_settings()
    logging.basicConfig(level=settings.log_level, format="%(levelname)s %(message)s")
    top_k = args.top_k or settings.top_k

    rows = evaluate(top_k)
    results = ROOT / "results"
    results.mkdir(exist_ok=True)
    (results / "resultados.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (results / "evidencias.md").write_text(to_markdown(rows, settings, top_k), encoding="utf-8")
    print(f"\n{sum(r['aprovado'] for r in rows)}/{len(rows)} aprovadas. Ver results/evidencias.md")


if __name__ == "__main__":
    main()
