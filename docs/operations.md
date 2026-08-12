# Operação e diagnóstico

Cada nova execução do Opensquad deve manter um `events.jsonl` local no diretório do run. O log correlaciona run, etapa e agente, mede durações e checkpoints, e obriga toda falha a registrar causa provável e recuperação segura.

Diagnóstico padrão:

```powershell
python skills/observe-squad-runs/scripts/observe_runs.py report . --squad esoteric-social-content --format markdown
```

A política versionada em `_opensquad/observability.json` mantém logs locais por 30 dias e diagnósticos de CI por 7 dias. A ferramenta apenas lista candidatos de limpeza; não remove arquivos.

O schema completo está em [event-contract.md](../skills/observe-squad-runs/references/event-contract.md). Para incidentes, interrupções, checkpoints e publicação incerta, seguir [recovery-playbook.md](../skills/observe-squad-runs/references/recovery-playbook.md).

Um evento `step.completed` demonstra apenas o encerramento local da etapa. Publicação e outros efeitos externos exigem seus próprios recibos; a telemetria não deve ser usada como prova substituta.
