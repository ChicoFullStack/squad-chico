# Contrato de política do CI

## Segurança

- Declarar `permissions: contents: read` no nível do workflow.
- Fixar actions externas por SHA completo de 40 caracteres.
- Configurar `persist-credentials: false` no checkout.
- Proibir `pull_request_target`, referências a `secrets.*` e pipelines de shell remoto.
- Não executar publicação ou deploy no workflow de CI.

## Reprodutibilidade

- Fixar versões completas de Node e Python.
- Validar a semântica do workflow com uma versão de Actionlint protegida por SHA-256.
- Instalar pacotes por lockfile com `npm ci`.
- Definir `timeout-minutes` em todos os jobs.
- Cancelar execuções obsoletas com `concurrency.cancel-in-progress`.

## Cobertura

- Executar o perfil `fast` em pushes e pull requests.
- Executar o perfil `full` antes de merge em `main` e após pushes em `main`.
- Instalar somente Chromium com suas dependências para o E2E.
- Usar uma imagem explícita do runner, evitando aliases móveis como `ubuntu-latest`.
- Preservar relatório do quality gate e diagnóstico do Playwright em falhas, com retenção explícita.

## Saída do auditor

O JSON contém `schema_version`, `passed`, `summary`, `workflows` e `findings`. Cada finding possui identificador, severidade, arquivo, linha, evidência e remediação.
