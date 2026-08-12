---
name: observe-squad-runs
description: Emit, validate, and analyze local Opensquad execution events; correlate failures by run, step, and agent; calculate step durations, checkpoint resumptions, and failure counts; audit append-only log integrity and retention candidates; and produce safe recovery guidance. Use while instrumenting a pipeline runner, diagnosing an interrupted or failed squad run, reviewing operational health, or preparing incident recovery without reading secrets, using the network, deleting logs, or rerunning external actions.
metadata:
  opensquad:
    type: script
    version: "1.0.0"
    script:
      path: scripts/observe_runs.py
      runtime: python
      dependencies: []
      invoke: "python {skill_path}/scripts/observe_runs.py report {project_root} --squad {squad} --format json"
---

# Observe Squad Runs

Usar eventos JSONL locais e encadeados por SHA-256 para investigar execuções sem consultar `.env`, rede ou serviços externos. Tratar o relatório como diagnóstico: ele nunca retoma uma etapa, publica conteúdo ou remove logs.

## Diagnosticar

```powershell
python skills/observe-squad-runs/scripts/observe_runs.py report . `
  --squad esoteric-social-content `
  --format markdown
```

Adicionar `--run-id <id>` para uma execução específica, `--all` para histórico completo ou `--events <events.jsonl>` para um arquivo isolado. Usar `--fail-on error` em automação; runs legados sem telemetria ficam degradados, mas não são declarados bem-sucedidos.

Para cada falha, exigir no relatório:

- etapa e agente;
- código e causa provável;
- ação de recuperação segura e sem repetição implícita de efeitos externos.

## Emitir no runner

```powershell
python skills/observe-squad-runs/scripts/observe_runs.py emit `
  --events <run-folder>/events.jsonl `
  --run-id <run-id> --squad <squad> `
  --event step.started --step-id <step> `
  --step-index 1 --step-total 9 --agent-id <agent>
```

Eventos de falha também exigem `--cause-code`, `--cause-summary` e `--recovery-action`. O emissor remove quebras de linha, recusa padrões de segredo, bloqueia escrita concorrente e não anexa a um log inválido.

Ler [event-contract.md](references/event-contract.md) antes de alterar eventos ou consumidores. Ler [recovery-playbook.md](references/recovery-playbook.md) ao responder a falha, interrupção, publicação incerta ou log corrompido.

## Retenção

Usar `_opensquad/observability.json` como política versionada. O relatório lista candidatos vencidos, mas mantém `action: report_only` e `deleted: 0`. Exigir revisão humana antes de qualquer limpeza; preservar runs envolvidos em incidente, auditoria ou publicação incerta.

## Validar

```powershell
python -m unittest discover -s skills/observe-squad-runs/scripts/tests -v
python C:/Users/franc/.codex/skills/.system/skill-creator/scripts/quick_validate.py skills/observe-squad-runs
```
