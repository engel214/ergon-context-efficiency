# Paired context-token and retrieval evaluation / Avaliação pareada de tokens e recuperação

## English

To test the efficiency–relevance trade-off rather than simply count bytes, this optional benchmark measures exact local tokenizer counts for canonical whole-record arrays on the same 300 positive-labeled SciFact test queries and 5,183 documents used in the [prior evaluation](SCIFACT.md). It uses external relevance judgments, not ERGON-authored expected answers. The dataset and test queries were used previously, so this is not an unseen holdout. No query labels are used to select records and no thresholds are tuned against the labels. No model inference, provider API, token quota, cost, or answer-quality benchmark is performed.

### Reproduce

Use the v0.6.0 source (base commit `a7540eae35067706980ac03cf9335205647c0a1d`) with the added runner. Obtain the [BEIR SciFact archive](https://public.ukp.informatik.tu-darmstadt.de/thakur/BEIR/datasets/scifact.zip) separately, and review its [license terms](SCIFACT.md). Its SHA-256 is pinned and the loader reads only bounded, named members, without extracting the archive. No original dataset text is distributed.

```sh
python3 -m venv .venv-eval
. .venv-eval/bin/activate
python -m pip install 'tiktoken==0.12.0'
python benchmarks/scifact_token_ab.py /path/to/scifact.zip
```

The optional pinned tokenizer library can fetch public encodings on first use; its counts subsequently run locally. Core ERGON has no new dependencies. Python 3.12.16, SQLite 3.55.0. All four retrieval methods use the same 100,000-byte selected-array limit; full corpus is a theoretical comparator only. Exact `encode_ordinary(canonical(records))` counts do not include the query, prompt wrapper, message roles, provider overhead, output or reasoning tokens.

### Results

300 paired queries. Recall is macro-average over known positive relevance judgments; complete means all positively labeled documents were returned. Gold labels may be incomplete; unlabeled documents are not necessarily irrelevant. All returned records were intact.

| Retrieval method | Recall | Complete / 300 | No gold / 300 | cl100k_base total | o200k_base total |
| --- | ---: | ---: | ---: | ---: | ---: |
| Full corpus (theoretical) | 100.00% | 300 | 0 | 586,910,100 | 578,903,100 |
| ERGON coverage-first top 5 (default) | 61.57% | 178 | 108 | 687,784 | 677,723 |
| ERGON BM25-primary top 5 (opt-in) | 72.76% | 211 | 75 | 599,968 | 591,362 |
| ERGON BM25-primary top 20 | 82.92% | 243 | 46 | 2,391,233 | 2,357,030 |
| Normalized SQLite FTS5 BM25 top 5 | 72.26% | 209 | 76 | 598,952 | 590,305 |

Compared with default top 5, opt-in BM25 top 5 uses **12.77% fewer cl100k_base tokens and 12.74% fewer o200k_base tokens**, while macro recall increases by 11.19 percentage points. Paired recall: 39 improved, 3 declined, 258 unchanged; two queries lose complete-gold coverage. Thus aggregate improvement is not a no-loss guarantee.

Reducing BM25 top 20 to top 5 saves about 74.91% of context tokens, but has lower recall on 41 queries and loses all-gold coverage on 32; 259 queries have identical recall. Top 5 has slightly more tokens (0.17–0.18%) than normalized SQLite top 5 and nearly identical retrieval quality (297 paired recalls equal, two better, one worse). Do not claim superiority to SQLite.

The theoretical full-corpus context alone is more than 1.9 million tokens per query. A roughly 99.90% context reduction versus that reference is mathematically correct but misleading as a practical savings claim: the full corpus may not fit a model, and top 5 does not preserve every positive label. A larger candidate set or caller-provided mandatory records is appropriate when missing evidence is costly. This fixed test does not establish end-to-end output correctness or billed token reduction, and counts apply to two named encodings only, not to every model.

## Português

Este teste mede tokens reais dos arrays JSON canônicos em dois codificadores locais (`cl100k_base` e `o200k_base`), com os mesmos 5.183 documentos e 300 consultas da base externa SciFact, utilizada anteriormente. A tabela acima apresenta cobertura das evidências anotadas, não qualidade das respostas de um modelo. Nenhuma API paga, inferência ou cota de plataforma foi utilizada.

O BM25 opcional com cinco documentos reduz **12,77% / 12,74%** dos tokens do contexto em relação ao ranking padrão com cinco documentos. O recall médio sobe de **61,57% para 72,76%** (+11,19 pontos percentuais), mas três consultas apresentam perda de recall e duas deixam de recuperar todos os documentos relevantes anotados. Frente a 20 documentos BM25, economiza 74,91% dos tokens, com recall menor em 41 consultas. SQLite top 5 consome ligeiramente menos tokens, e o recall permanece próximo. Não é uma prova de superioridade universal nem de economia sem perda em todos os casos.

O corpus integral consome mais de 1,9 milhão de tokens por consulta em cada codificação. É uma referência teórica, potencialmente incompatível com a janela de contexto, não um orçamento real de execução. A redução de cerca de 99,90% frente a ele não representa consumo de créditos ou economia financeira. A próxima etapa é testar respostas geradas em tarefas verdadeiramente independentes, com o mesmo modelo e condições, medindo tokens efetivos de entrada e saída, acurácia e abstinência.

[Runner](../benchmarks/scifact_token_ab.py) · [Resultado JSON](../benchmarks/scifact-token-ab-result.json) · [Método e licença SciFact](SCIFACT.md).
