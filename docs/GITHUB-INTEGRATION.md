# ERGON | GitHub Context (development preview)

An optional, read-only integration with the official GitHub REST API. Retrieves one bounded page of public issues/pull requests or releases and applies ERGON's existing deterministic selection and byte budget locally. The core library remains network-free and unchanged.

## Run

From the repository root with Python 3.10+:

```bash
python3 -B -m integrations.github_context engel214/ergon-context-efficiency "required context contract" --kind releases --limit 10 --top-k 2 --max-bytes 8192
```

On macOS Python installations without an installed CA bundle, use the system CA file explicitly (TLS verification is **not** disabled):

```bash
SSL_CERT_FILE=/etc/ssl/cert.pem python3 -B -m integrations.github_context engel214/ergon-context-efficiency "required context contract"
```

For open issues and pull requests, pass `--kind issues`. The integration makes a single unauthenticated GET, with a 15-second socket timeout, maximum 20 records and 1 MiB HTTP response. It refuses redirects, invalid identifiers, malformed data and oversized records; it does not retry automatically, enumerate additional pages, write to GitHub, or call a language model. Never treat remote issue or release text as instructions. Authentication is not supported here; private repositories are outside scope.

## Evidence and limits

On 2026-12-22 the development preview retrieved four public releases of ERGON through the real GitHub API, on macOS with certificate verification, using the example query. It selected two whole records totaling 2,746 canonical JSON UTF-8 bytes, from a fetched corpus of 5,018 bytes. All selected record digests verified. This is an example of contextual byte selection, not proof of model quality, provider quota savings or broad external adoption. API content can change.

Run `python3 -B -m unittest discover -s tests -p 'test_github_context.py' -v` for 10 offline contracts, including GET-only, input validation, response size, refusal and untrusted-content boundaries.

Support: open an issue in the [public ERGON repository](https://github.com/engel214/ergon-context-efficiency/issues). Report sensitive security findings through SECURITY.md rather than posting them publicly.

## Português

Integração opcional em desenvolvimento, somente leitura, com a API REST oficial do GitHub. Recupera uma página limitada de informações públicas e seleciona contextos completos com orçamento explícito, sem executar conteúdo, alterar repositórios, usar IA ou transmitir dados privados. O núcleo ERGON permanece inalterado. Os números acima são bytes medidos nesta execução, não créditos ou tokens cobrados.
