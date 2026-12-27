# Evidências de teste

- Embedding: `embed-multilingual-v3.0` · Reranker: `rerank-v3.5` · LLM: `cohere/command-a-03-2025`
- Top-K da busca: 6 · Top-N após rerank: 4

## Resumo

| Métrica | Valor |
|---|---|
| Perguntas aprovadas | 9/9 |
| Recall dos chunks esperados na busca vetorial | 100% |
| Recall dos chunks esperados após rerank | 100% |
| Respostas que citam todos os chunks esperados | 100% |

| # | Tipo | Esperados | Recuperados (busca) | Após rerank | Citados | Resultado |
|---|---|---|---|---|---|---|
| 1 | Pergunta direta | 006 | 006, 005, 011, 009, 008, 007 | 006, 005, 011, 008 | 006 | ✅ |
| 2 | Combinação de informações | 010 | 010, 013, 011, 014, 002, 005 | 010, 014, 013, 011 | 010 | ✅ |
| 3 | Múltiplos chunks | 005, 006 | 005, 006, 007, 002, 001, 012 | 005, 006, 001, 012 | 005, 006 | ✅ |
| 4 | Interpretação de regras | 004 | 004, 014, 002, 003, 006, 012 | 004, 002, 003, 006 | 004 | ✅ |
| 5 | Combinação de informações e cálculo | 012 | 012, 003, 002, 006, 014, 005 | 012, 003, 002, 006 | 012 | ✅ |
| 6 | Informações relacionadas | 013 | 012, 006, 013, 005, 003, 008 | 013, 008, 012, 003 | 013 | ✅ |
| 7 | Resposta fora da base | (nenhum) | 001, 007, 003, 002, 012, 005 | 007, 001, 012, 003 | - | ✅ |
| 8 | Identificar exceção | 014 | 014, 002, 012, 003, 013, 004 | 014, 002, 012, 003 | 014 | ✅ |
| 9 | Prazos de processamento | 011 | 011, 010, 013, 009, 002, 014 | 011, 010, 013, 014 | 011 | ✅ |

## Detalhe por pergunta

### 1. Pergunta direta

**Pergunta:** Qual é o limite diário de reembolso para despesas com alimentação?

**Chunks recuperados (busca vetorial → rerank):**

| Chunk | Título | Cosseno | Rerank |
|---|---|---|---|
| 006 | Alimentacao | 0.795 | 0.886 |
| 005 | Hospedagem | 0.688 | 0.651 |
| 011 | Analise e pagamento dos reembolsos | 0.619 | 0.181 |
| 009 | Comprovacao das despesas | 0.600 |  |
| 008 | Despesas nao reembolsaveis | 0.600 | 0.143 |
| 007 | Transporte terrestre | 0.584 |  |

**Considerados relevantes:** 006

**Resposta gerada:**

> O limite diário de reembolso para despesas com alimentação é de R$ 120,00, incluindo café da manhã, almoço e jantar. Despesas com bebidas alcoólicas não são reembolsáveis. [006]

**Resposta esperada (README):** O limite de reembolso para despesas com alimentação é de R$ 120,00 por dia de viagem. Esse valor contempla café da manhã, almoço e jantar. Despesas com bebidas alcoólicas não são reembolsáveis.

**Fluxo no grafo:** retrieve: ['006', '005', '011', '009', '008', '007'] → rerank: ['006', '005', '011', '008'] → grade_documents: ['006'] → generate: answerable=True cited=['006'] → verify: grounded=True

**Resultado:** ✅ aprovado (5.3 s)

### 2. Combinação de informações

**Pergunta:** Se eu retornar de uma viagem na segunda-feira, até quando preciso apresentar a prestação de contas?

**Chunks recuperados (busca vetorial → rerank):**

| Chunk | Título | Cosseno | Rerank |
|---|---|---|---|
| 010 | Prazo para prestacao de contas | 0.756 | 0.833 |
| 013 | Devolucao de valores nao utilizados | 0.619 | 0.241 |
| 011 | Analise e pagamento dos reembolsos | 0.608 | 0.200 |
| 014 | Viagens emergenciais | 0.606 | 0.442 |
| 002 | Solicitacao de viagens | 0.589 |  |
| 005 | Hospedagem | 0.543 |  |

