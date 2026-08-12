---
name: run-quality-gates
description: Discover and run deterministic quality gates for Opensquad workspaces, including structural audits, pipeline dry-run simulations, pipeline and CI policy contracts, skill, publisher and dashboard tests, TypeScript checks, browser E2E tests, bundle budgets, dependency audits, and production builds. Use before delivery, commit, merge, release, pipeline execution, or after changing agents, skills, workflows, dashboard code, dependencies, or configuration.
---

# Run Quality Gates

Executar uma matriz de validação reproduzível sem publicar conteúdo, chamar integrações externas ou corrigir arquivos automaticamente.

O perfil `full` pode gerar artefatos locais ignorados, como `dist/` e `*.tsbuildinfo`.

## Escolher o perfil

- `fast`: doctor, contratos, simulação segura dos pipelines, política de CI, integridade da observabilidade dos runs, testes das skills e do publisher, testes unitários do dashboard e typecheck. Usar durante desenvolvimento.
- `full`: todos os gates fast, auditoria e integridade das dependências de todos os pacotes, build, orçamento de bundle e Playwright E2E. Usar antes da entrega. A auditoria consulta o registry npm.

## Executar

```powershell
python skills/run-quality-gates/scripts/run_quality_gates.py . --profile fast
python skills/run-quality-gates/scripts/run_quality_gates.py . --profile full
```

Usar `--format json` no CI. O processo retorna `0` somente quando todos os gates obrigatórios passam; retorna `2` quando um gate falha e `3` quando não encontra gates.

## Interpretar

- `PASS`: comando terminou com código zero.
- `FAIL`: comando executou e falhou; ler `output_tail`.
- `SKIP`: subsistema opcional ausente.
- `ERROR`: gate não pôde ser iniciado.

O runner executa todos os gates mesmo após falhas para entregar um diagnóstico completo.
As contagens representam gates, não a quantidade interna de findings.

Ler [gate-contract.md](references/gate-contract.md) para integrar o JSON ou adicionar um novo gate.

## Validar a skill

```powershell
python -m unittest discover -s skills/run-quality-gates/scripts/tests -v
```
