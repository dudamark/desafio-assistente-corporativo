# Assistente Corporativo de Viagens (RAG + LangGraph)

Assistente que responde dúvidas de colaboradores sobre a política (fictícia) de viagens corporativas e reembolsos, usando **somente** os trechos da política em `chunks/`.

**Stack:** Python 3.12 · LangGraph · ChromaDB · Cohere (embeddings `embed-multilingual-v3.0`, reranking `rerank-v3.5`, LLM `command-a-03-2025`).

---

## Passo a passo para rodar

### 1. Pré-requisitos

- **Python 3.12** (recomendado). Funciona com 3.11 a 3.13. **Não use 3.14**: é recente demais e bibliotecas como ChromaDB (e suas dependências nativas) podem não ter versão compatível ainda.
  - Verifique: `python3.12 --version` (Linux/macOS) ou `py -3.12 --version` (Windows).
  - Se não tiver, baixe em https://www.python.org/downloads/ (versão 3.12.x).
- Uma **chave da API da Cohere**: crie uma conta em https://dashboard.cohere.com e gere a chave em *API Keys*. A chave *trial* gratuita é suficiente para este projeto.

### 2. Obter o código

```bash
git clone [https://github.com/dudamark/desafio-assistente-corporativo.git] desafio-assistente-corporativo
cd rag-viagens
```

### 3. Criar e ativar o ambiente virtual

Linux / macOS:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
```

Windows (PowerShell):

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
```

> Se o PowerShell bloquear o script, rode antes: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

Confira que o ambiente está ativo: `python --version` deve mostrar 3.12.x.

### 4. Instalar as dependências

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Bibliotecas instaladas (`requirements.txt`):

| Biblioteca | Para quê |
|---|---|
| `langgraph` | Orquestração do fluxo RAG em grafo |
| `langchain-core` | Mensagens, interface de modelos e saída estruturada |
| `langchain-cohere` | Integração do LLM da Cohere com LangChain/LangGraph |
| `cohere` | SDK oficial: embeddings e rerank |
| `chromadb` | Banco de dados vetorial local e persistente |
| `python-dotenv` | Leitura do arquivo `.env` |
| `pytest` | Testes automatizados |

### 5. Configurar a chave

```bash
cp .env.example .env          # Windows: copy .env.example .env
```

Abra o `.env` e preencha `COHERE_API_KEY=sua_chave`. O `.env` está no `.gitignore` e não vai para o GitHub. Os demais parâmetros (Top-K, modelos, etc.) já vêm com valores padrão comentados.

### 6. Indexar os chunks (RF01)

```bash
python -m rag_viagens.indexing
```

> Os comandos `python -m rag_viagens...` precisam do pacote no caminho. Rode uma vez `pip install -e .` **ou** exporte `PYTHONPATH=src` (Linux/macOS: `export PYTHONPATH=src`; PowerShell: `$env:PYTHONPATH="src"`).

Saída esperada: `Indexação concluída: 15 chunks.` O índice fica em `.chroma/`.

### 7. Fazer perguntas

```bash
python -m rag_viagens.ask "Qual é o limite diário de reembolso para despesas com alimentação?"
python -m rag_viagens.ask -v "Posso comprar passagem em classe executiva se o voo for longo?"   # mostra chunks e fluxo
python -m rag_viagens.ask --top-k 8 "..."     # Top-K diferente do .env
python -m rag_viagens.ask                     # modo interativo
```

### 8. Rodar os testes

```bash
pytest                                  # testes offline (não usam a API)
python scripts/evaluate.py              # 9 perguntas do desafio → results/evidencias.md
python scripts/compare_embeddings.py    # compara modelos de embedding → results/comparacao_embeddings.md
```

---

## Estrutura do projeto

```
chunks/                      15 trechos da política (base documental, usados como estão)
src/rag_viagens/
  config.py                  configuração via variáveis de ambiente
  documents.py               leitura dos chunks e extração de id/título do nome do arquivo
  embeddings.py              modelo de embedding (Cohere)
  vectorstore.py             acesso ao ChromaDB
  indexing.py                RF01: indexação
  retrieval.py               RF02: busca semântica com Top-K
  reranking.py               RF04: reranking (Cohere Rerank)
  llm.py                     fábrica do LLM
  prompts.py                 prompts de cada nó
  graph.py                   RF03/RF05/RF06/RF07: grafo LangGraph
  ask.py                     interface de linha de comando
scripts/evaluate.py          avaliação com as perguntas do README
scripts/compare_embeddings.py comparação de modelos de embedding
tests/perguntas.json         perguntas, chunks e respostas esperadas
tests/test_offline.py        testes unitários sem API
results/                     evidências geradas
```

---

## 1. Entendimento do problema

**O que é RAG.** *Retrieval-Augmented Generation* combina um mecanismo de busca com um modelo de linguagem. Em vez de o LLM responder com o que "lembra" do treinamento, o sistema primeiro **recupera** os trechos de documentos relevantes para a pergunta e entrega esses trechos ao LLM como contexto; o LLM então **gera** a resposta a partir deles.

