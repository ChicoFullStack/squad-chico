# Roadmap de melhoria do Squad Chico

## Norte técnico

Entregar mudanças pequenas, verificáveis e reversíveis. Uma nova skill só deve existir quando representar um fluxo recorrente do projeto, tiver entradas e saídas claras e puder ser validada sem publicar conteúdo nem depender de segredos reais.

## Estado atual

### 1. Baseline e segurança — concluído

- Repositório Git inicializado e segredos excluídos do versionamento.
- `.env.example` disponível sem credenciais reais.
- Skill `opensquad-doctor` para estrutura, segurança e saúde operacional.
- Critério: nenhum finding `high` no doctor.

### 2. Contratos do squad — concluído

- Skill `validate-pipeline-contracts` para grafo, checkpoints, agentes, inputs e outputs.
- Pipeline principal corrigido e validado.
- Critério: zero erros de contrato.

### 3. Gates e testes — concluído

- Skill `run-quality-gates` com perfis `fast` e `full`.
- Vitest para parser, estado e store do dashboard.
- Playwright para API, WebSocket, interface, atualização ao vivo e snapshot visual.
- E2E isolado em fixtures, sem alterar `squads/*/state.json` real.
- Auditoria de dependências de alta severidade no perfil `full`.
- Critério: perfis `fast` e `full` verdes.

## Próximas fases

### 4. Performance e arquitetura do dashboard — concluído

- Phaser separado do shell React com `lazy`, `Suspense`, fallback e boundary de erro.
- Chunks explícitos para Phaser, React e código da aplicação.
- JavaScript inicial reduzido de 1.702.029 para 203.802 bytes.
- Orçamento de bundle raw/gzip, total, assets e backups integrado ao quality gate.
- Hidratação tardia protegida por teste E2E de condição de corrida.
- Critério alcançado: carga inicial dentro de 225 KB raw e 75 KB gzip, sem regressão E2E.

### 5. Integração contínua — próxima

- Executar o perfil `fast` em cada mudança e o `full` antes de merge/release.
- Publicar relatórios de falha do Playwright como artefatos, sem incluir `.env` ou estado real.
- Fixar versão de Node e política de atualização de dependências.
- Critério: uma mudança com contrato, teste ou build quebrado não pode ser integrada.

### 6. Simulação segura do pipeline

- Criar a skill `simulate-squad-run` somente após definir o contrato de dry-run.
- Simular handoffs, checkpoints e arquivos de saída em uma área temporária.
- Proibir chamadas de publicação durante a simulação.
- Critério: executar os nove passos do pipeline e verificar seus artefatos sem Instagram nem credenciais.

### 7. Qualidade de conteúdo e publicação

- Criar avaliações determinísticas para estrutura, tom, fontes, acessibilidade e dimensões.
- Adicionar idempotência, preview e confirmação explícita à publicação.
- Registrar resultado técnico da publicação sem armazenar tokens.
- Critério: conteúdo reprovado não alcança publicação; reexecução não cria postagem duplicada.

### 8. Observabilidade e operação

- Padronizar eventos de execução, correlação por run e retenção de logs.
- Medir duração por etapa, falhas por agente e retomadas após checkpoint.
- Definir runbook de falha e recuperação.
- Critério: toda falha deve indicar etapa, agente, causa provável e ação segura de recuperação.

## Ordem de execução

1. CI dos gates existentes.
2. Skill de simulação do pipeline.
3. Avaliações de conteúdo e proteção da publicação.
4. Observabilidade e runbooks.

Cada fase termina com o perfil `full` verde e um commit próprio.
