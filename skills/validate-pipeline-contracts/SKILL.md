---
name: validate-pipeline-contracts
description: Validate Opensquad pipeline graphs and artifact contracts without executing agents or external integrations. Use when creating or editing pipeline.yaml, step frontmatter, squad-party.csv, agent task chains, checkpoints, review loops, or input/output wiring, and before running or releasing a squad.
---

# Validate Pipeline Contracts

Validar estaticamente se um pipeline Opensquad é executável e se cada artefato possui um produtor anterior ao consumidor.

## Executar

1. Confirmar a raiz do workspace.
2. Validar todos os squads:

   ```powershell
   python skills/validate-pipeline-contracts/scripts/validate_pipeline.py .
   ```

3. Limitar a um squad quando necessário:

   ```powershell
   python skills/validate-pipeline-contracts/scripts/validate_pipeline.py . --squad esoteric-social-content
   ```

4. Usar JSON em automações e `--fail-on error` como gate:

   ```powershell
   python skills/validate-pipeline-contracts/scripts/validate_pipeline.py . --format json --fail-on error
   ```

## Tratar resultados

- Corrigir `error` antes de executar o pipeline.
- Revisar `warning` antes do merge; documentar quando a ausência de saída for intencional.
- Manter os nomes dos códigos estáveis para integração com o quality gate.
- Não alterar automaticamente agentes, etapas ou outputs.

Ler [pipeline-contract.md](references/pipeline-contract.md) antes de mudar uma regra ou estender o schema.

## Validar a própria skill

```powershell
python -m unittest discover -s skills/validate-pipeline-contracts/scripts/tests -v
```