**No cenário da empresa**, os colaboradores hoje leem a política manualmente. Com RAG, eles perguntam em linguagem natural ("até quando entrego a prestação de contas?") e o assistente encontra as regras certas e responde citando-as.

**Papel de cada etapa:**

- **Indexação** (offline, uma vez): transforma cada chunk em um vetor (embedding) que representa seu significado e o armazena num banco vetorial junto com o texto original e os metadados (id, título). É o que torna a busca por significado possível.
- **Recuperação** (a cada pergunta): gera o embedding da pergunta e encontra os chunks com vetores mais próximos (busca semântica), opcionalmente reordenando-os com um reranker mais preciso.
- **Geração**: monta um contexto com os chunks recuperados e instrui o LLM a responder somente com base nele, citando as fontes.

**Por que fundamentar nos documentos.** A política é específica da empresa: valores (R$ 120,00, R$ 350,00), prazos (5 e 10 dias úteis) e exceções não estão no conhecimento geral do LLM. Sem fundamentação, o modelo tende a "alucinar" regras plausíveis porém erradas, o que em reembolsos gera prejuízo, retrabalho e perda de confiança. Fundamentar também permite **auditar** a resposta: cada afirmação aponta para um chunk.

**Limitações de uma solução baseada só na documentação:**

- Perguntas sobre temas não cobertos (ex.: acompanhantes) não têm resposta; o assistente deve dizer isso em vez de improvisar.
- A qualidade depende do que está escrito: regras ambíguas, desatualizadas ou contraditórias passam para a resposta.
- Não há informação de contexto do colaborador (cargo, viagem específica, feriados do calendário), então cálculos de prazos assumem premissas (ex.: "desconsiderando feriados").
- A recuperação pode falhar: se o chunk certo não for recuperado, a resposta será incompleta ou recusada.
- A base precisa ser reindexada sempre que a política mudar.

---

## 2. Indexação: escolhas

**Modelo de embedding: Cohere `embed-multilingual-v3.0`.**
- Multilíngue com bom desempenho em português, sem precisar traduzir nada.
- Diferencia `input_type="search_document"` (chunks) de `search_query` (pergunta), o que melhora a busca assimétrica pergunta curta → trecho de política.
- Via API: não exige GPU, PyTorch nem download de modelos, e usa a mesma conta/chave do LLM e do reranker.
- Vetores de 1024 dimensões, normalizados.

O script `compare_embeddings.py` compara com `embed-multilingual-light-v3.0` (menor e mais barato) e `embed-v4.0` (mais recente), cumprindo o desafio adicional 5.

**Banco vetorial: ChromaDB.**
- Roda embutido no processo e persiste em disco (`.chroma/`): zero infraestrutura, ideal para 15 chunks e para quem for avaliar o projeto rodar com `pip install`.
- Armazena na mesma coleção o vetor, o **texto original** (`documents`) e os **metadados** (`chunk_id`, `title`, `source`), então cada resultado da busca já traz o conteúdo original e o identificador.
- Usa distância de cosseno (`hnsw:space=cosine`); o score exibido é `1 - distância`.
- Alternativas consideradas: FAISS não guarda texto/metadados (teria que manter um mapa à parte); pgvector, Qdrant e Pinecone exigem servidor ou conta extra, o que não se justifica neste volume. Em produção, com milhares de documentos e acesso concorrente, pgvector ou Qdrant seriam boas escolhas.

**Metadados.** O id e o título vêm do nome do arquivo (`006_alimentacao.txt` → id `006`, título `Alimentacao`). O texto é armazenado exatamente como está no arquivo. Para o embedding usamos `título + texto`, pois o título resume o assunto e ajuda a busca; o texto armazenado continua sendo só o original. Cada modelo de embedding tem sua própria coleção, para não misturar espaços vetoriais.

---

## 3. Recuperação

1. Recebe a pergunta.
2. Gera o embedding com o mesmo modelo da indexação (`search_query`).
3. Busca os **Top-K** vizinhos mais próximos no ChromaDB (`TOP_K` no `.env` ou `--top-k` na linha de comando; padrão 6).
4. **Reranking** com `rerank-v3.5` da Cohere: um cross-encoder que lê pergunta e chunk juntos e devolve um score de relevância de 0 a 1. Mantém os `RERANK_TOP_N` melhores (padrão 4).

Por que K=6 e N=4: com só 15 chunks, buscar 6 dá folga para perguntas que precisam de dois trechos (ex.: hospedagem + alimentação) mesmo quando a busca vetorial ordena mal; o reranker corta para 4, reduzindo ruído no prompt.

Os chunks recuperados, seus scores de cosseno e de rerank são registrados em log (`-v` ou `LOG_LEVEL=INFO`) e salvos nas evidências.

---

## 4. Geração

