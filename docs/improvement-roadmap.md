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

### 5. Integração contínua — concluído

- Perfil `fast` executado em pushes e pull requests; `full` exigido em pull requests e `main`.
- Relatórios de falha do quality gate e Playwright preservados por sete dias.
- Node e Python fixados; instalações reproduzíveis por lockfile e cache npm.
- Skill `validate-ci-policy` protege permissões, triggers, pins, timeouts e artefatos.
- Contratos, testes, build e E2E formam checks de CI sem segredos ou publicação.
- Remote `ChicoFullStack/squad-chico` associado e primeiro push da `main` aprovado nos dois jobs em 12 de agosto de 2026.
- Primeira PR validada nos dois jobs; `main` exige PR, checks estritos, branch atualizada, conversas resolvidas e histórico linear.
- Force-push e exclusão da `main` estão bloqueados, com regras aplicadas também ao administrador.

### 6. Simulação segura do pipeline — concluído

- Skill `simulate-squad-run` baseada em um contrato explícito de dry-run.
- Nove passos, oito handoffs, quatro checkpoints, estados e nove outputs atuais simulados em área temporária.
- Agentes, subprocessos, rede, credenciais e publicação bloqueados por construção, com recibos auditáveis.
- Simulação integrada aos perfis `fast` e `full`, uma vez para cada squad descoberto.
- Critério alcançado: pipeline completo e artefatos verificados sem Instagram nem credenciais.

### 7. Qualidade de conteúdo e publicação — concluído

- Skill `evaluate-content-quality` valida estrutura, tom declarado, anti-patterns, fontes, acessibilidade e JPEGs 1080x1350.
- Fingerprint compartilhado entre Python e Node vincula conteúdo e imagens à revisão e às aprovações por SHA-256.
- Checkpoints de texto e publicação geram decisões imutáveis; o validador rejeita publisher sem aprovação, qualidade e revisão.
- Publisher v2 usa preview offline por padrão, confirmação exata, URLs públicas verificadas, lock e ledger idempotente.
- `localtunnel` e sua árvore vulnerável foram removidos; o pacote do publisher possui zero vulnerabilidades conhecidas de alta severidade.
- Recibos técnicos nunca armazenam tokens, URLs assinadas ou corpos brutos da API.
- Critério alcançado: conteúdo reprovado é bloqueado; duplicatas e tentativas incertas não são republicadas automaticamente.

### 8. Observabilidade e operação — concluído

- Skill `observe-squad-runs` emite e analisa eventos JSONL locais, sanitizados, correlacionados por run, etapa e agente.
- Sequência e cadeia SHA-256 detectam registros alterados, removidos ou reordenados; runs sem evento terminal nunca são tratados como sucesso.
- Métricas derivadas incluem duração do run e das etapas/checkpoints, falhas por agente e retomadas após checkpoint.
- Política versionada mantém logs locais por 30 dias e diagnósticos de CI por 7 dias; limpeza permanece somente auditiva e exige revisão humana.
- Dashboard aceita estados `failed` e `aborted` e apresenta o diagnóstico estruturado sem expor segredos.
- Runbook cobre input/output ausente, falha de agente, checkpoint interrompido, publicação incerta, log corrompido e retenção.
- Critério alcançado: eventos de falha exigem etapa, agente quando aplicável, causa provável e ação segura de recuperação.

## Estado do roadmap

As oito fases planejadas estão concluídas. Novas fases devem partir de métricas dos runs, incidentes observados ou objetivos de produto priorizados.

Cada fase termina com o perfil `full` verde e um commit próprio.