**Considerados relevantes:** 010

**Resposta gerada:**

> Se você retornar de uma viagem na segunda-feira, deverá apresentar a prestação de contas até a próxima segunda-feira, considerando 5 dias úteis [010].

**Resposta esperada (README):** A prestação de contas deverá ser apresentada em até 5 dias úteis após o retorno da viagem. Portanto, considerando o retorno na segunda-feira e desconsiderando feriados, o prazo termina na segunda-feira seguinte.

**Fluxo no grafo:** retrieve: ['010', '013', '011', '014', '002', '005'] → rerank: ['010', '014', '013', '011'] → grade_documents: ['010'] → generate: answerable=True cited=['010'] → verify: grounded=True

**Resultado:** ✅ aprovado (4.6 s)

### 3. Múltiplos chunks

**Pergunta:** Quais são os limites financeiros para hospedagem e alimentação durante uma viagem corporativa?

**Chunks recuperados (busca vetorial → rerank):**

| Chunk | Título | Cosseno | Rerank |
|---|---|---|---|
| 005 | Hospedagem | 0.719 | 0.675 |
| 006 | Alimentacao | 0.692 | 0.575 |
| 007 | Transporte terrestre | 0.619 |  |
| 002 | Solicitacao de viagens | 0.618 |  |
| 001 | Objetivo e abrangencia | 0.618 | 0.350 |
| 012 | Adiantamento de despesas | 0.615 | 0.327 |

**Considerados relevantes:** 005, 006

**Resposta gerada:**

> O limite de reembolso para hospedagem é de R$ 350,00 por diária, incluindo taxas obrigatórias. Despesas acima desse valor precisam de autorização prévia da diretoria [005]. Para alimentação, o limite é de R$ 120,00 por dia de viagem, incluindo café da manhã, almoço e jantar, sem reembolso para bebidas alcoólicas [006].

**Resposta esperada (README):** Hospedagem: R$ 350,00 por diária, incluindo taxas obrigatórias. Alimentação: R$ 120,00 por dia de viagem, contemplando café da manhã, almoço e jantar. Despesas de hospedagem acima do limite deverão ser previamente autorizadas pela diretoria responsável. Bebidas alcoólicas não são reembolsáveis.

**Fluxo no grafo:** retrieve: ['005', '006', '007', '002', '001', '012'] → rerank: ['005', '006', '001', '012'] → grade_documents: ['005', '006'] → generate: answerable=True cited=['005', '006'] → verify: grounded=True

**Resultado:** ✅ aprovado (5.7 s)

### 4. Interpretação de regras

**Pergunta:** Posso comprar uma passagem aérea em classe executiva se o voo for muito longo?

**Chunks recuperados (busca vetorial → rerank):**

| Chunk | Título | Cosseno | Rerank |
|---|---|---|---|
| 004 | Passagens aereas | 0.668 | 0.753 |
| 014 | Viagens emergenciais | 0.524 |  |
| 002 | Solicitacao de viagens | 0.502 | 0.095 |
| 003 | Aprovacao de viagens | 0.487 | 0.059 |
| 006 | Alimentacao | 0.465 | 0.048 |
| 012 | Adiantamento de despesas | 0.428 |  |

**Considerados relevantes:** 004

**Resposta gerada:**

> A compra de passagens em classe executiva não é permitida, exceto com autorização excepcional e formal da diretoria. [004] Portanto, mesmo para voos longos, é necessário solicitar essa autorização antes de adquirir a passagem.

**Resposta esperada (README):** A política determina que as passagens sejam adquiridas preferencialmente na classe econômica. A aquisição de passagens em classe executiva não é permitida, salvo autorização excepcional e formal da diretoria. Portanto, a duração do voo, isoladamente, não representa uma autorização para a compra.

