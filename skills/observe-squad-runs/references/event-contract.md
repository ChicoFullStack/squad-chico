# Contrato de eventos operacionais

## Armazenamento e correlação

Cada execução grava `squads/{squad}/output/{run_id}/events.jsonl`. O formato é JSON Lines, um evento por linha, somente append. `run_id`, `squad` e `sequence` correlacionam a execução; `previous_event_sha256` e `event_sha256` detectam alteração, remoção ou reordenação.

O contrato é local e vendor-neutral. Seus sinais correspondem aos conceitos de logs, eventos, traces e métricas, mas não dependem de um coletor OpenTelemetry.

## Campos

Todos os eventos contêm:

- `schema_version`: `1.0`;
- `timestamp`: ISO-8601 com fuso, preferencialmente UTC;
- `sequence`: inteiro crescente iniciado em 1;
- `event_name`: nome permitido;
- `severity`: `INFO`, `WARN` ou `ERROR`;
- `run_id` e `squad`;
- `step_id`, `step_index`, `step_total`, `agent_id` quando aplicáveis;
- `attempt`: tentativa da etapa;
- `previous_event_sha256`: hash anterior ou `null` no primeiro evento;
- `event_sha256`: SHA-256 do JSON canônico sem esse campo.

Eventos de falha também contêm `step_id`, `agent_id`, `failure.cause_code`, `failure.cause_summary` e `failure.recovery_action`. Usar `run` e `runner` quando a falha não pertence a uma etapa ou agente de conteúdo. Não registrar tokens, senhas, chaves, corpos de API, URLs assinadas, conteúdo pessoal ou stack traces não sanitizados.

## Ciclo mínimo

1. `run.started` após criar o diretório do run.
2. `step.started` antes de uma etapa executável.
3. `checkpoint.waiting` antes de aguardar o usuário e `checkpoint.resumed` somente após resposta explícita.
4. `step.completed` após validar output e veto.
5. `handoff.completed` entre etapas.
6. `run.completed`, `run.failed` ou `run.aborted` como último evento.

O primeiro evento deve ser `run.started`; nenhum registro pode ser anexado depois do evento terminal. Toda conclusão, falha ou retomada de etapa/checkpoint deve possuir seu evento inicial correspondente na mesma tentativa.

Falhas intermediárias usam `validation.failed`, `veto.failed` ou `step.failed`. Uma nova tentativa exige `retry.scheduled`; publicação em estado incerto nunca é repetida automaticamente.

## Métricas derivadas

- duração do run: primeiro ao último evento;
- duração da etapa: `step.started` até `step.completed` ou `step.failed`, agrupada por tentativa; checkpoints usam `checkpoint.waiting` até `checkpoint.resumed`;
- falhas por agente: eventos de falha agrupados por `agent_id`;
- retomadas: total de `checkpoint.resumed`;
- integridade: JSON válido, sequência contínua, correlação uniforme, tempo não regressivo e cadeia SHA-256 íntegra.

Ausência de evento terminal significa `incomplete`, nunca sucesso. Ausência total em execução legada significa `legacy_unobserved`.

`step.completed` comprova somente que o runner encerrou a etapa local conforme seu contrato. Ele não comprova publicação, upload, entrega de mensagem ou qualquer outro efeito externo. Para esses efeitos, exigir o recibo específico da integração e reconciliá-lo com o run e o ledger idempotente.
