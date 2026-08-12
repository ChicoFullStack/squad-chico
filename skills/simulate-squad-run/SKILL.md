---
name: simulate-squad-run
description: Simulate an Opensquad pipeline end to end in an isolated temporary directory, materializing deterministic synthetic outputs, checkpoints, handoffs, state transitions, and blocked-action receipts without dispatching agents, running scripts, reading credentials, using the network, or publishing content. Use before a real squad run, after changing pipeline steps or runner contracts, and when validating execution safety in CI.
---

# Simulate Squad Run

Validar a execução estrutural de um squad sem produzir conteúdo real nem efeitos externos. A simulação lê somente manifestos, etapas e o cadastro de agentes; todo arquivo gerado fica em uma área nova e isolada.

## Executar

Executar a partir da raiz do projeto com Python 3 e as dependências de `requirements-dev.txt` instaladas. Validar primeiro os contratos estáticos e depois simular:

```powershell
python skills/validate-pipeline-contracts/scripts/validate_pipeline.py . --squad esoteric-social-content --fail-on error
python skills/simulate-squad-run/scripts/simulate_run.py . --squad esoteric-social-content
```

O diretório temporário é removido após a validação. Para inspecionar os recibos, usar `--keep`; para automação, usar `--format json`.

```powershell
python skills/simulate-squad-run/scripts/simulate_run.py . --squad esoteric-social-content --keep
python skills/simulate-squad-run/scripts/simulate_run.py . --squad esoteric-social-content --format json
```

Também é possível indicar um diretório novo com `--output-dir`. Nunca selecionar `squads/`, `skills/`, `.git/` ou outro caminho operacional do projeto.

## Interpretar

A simulação só passa quando:

- todas as etapas foram percorridas na ordem declarada;
- cada `inputFile` possui um artefato sintético anterior;
- cada `outputFile` foi materializado e não está vazio;
- todos os checkpoints e handoffs possuem recibos;
- recibos, estado e histórico foram reabertos e validados após a escrita;
- a etapa de publicação termina como `blocked_by_dry_run`;
- os contadores de agentes, subprocessos, rede, publicação e credenciais permanecem em zero.

`simulation-report.json` é a fonte canônica do resultado. `state.json`, `state-history.jsonl`, `steps/`, `checkpoints/`, `handoffs/`, `artifacts/` e `blocked-actions.json` permitem auditar a sequência.

Não tratar os artefatos sintéticos como conteúdo aprovado. Um resultado verde comprova a estrutura e as barreiras de segurança, não a qualidade editorial nem a integração com Instagram.

## Falhas

Interromper diante de pipeline inválido, arquivo de etapa ausente, input sem produtor, agente desconhecido, output inseguro ou diretório de simulação não vazio. Corrigir o contrato em vez de criar dados reais para contornar a falha.

Ler [dry-run-contract.md](references/dry-run-contract.md) ao alterar o simulador ou integrar seu relatório.

## Validar a skill

```powershell
python -m unittest discover -s skills/simulate-squad-run/scripts/tests -v
python C:/Users/franc/.codex/skills/.system/skill-creator/scripts/quick_validate.py skills/simulate-squad-run
```
