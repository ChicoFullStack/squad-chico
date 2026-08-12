---
name: validate-ci-policy
description: Audit GitHub Actions workflows for the Squad Chico CI contract, including immutable action pins, least-privilege permissions, safe triggers, concurrency, timeouts, reproducible runtimes, required quality gates, and failure artifacts. Use when creating or changing files under .github/workflows, upgrading GitHub Actions, modifying quality gates, preparing pull requests, or diagnosing CI policy regressions.
---

# Validate CI Policy

Auditar workflows sem executar actions, publicar artefatos externos ou acessar segredos.

## Executar

```powershell
python skills/validate-ci-policy/scripts/validate_ci.py .
python skills/validate-ci-policy/scripts/validate_ci.py . --format json
```

O processo retorna `0` quando não encontra violações e `2` quando o contrato falha.

## Interpretar

- Corrigir todos os findings `error` antes de integrar mudanças.
- Tratar `warning` como dívida explícita e documentar exceções.
- Manter actions externas presas a SHA completo; conservar a versão legível em comentário.
- Nunca substituir a validação estática por uma execução contra produção.

Ler [policy-contract.md](references/policy-contract.md) antes de alterar as regras do auditor.

## Validar a skill

```powershell
python -m unittest discover -s skills/validate-ci-policy/scripts/tests -v
```
