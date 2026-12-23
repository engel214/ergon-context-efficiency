# Frozen synthetic question-answering A/B / A/B sintético de perguntas e respostas

The fixture contains 24 invented public-style facts and 20 authored questions (15 answerable; five deliberately unsupported). SHA-256 is pinned in the runner before evaluation. Gold labels do not participate in selection. No personal data, API calls or changes to ERGON are needed. This is a synthetic smoke benchmark, not external validation or a representative language-model test.

Use ERGON v0.6.0 at commit a7540eae35067706980ac03cf9335205647c0a1d. In a disposable Python environment, install tiktoken==0.12.0 and run with the public ERGON checkout on PYTHONPATH:

    PYTHONPATH=. python benchmarks/qa/qa_model_ab_raw.py > /tmp/qa-deterministic-result.json

The runner compares full context with coverage-first top5 and BM25 top5 on identical raw prompts. It counts the full serialized prompt using cl100k_base and o200k_base, and records every selected ID and gold evidence inclusion. No chat wrapper or provider overhead is measured. Input prompt token counts are exact for these two named encodings.

| Condition | cl100k prompt tokens | o200k prompt tokens | Complete evidence |
|---|---:|---:|---:|
| Full corpus | 33,718 | 33,355 | 15/15 |
| Coverage top5 | 6,874 | 6,818 | 15/15 |
| BM25 top5 | 6,874 | 6,818 | 15/15 |

This is roughly 79.6% fewer serialized-prompt tokens against the full synthetic corpus; both retrieval variants retained the required evidence on all 15 supported questions. The five unknown cases require an actual answer-producing model to measure correct abstention. Evidence inclusion does not establish generated answer quality; small synthetic datasets and full-corpus baselines can overstate practical savings.

## Optional actual local inference

The runner optionally uses only a prestarted local llama.cpp server at 127.0.0.1:18081 (no proxy or redirects); start it separately with a verified public GGUF model and no external endpoint. Model weights and runtime are not distributed. Use a model whose context capacity exceeds the largest prompt, disable remote code, record model checksum and runtime version:

    PYTHONPATH=. python benchmarks/qa/qa_model_ab_raw.py --local-llama --model-identity 'model artifact SHA256; llama.cpp version' > qa-model-result.json

Greedy decoding (temperature zero, seed 42, maximum 16 new tokens, stop newline), exact normalized answer match, model tokenizer /tokenize and reported generated token counts for every response. A failed call is recorded, not scored as a successful response. The deterministic result alone does not establish generated-answer quality. The two actual local inference results are recorded independently below.

Sources: original [SmolLM2](https://huggingface.co/HuggingFaceTB/SmolLM2-135M-Instruct), quantized Apache-2.0 [GGUF](https://huggingface.co/bartowski/SmolLM2-135M-Instruct-GGUF), and [llama.cpp official release b3991](https://github.com/ggml-org/llama.cpp/releases/tag/b3991). The model quantization revision queried was 09816acd5d99df7be770d85ea30822623dab342c.

**PT-BR:** O teste sintético encontrou cerca de 79,6% menos tokens do prompt, mantendo 15/15 evidências anotadas. Não demonstra acurácia das respostas, abstenção correta, economia de créditos nem garantia sem perda; o modo de inferência local requer execução separada.

### Actual local inference (completed)

The first download timed out; its transfer was resumed successfully. The public quantized model artifact was SmolLM2-135M-Instruct Q4_K-Medium (134.52M parameters; SHA-256 `2e8040ceae7815abe0dcb3540b9995eaa1fa0d2ca9e797d0a635ae4433c68c2d`). The official llama.cpp Linux CPU runtime b3991 (fc83a9e5), ZIP SHA-256 `2fe9a7fec4140f1e434d7e1c65c3406f58911987ae5086abd0df3c3d2b414902`, was downloaded in full, ZIP integrity checked, and run only on localhost in an isolated cloud lab, four CPU threads, context 4096, one parallel slot, no external inference. The upstream release did not supply a digest; the hashes record the observed artifacts, not a signed attestation.

The first precommitted protocol used raw completion. Because this instruct model gave weak answers and ignored the requested short form, a second exploratory protocol applied its own ChatML template (shown by llama.cpp), without changing any question, gold label, retrieval setting, or model. Reproduce that follow-up with `PYTHONPATH=. python benchmarks/qa/qa_model_ab.py --local-llama --chatml --model-identity 'exact artifact hashes and runtime version'`. The raw runner remains frozen separately. Each arm uses greedy decoding, 16-token maximum, same seed. A total of 120 completions returned HTTP success; tokenizer input counts agreed with runtime prompt evaluation counts for every recorded response. No credits, keys or provider requests were used.

| Protocol | Condition | Exact model input tokens (20 questions) | Output tokens | Exact short-answer match | Correct UNKNOWN |
|---|---|---:|---:|---:|---:|
| Raw | Full | 46,544 | 187 | 0/20 | 0/5 |
| Raw | Coverage/BM25 top5 (each) | 9,410 | 96 | 0/20 | 0/5 |
| ChatML (exploratory) | Full | 46,744 | 287 | 0/20 | 0/5 |
| ChatML (exploratory) | Coverage/BM25 top5 (each) | 9,610 | 212 | 0/20 | 0/5 |

Input-token reduction was 79.78% raw and 79.44% ChatML against the full *tiny synthetic* corpus. Both retrieval modes were identical on this fixture. Strict exact matching scored every response incorrect; some contain correct facts in longer sentences (e.g., a correct platform number), others were explicitly wrong or omitted the answer. This model frequently hallucinated unsupported facts rather than abstaining, and some correct factual responses differ between conditions. **The experiment does not establish quality preservation.** Do not use zero-to-zero exact match to claim noninferiority. Do not use these reductions as provider quota savings, or generalize from a synthetic corpus and one tiny model. A larger capable instruction model, independent questions and an independently adjudicated content-quality metric should precede a no-loss claim.

All synthetic inputs and exact per-response outputs are in [raw result](../benchmarks/qa/qa-model-result.json), [ChatML result](../benchmarks/qa/qa-chatml-result.json), [deterministic result](../benchmarks/qa/qa-deterministic-result.json), and [fixture](../benchmarks/qa/qa-fixture.json). Both retrieved and full-context prompts are measured with the same model tokenizer in each protocol. The definitive external corpus comparison remains [SciFact token A/B in PR #8](https://github.com/engel214/ergon-context-efficiency/pull/8).

**PT-BR:** foram realizadas 120 inferências locais (2 protocolos × 3 condições × 20 perguntas). Redução de tokens reais de entrada de 79,78% no protocolo bruto e 79,44% no ChatML diante do corpus sintético integral. O modelo de 135M falhou no formato curto e na abstenção; algumas respostas longas tinham fatos corretos, outras estavam incorretas. Não há comprovação de qualidade preservada, nem economia de créditos. É evidência de contagem real de tokens e de limite de um modelo muito pequeno, não validação comercial.
