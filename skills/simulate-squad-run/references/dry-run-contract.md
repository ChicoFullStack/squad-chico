# Contrato de dry-run

## Limite de segurança

O simulador é um interpretador estrutural, não um runner alternativo. Ele pode ler apenas `pipeline.yaml`, os arquivos Markdown das etapas e `squad-party.csv`. Ele não carrega agentes, skills operacionais, memória, `.env` ou credenciais.

Durante a simulação são proibidos:

1. despacho de agentes ou subagentes;
2. execução de comandos e scripts citados nas etapas;
3. acesso à rede ou a APIs;
4. publicação, upload ou escrita em plataformas externas;
5. escrita em qualquer árvore operacional do projeto.

## Semântica

- `run_id` é sempre `dry-run-0001` e os horários são uma sequência lógica iniciada em `2000-01-01T00:00:00Z`.
- Checkpoints são autoaprovados com uma resposta sintética e recebem recibo próprio. Checkpoints `decision: approval` materializam um YAML vinculado ao SHA-256 do input simulado.
- Etapas de agente são simuladas sem carregar a persona; o recibo registra `agent_dispatch: blocked`.
- Cada transição entre etapas gera um handoff lógico com estados `delivering` e `working` no histórico.
- A execução gera `events.jsonl` no contrato operacional real: correlação por run/etapa/agente, sequência, timestamps lógicos e cadeia SHA-256. Checkpoints geram `waiting` e `resumed`; a simulação termina em `run.completed`.
- Outputs de checkpoints recebem apenas o `run_id`. Outputs executáveis também recebem a versão `vN`, seguindo o grupo de saída do runner.
- Entradas são resolvidas pela tabela de artefatos produzidos durante a própria simulação.
- A publicação produz somente um recibo `blocked_by_dry_run`, sem ID, URL ou tentativa externa.
- `externalActions` no frontmatter declara efeitos `script_execution`, `network` e `publication`; a detecção textual existe apenas como fallback para etapas legadas.

## Resultado mínimo

`simulation-report.json` contém versão do schema, squad, status, contagens de etapas, eventos, checkpoints e handoffs, ordem das etapas, mapa de artefatos, ações bloqueadas e contadores de efeitos externos. O resultado é válido somente quando todas as etapas terminam, todos os outputs e recibos existem e os cinco contadores de efeitos permanecem zero.

Os contadores medem ações solicitadas pelo pipeline dentro da simulação. O processo Python que inicia o simulador não entra em `subprocesses`; por construção, o próprio simulador não importa clientes de rede nem o módulo `subprocess`. A detecção textual de ações serve para auditoria e pode não reconhecer toda redação possível — a barreira de segurança é a ausência de qualquer mecanismo que execute essas instruções.

Os caminhos registrados no relatório são relativos à raiz da simulação para manter o resultado determinístico e impedir vazamento do ambiente local.
