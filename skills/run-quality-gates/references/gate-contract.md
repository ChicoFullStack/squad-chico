# Contrato dos quality gates

## Perfis

### fast

1. `opensquad-doctor` com bloqueio em `high`.
2. `pipeline-contracts` com bloqueio em `error`.
3. Uma simulação isolada `squad-simulation-{squad}` para cada pipeline descoberto.
4. `ci-policy` sem violações do contrato de GitHub Actions.
5. `run-observability` audita schema, integridade e retenção de todos os runs sem apagar arquivos.
6. Testes unitários descobertos em `skills/*/scripts/tests/`.
7. Typecheck do dashboard, quando existir.
8. Testes unitários do dashboard, quando o script `test` existir.
9. Testes offline do publisher, quando seu script `test` existir.

### full

Inclui fast e acrescenta:

1. `npm audit --audit-level=high` para cada pacote com lockfile; estes gates requerem rede.
2. `npm ls --depth=0` para cada pacote relevante.
3. Build de produção do dashboard.
4. Orçamento do bundle gerado, quando o script `test:bundle` existir.
5. Playwright E2E do dashboard, quando o script `test:e2e` existir.

## Saída JSON

- `schema_version`
- `profile`
- `passed`
- `summary`: contadores pass/fail/skip/error
- `gates`: nome, categoria, obrigatório, status, comando, duração, código de saída e cauda do output

## Regras

- Nunca executar scripts de publicação.
- Executar o E2E somente contra fixtures isoladas; nunca alterar o estado real dos squads.
- Nunca carregar valores de `.env`.
- Executar subprocessos sem shell.
- Não interromper a matriz na primeira falha.
- Manter a saída capturada limitada para não expor logs excessivos.
- Classificar ferramenta ausente como error quando o gate é obrigatório.
- Manter `dist/`, `coverage/` e `*.tsbuildinfo` ignorados pelo Git, pois builds podem atualizá-los.
- Remover variáveis de ambiente cujo nome sugira token, secret, senha ou chave antes de executar subprocessos.
