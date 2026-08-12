# Integração contínua

## Cobertura

O workflow `.github/workflows/ci.yml` não publica conteúdo nem utiliza segredos.

| Evento | Fast | Full |
|:--|:--:|:--:|
| Push em qualquer branch | sim | somente `main` |
| Pull request para `main` | sim | sim |
| Execução manual | sim | sim |

O job `fast` entrega feedback estrutural, unitário e de tipos. O job `full` acrescenta auditoria de dependências, build, orçamento de bundle e E2E Chromium.

## Reprodutibilidade

- Node.js `22.22.0` e Python `3.13.14` estão fixados no workflow e em arquivos de versão locais.
- Runner fixado em Ubuntu 24.04.
- Dependências são instaladas com `npm ci` usando os três lockfiles do projeto.
- O cache inclui apenas o cache npm; browsers não são armazenados.
- O Playwright instala somente Chromium e dependências do sistema.
- Cada job possui timeout e execuções obsoletas são canceladas por concurrency group.

## Segurança

- Token do workflow limitado a `contents: read`.
- Checkout não persiste credenciais.
- Todas as actions externas estão fixadas por SHA completo e documentadas com a tag correspondente.
- Actionlint `1.7.12` é baixado diretamente da release oficial e verificado pelo SHA-256 antes da execução.
- `pull_request_target`, `secrets.*`, permissões de escrita e shell remoto são reprovados pela skill `validate-ci-policy`.

## Diagnóstico

Quando um job falha, o relatório JSON do quality gate é preservado por sete dias. Falhas do job completo incluem também relatório, screenshots e traces do Playwright quando disponíveis.

## Validação local

```powershell
python skills/validate-ci-policy/scripts/validate_ci.py .
python skills/run-quality-gates/scripts/run_quality_gates.py . --profile fast
python skills/run-quality-gates/scripts/run_quality_gates.py . --profile full
```

O primeiro comando valida o contrato estático do workflow. Os demais executam os mesmos perfis chamados pelo GitHub Actions.

## Ativação no GitHub

O repositório está associado a `https://github.com/ChicoFullStack/squad-chico`. O primeiro push da `main` executou os jobs `Fast quality gates` e `Full quality gates` com sucesso em 12 de agosto de 2026.

Para concluir a ativação:

1. Confirmar que o workflow `CI` executa com sucesso em uma pull request de teste.
2. Proteger a branch `main` e exigir os checks `Fast quality gates` e `Full quality gates` antes de merge.
3. Exigir branch atualizada, resolução de conversas e aprovação de pull request quando houver outro revisor disponível.
4. Habilitar a política de actions presas a SHA completo, quando disponível na organização.

Para um projeto mantido por uma única pessoa, não exigir aprovação impossível do próprio autor; manter PR e checks obrigatórios continua oferecendo rastreabilidade e validação.