**Fluxo no grafo:** retrieve: ['004', '014', '002', '003', '006', '012'] → rerank: ['004', '002', '003', '006'] → grade_documents: ['004'] → generate: answerable=True cited=['004'] → verify: grounded=True

**Resultado:** ✅ aprovado (7.3 s)

### 5. Combinação de informações e cálculo

**Pergunta:** Vou realizar uma viagem com despesas estimadas em R$ 4.000,00. Qual é o valor máximo que posso solicitar como adiantamento?

**Chunks recuperados (busca vetorial → rerank):**

| Chunk | Título | Cosseno | Rerank |
|---|---|---|---|
| 012 | Adiantamento de despesas | 0.770 | 0.791 |
| 003 | Aprovacao de viagens | 0.646 | 0.505 |
| 002 | Solicitacao de viagens | 0.631 | 0.340 |
| 006 | Alimentacao | 0.619 | 0.250 |
| 014 | Viagens emergenciais | 0.600 |  |
| 005 | Hospedagem | 0.592 |  |

**Considerados relevantes:** 012

**Resposta gerada:**

> O valor máximo de adiantamento que você pode solicitar é de R$ 2.800,00, pois, de acordo com a política, o adiantamento não pode ultrapassar 70% da estimativa total das despesas autorizadas [012].

**Resposta esperada (README):** O adiantamento não poderá ultrapassar 70% da estimativa total das despesas autorizadas. R$ 4.000,00 × 70% = R$ 2.800,00, sujeito à aprovação do gestor imediato.

**Fluxo no grafo:** retrieve: ['012', '003', '002', '006', '014', '005'] → rerank: ['012', '003', '002', '006'] → grade_documents: ['012'] → generate: answerable=True cited=['012'] → verify: grounded=True

**Resultado:** ✅ aprovado (5.0 s)

### 6. Informações relacionadas

**Pergunta:** Se eu receber um adiantamento de R$ 3.000,00 e gastar apenas R$ 2.400,00, o que devo fazer?

**Chunks recuperados (busca vetorial → rerank):**

| Chunk | Título | Cosseno | Rerank |
|---|---|---|---|
| 012 | Adiantamento de despesas | 0.642 | 0.167 |
| 006 | Alimentacao | 0.561 |  |
| 013 | Devolucao de valores nao utilizados | 0.552 | 0.406 |
| 005 | Hospedagem | 0.540 |  |
| 003 | Aprovacao de viagens | 0.540 | 0.080 |
| 008 | Despesas nao reembolsaveis | 0.536 | 0.223 |

**Considerados relevantes:** 013

**Resposta gerada:**

> Você deve devolver a diferença de R$ 600,00 à empresa no prazo de 5 dias úteis após o retorno da viagem, por meio de transferência para a conta indicada pelo setor financeiro [013].

**Resposta esperada (README):** Você deverá devolver à empresa a diferença de R$ 600,00, em até 5 dias úteis após o retorno da viagem, por transferência para a conta indicada pelo setor financeiro.

**Fluxo no grafo:** retrieve: ['012', '006', '013', '005', '003', '008'] → rerank: ['013', '008', '012', '003'] → grade_documents: ['013'] → generate: answerable=True cited=['013'] → verify: grounded=True

**Resultado:** ✅ aprovado (5.2 s)

### 7. Resposta fora da base

**Pergunta:** A empresa permite que o colaborador leve um acompanhante durante a viagem corporativa?

**Chunks recuperados (busca vetorial → rerank):**

| Chunk | Título | Cosseno | Rerank |
|---|---|---|---|
| 001 | Objetivo e abrangencia | 0.712 | 0.658 |
| 007 | Transporte terrestre | 0.601 | 0.829 |
| 003 | Aprovacao de viagens | 0.594 | 0.244 |
| 002 | Solicitacao de viagens | 0.587 |  |
| 012 | Adiantamento de despesas | 0.551 | 0.293 |
| 005 | Hospedagem | 0.515 |  |

**Considerados relevantes:** nenhum

**Resposta gerada:**

