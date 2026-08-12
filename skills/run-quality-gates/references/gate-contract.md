# Contrato dos quality gates

## Perfis

### fast

1. `opensquad-doctor` com bloqueio em `high`.
2. `pipeline-contracts` com bloqueio em `error`.
3. Testes unitários descobertos em `skills/*/scripts/tests/`.
4. Typecheck do dashboard, quando existir.

### full

Inclui fast e acrescenta:

1. `npm ls --depth=0` para cada pacote relevante.
2. Build de produção do dashboard.

## Saída JSON

- `schema_version`
- `profile`
- `passed`
- `summary`: contadores pass/fail/skip/error
- `gates`: nome, categoria, obrigatório, status, comando, duração, código de saída e cauda do output

## Regras

- Nunca executar scripts de publicação.
- Nunca carregar valores de `.env`.
- Executar subprocessos sem shell.
- Não interromper a matriz na primeira falha.
- Manter a saída capturada limitada para não expor logs excessivos.
- Classificar ferramenta ausente como error quando o gate é obrigatório.
- Manter `dist/`, `coverage/` e `*.tsbuildinfo` ignorados pelo Git, pois builds podem atualizá-los.
- Remover variáveis de ambiente cujo nome sugira token, secret, senha ou chave antes de executar subprocessos.
