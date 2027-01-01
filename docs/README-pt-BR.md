# ERGON Context Efficiency

![ERGON. Selecione registros inteiros dentro de um orçamento de bytes. Cinco prismas representam registros e seleção contextual.](assets/ergon-banner.svg)

[Identidade visual](BRAND.md)

Selecionador determinístico de registros locais para sistemas de IA e programação. Recupera registros intactos, com proveniência SHA-256 e limite explícito de bytes. Não usa modelos, não lê histórico ou configurações automaticamente, não envolve cobranças.

```sh
python3 -m ergon_context examples/records.jsonl --id backup
python3 -m ergon_context examples/records.jsonl --query 'sqlite rollback' --top-k 1
python3 -m unittest discover -s tests -v
python3 benchmarks/run.py
```

Benchmark sintético desta edição: 18/18 registros esperados, 11.718 → 1.334 tokens de contexto selecionado (88,62%) versus referência hipotética de transmissão integral. Não prova economia de cotas comerciais, melhora de raciocínio ou precisão universal. Orçamento em bytes refere-se ao array JSON selecionado. Conteúdo recuperado é dado não confiável. Consulte o README principal e SECURITY.md.

## Versão 0.2.0
Nova seleção de conjuntos obrigatórios por ID, verificador de integridade do registro, limiar lexical opcional e 44 testes. [Comparação](COMPARISON.md) em 32 consultas e 24 registros: ERGON padrão igualou SQLite FTS5 em recall e tokens; limiar estrito reduziu falsos positivos, mas perdeu recall. Não é promessa de economia de créditos.


## Integração e manutenção

[Guia de integração](INTEGRATION.md) · [Política de manutenção](MAINTENANCE.md). A manutenção tem revisão diária e análise técnica semanal, com CI e validação de métricas por consulta. Não há promessa de cota, adoção ou economia universal.


## Versão 0.3.0
Seleção de registros obrigatórios e busca lexical opcional sob um orçamento único. Cache de digest e tamanho, limites exatos e 16 testes adicionais. [Auditoria e medições](AUDIT-0.3.md). Uso: `python3 -m ergon_context examples/records.jsonl --query 'sqlite rollback' --require-id privacy --max-bytes 4096`. A versão não promete reconhecimento semântico automático dos registros indispensáveis ou economia de créditos.


## Integração com API GitHub (prévia em desenvolvimento)

Recupere uma página limitada de issues ou releases públicas e selecione contextos completos localmente. [Uso, exemplo validado e limites](GITHUB-INTEGRATION.md).

## Versão 0.4.0
Índice invertido e ranking BM25 opcional. No SciFact (5.183 documentos, 300 consultas de teste), recall de 61,57% para 72,76% no modo BM25; SQLite FTS5 normalizado obteve 72,26%, mas teve melhores métricas de ordenação. [Avaliação, licença e limites](SCIFACT.md). Os resultados não provam economia de cotas ou superioridade geral.


## Medição pareada de tokens

Em 300 consultas SciFact, dois tokenizadores mediram cerca de 12,7% menos tokens de contexto selecionado com BM25 top 5 (comparado ao padrão), e recall médio maior, mas três consultas tiveram perda de recall. [Método, resultados e limites](SCIFACT-TOKEN-AB.md). Não mede cobrança ou qualidade das respostas geradas.

## Versão 0.5.0
[Adaptador opcional de orçamento real de tokens por array](TOKEN-BUDGET.md) com contador explícito e seleção obrigatória preservada. Não estima cobrança, não muda modelos, não faz chamadas de rede por padrão. CI diária e manual.

## Versão 0.6.0
Auditoria de leitura POSIX estável, raiz confiável opcional, validação da completude declarada de bundles, IDs obrigatórios independentes opcionais, preservação dos estados opcionais e limite cumulativo de contagem. Limites de termos/postings, testes macOS e verificação de pacote/versão. Nenhuma autenticação é inferida de hashes autocertificados, nem economia de cotas. [Método, regressões e limites](AUDIT-0.6.md).

## Contribuições técnicas externas

- [@danielfullsite](https://github.com/danielfullsite) — Revisão técnica externa do ERGON v0.6.0, destacando os trade-offs de recuperação e abstenção por consulta com Memora Checks 0.1.8. [Revisão original](https://github.com/engel214/ergon-context-efficiency/issues/7#issuecomment-8047484662). Análise de resultados publicados, não reprodução independente do benchmark.

- [Daniel Ramonfaur (@danielfullsite)](https://github.com/engel214/ergon-context-efficiency/pull/12) contribuiu com o [relatório pareado opcional](../benchmarks/memora-paired-report.md).

- Daniel Ramonfaur também contribuiu com o [observador opcional entre commits](../benchmarks/memora-cross-commit.md): comparação manual de duas revisões conferidas ([PR #16](https://github.com/engel214/ergon-context-efficiency/pull/16)) e relatórios informativos automáticos dos dois métodos de cobertura da recuperação em pull requests elegíveis do próprio repositório ([PR #19](https://github.com/engel214/ergon-context-efficiency/pull/19)). O observador não é executado automaticamente em pull requests de forks.