> Não encontrei na documentação disponibilizada (política de viagens corporativas e reembolsos) informações suficientes para responder a essa pergunta. Por isso, não é possível confirmar essa informação. Recomendo consultar a área responsável.

**Resposta esperada (README):** A documentação disponibilizada não contém informações sobre a possibilidade de levar acompanhantes. Não é possível confirmar se essa prática é permitida.

**Fluxo no grafo:** retrieve: ['007', '001', '003', '002', '012', '015'] → rerank: ['007', '001', '012', '003'] → grade_documents: [] → rewrite_query: A política de viagens corporativas permite a inclusão de acompanhantes nas viagens a trabalho? → retrieve: ['001', '007', '003', '002', '012', '005'] → rerank: ['007', '001', '012', '003'] → grade_documents: [] → no_answer

**Resultado:** ✅ aprovado (4.6 s)

### 8. Identificar exceção

**Pergunta:** Preciso viajar amanhã para atender uma emergência. Posso solicitar a viagem sem cumprir os 7 dias de antecedência?

**Chunks recuperados (busca vetorial → rerank):**

| Chunk | Título | Cosseno | Rerank |
|---|---|---|---|
| 014 | Viagens emergenciais | 0.746 | 0.835 |
| 002 | Solicitacao de viagens | 0.677 | 0.466 |
| 012 | Adiantamento de despesas | 0.584 | 0.140 |
| 003 | Aprovacao de viagens | 0.529 | 0.068 |
| 013 | Devolucao de valores nao utilizados | 0.528 |  |
| 004 | Passagens aereas | 0.498 |  |

**Considerados relevantes:** 014, 002

**Resposta gerada:**

> Sim, em casos de viagens emergenciais, a antecedência mínima de 7 dias pode ser dispensada, desde que a viagem seja justificada formalmente e aprovada pelo seu gestor imediato. As demais regras de prestação de contas e comprovação de despesas permanecem aplicáveis. [014]

**Resposta esperada (README):** Sim. Em situações excepcionais que exijam deslocamento imediato, a antecedência mínima de 7 dias poderá ser dispensada, mas a viagem deverá ser justificada formalmente e aprovada pelo gestor imediato. As demais regras de prestação de contas continuam aplicáveis.

**Fluxo no grafo:** retrieve: ['014', '002', '012', '003', '013', '004'] → rerank: ['014', '002', '012', '003'] → grade_documents: ['014', '002'] → generate: answerable=True cited=['014'] → verify: grounded=True

**Resultado:** ✅ aprovado (4.2 s)

### 9. Prazos de processamento

**Pergunta:** Depois que eu enviar minha prestação de contas, quanto tempo a empresa tem para analisar e realizar o pagamento?

**Chunks recuperados (busca vetorial → rerank):**

| Chunk | Título | Cosseno | Rerank |
|---|---|---|---|
| 011 | Analise e pagamento dos reembolsos | 0.754 | 0.854 |
| 010 | Prazo para prestacao de contas | 0.696 | 0.401 |
| 013 | Devolucao de valores nao utilizados | 0.565 | 0.090 |
| 009 | Comprovacao das despesas | 0.528 |  |
| 002 | Solicitacao de viagens | 0.528 |  |
| 014 | Viagens emergenciais | 0.503 | 0.083 |

**Considerados relevantes:** 011

**Resposta gerada:**

> Após o envio da prestação de contas completa, o setor financeiro tem até 10 dias úteis para analisar as despesas e, após a aprovação, mais 5 dias úteis para realizar o pagamento via depósito bancário. [011]

**Resposta esperada (README):** Até 10 dias úteis para análise a partir do recebimento da prestação completa; após a aprovação, pagamento em até 5 dias úteis. No máximo 15 dias úteis.

**Fluxo no grafo:** retrieve: ['011', '010', '013', '009', '002', '014'] → rerank: ['011', '010', '013', '014'] → grade_documents: ['011'] → generate: answerable=True cited=['011'] → verify: grounded=True

**Resultado:** ✅ aprovado (4.7 s)
