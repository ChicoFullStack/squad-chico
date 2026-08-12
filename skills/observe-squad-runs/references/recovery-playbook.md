# Runbook de falha e recuperação

## Regra de decisão

Preservar primeiro, diagnosticar depois, repetir por último. Nunca editar `events.jsonl`, aprovação, relatório de qualidade ou ledger para fazer uma execução parecer válida.

## Procedimento

1. Parar a progressão e qualquer repetição automática.
2. Preservar o diretório do run, `state.json`, `events.jsonl`, aprovações e recibos.
3. Executar o relatório de observabilidade com `--run-id` e `--fail-on error`.
4. Confirmar etapa, agente, causa provável e recuperação segura.
5. Executar o perfil `fast` antes de corrigir; usar `full` antes de retomar operação normal.
6. Corrigir a causa no código ou contrato, criar novo run e reutilizar artefatos somente quando seus hashes e aprovações continuarem válidos.

## Cenários

### Input ou output ausente

Não avançar nem reconstruir aprovação. Verificar o produtor e o caminho transformado. Repetir a etapa no máximo uma vez quando não houver efeito externo; caso contrário, iniciar novo run.

### Checkpoint interrompido

Não inferir aprovação. Solicitar nova decisão explícita. Registrar `checkpoint.resumed` somente depois da resposta e preservar o mesmo `run_id` apenas se os bytes do objeto aprovado não mudaram.

### Falha de agente

Registrar `step.failed` com causa observável, sem atribuir intenção ao agente. Uma tentativa adicional é aceitável para tarefa local e idempotente. Depois disso, abortar ou corrigir em novo run.

### Publicação incerta

Não repetir. Consultar manualmente a conta e reconciliar o ledger com o recibo. Se a existência da publicação não puder ser comprovada, manter `uncertain` e escalar para decisão humana.

### Log inválido ou cadeia quebrada

Tratar métricas posteriores ao primeiro erro como não confiáveis. Comparar somente com artefatos imutáveis e recibos externos autorizados. Nunca recalcular hashes para ocultar a quebra; iniciar novo run após preservar evidências.

### Retenção vencida

O relatório apenas lista candidatos. Antes de remover, excluir da lista qualquer run ligado a incidente, publicação incerta, exigência legal ou auditoria. Fazer limpeza em mudança separada, com alvos explícitos e recuperáveis.