- O contexto é montado com cada chunk no formato `[ID] Título` + texto.
- O prompt de sistema (`prompts.py`) obriga o modelo a usar **exclusivamente** o contexto, permite cálculos simples e contagem de dias úteis deixando premissas explícitas, exige citar as fontes como `[006]` e manda marcar `answerable=false` quando não houver informação.
- A saída é **estruturada** (Pydantic): `answerable`, `answer`, `cited_chunk_ids`. Assim o código decide de forma confiável quando recusar e quais fontes mostrar (IDs citados que não estão no contexto são descartados).
- Temperatura 0 para respostas estáveis.
- Quando não há informação, a resposta é a mensagem padrão: *"Não encontrei na documentação disponibilizada ... informações suficientes para responder a essa pergunta."*

---

## 5. Fluxo com LangGraph

```mermaid
flowchart TD
    S([START]) --> R[retrieve]
    R --> RR[rerank]
    RR --> G[grade_documents]
    G -- há chunks relevantes --> GEN[generate]
    G -- nenhum relevante e ainda pode reformular --> RW[rewrite_query]
    RW --> R
    G -- nenhum relevante --> NA[no_answer]
    GEN -- respondeu --> V[verify]
    GEN -- answerable = false --> E([END])
    V -- fundamentada --> E
    V -- não fundamentada e pode tentar de novo --> GEN
    V -- não fundamentada --> NA
    NA --> E
```

| Nó | Responsabilidade | Lê do estado | Escreve no estado |
|---|---|---|---|
| `retrieve` | Busca vetorial Top-K | `query`/`question`, `top_k` | `retrieved` |
| `rerank` | Reordena com Cohere Rerank e corta em N | `question`, `retrieved` | `documents` |
| `grade_documents` | LLM avalia quais chunks realmente ajudam a responder (desafio 2) | `question`, `documents` | `relevant` |
| `rewrite_query` | Reformula a pergunta com termos da política quando nada relevante foi achado (desafio 3) | `question`, `query` | `query`, `rewrites` |
| `generate` | Gera a resposta fundamentada com citações | `question`, `relevant`, `feedback` | `answer`, `answerable`, `cited_chunk_ids` |
| `verify` | LLM checa se cada afirmação está nos chunks (desafio 4) | `relevant`, `answer` | `verification`, `feedback` |
| `no_answer` | Devolve a mensagem padrão de ausência de informação (RF07) | | `answer`, `answerable=False` |

**Como os dados circulam.** O grafo tem um único estado tipado (`RAGState`, um `TypedDict`). Cada nó recebe o estado inteiro e devolve só os campos que alterou; o LangGraph mescla essa atualização no estado. O campo `trace` usa um *reducer* de concatenação (`Annotated[list, operator.add]`), então cada nó acrescenta uma linha e o resultado final traz o caminho percorrido, útil para depuração e para as evidências. As decisões de caminho ficam em funções de roteamento (`add_conditional_edges`), separadas da lógica dos nós.

**Proteções contra alucinação, em camadas:** prompt restritivo → filtro de relevância (sem contexto relevante, o LLM nem é chamado para gerar) → `answerable` estruturado → verificação de fundamentação com uma nova tentativa e, se falhar de novo, recusa.

---

## 6. Testes e avaliação

- `pytest` roda testes offline: leitura dos 15 chunks sem alteração, extração de metadados, indexação e busca no ChromaDB (com embedder falso) e todos os caminhos do grafo (resposta normal, reformulação seguida de recusa, resposta não fundamentada refeita e recusada, modelo declarando que não sabe).
- `scripts/evaluate.py` roda as 9 perguntas do desafio pelo grafo completo e gera `results/evidencias.md` com, para cada pergunta: chunks recuperados e scores, chunks após rerank, chunks considerados relevantes, resposta gerada, resposta esperada, caminho no grafo e se foi aprovada. Critério de aprovação: os chunks esperados foram recuperados **e** citados na resposta; para a pergunta 7 (fora da base), o assistente deve recusar.
- `scripts/compare_embeddings.py` mede Hit@1/3/5 e MRR da busca vetorial para cada modelo de embedding. Observação: a pergunta 3 espera dois chunks, então nunca acerta em Hit@1.

### Limitações e oportunidades de melhoria

- **Custo e latência:** cada pergunta faz até 4 chamadas ao LLM (avaliar, gerar, verificar e, às vezes, reformular). Dá para pular `grade_documents` quando o score do reranker é alto, ou usar um modelo menor nos nós de avaliação.
- **Datas e feriados:** prazos em dias úteis são calculados sem calendário de feriados. Uma ferramenta de calendário resolveria.
- **Avaliação automática limitada:** o critério de aprovação olha chunks e citações; a correção do texto é conferida manualmente contra a resposta esperada. Poderia ser adicionada uma métrica LLM-as-judge ou RAGAS.
- **Base pequena:** com 15 chunks quase tudo é recuperável; em bases maiores valeria busca híbrida (BM25 + vetorial) e filtros por metadados.
- **Sem memória de conversa:** cada pergunta é independente. O LangGraph permite adicionar um checkpointer para perguntas de acompanhamento.
- **Dependência de API:** tudo depende da Cohere. A troca de LLM é suportada por `LLM_PROVIDER` (cohere, anthropic, openai).
