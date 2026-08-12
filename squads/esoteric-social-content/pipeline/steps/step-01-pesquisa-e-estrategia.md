---
execution: subagent
agent: strategist
inputFile: squads/esoteric-social-content/output/research-focus.md
outputFile: squads/esoteric-social-content/output/strategy.md
model_tier: fast
---

# Step 01: Pesquisa e Estratégia

## Context Loading

Load these files before executing:
- `squads/esoteric-social-content/output/research-focus.md` — O foco definido pelo usuário (tema + horizonte de tempo).
- `squads/esoteric-social-content/pipeline/data/research-brief.md` — O resumo da pesquisa feita para o desenvolvimento do Squad.
- `squads/esoteric-social-content/pipeline/data/domain-framework.md` — O framework operacional para seguir durante o desenvolvimento da estratégia.

## Instructions

### Process
1. Analise o tema solicitado pelo usuário no arquivo `research-focus.md`.
2. Cruze a necessidade temática com as dores do público listadas no `research-brief.md`.
3. Desenvolva 5 ganchos estratégicos para criar impacto inicial.
4. Explique brevemente o direcionamento de roteiro para cada gancho (como ele resolve a dor sugerida).

## Output Format

The output MUST follow this exact structure:
```yaml
estrategia:
  tema_central: "..."
  dor_do_publico: "..."
  conceito_ancora: "..."
ganchos:
  - id: 1
    titulo: "..."
    direcao_do_conteudo: "..."
  - id: 2
    titulo: "..."
    direcao_do_conteudo: "..."
  - id: 3
    titulo: "..."
    direcao_do_conteudo: "..."
  - id: 4
    titulo: "..."
    direcao_do_conteudo: "..."
  - id: 5
    titulo: "..."
    direcao_do_conteudo: "..."
```

## Output Example

```yaml
estrategia:
  tema_central: "Prosperidade e Vibração"
  dor_do_publico: "Estagnação financeira crônica apesar de muito esforço"
  conceito_ancora: "Lei da Ressonância e Bloqueio Emocional"
ganchos:
  - id: 1
    titulo: "O verdadeiro motivo pelo qual você nunca atrai dinheiro"
    direcao_do_conteudo: "A vibração da carência cancela seus pedidos diários."
  - id: 2
    titulo: "Pare de visualizar riqueza e faça isso"
    direcao_do_conteudo: "Mostrar a importância de soltar o controle."
  - id: 3
    titulo: "O hábito número 1 que tranca o fluxo financeiro"
    direcao_do_conteudo: "Reclamar ativamente de pequenas despesas sinaliza escassez constante."
  - id: 4
    titulo: "Amor Fati e sua conta bancária"
    direcao_do_conteudo: "Como a aceitação radical das dívidas atuais é o primeiro passo para sair delas."
  - id: 5
    titulo: "Se a lei da atração não funciona pra você, ouça isso"
    direcao_do_conteudo: "O universo não entende palavras de desespero, entende frequências de confiança."
```

## Veto Conditions

Reject and redo if ANY of these are true:
1. Menos de 5 ganchos foram gerados.
2. Os ganchos soam como positividade tóxica ou dicas de life-coach em vez de conceitos esotéricos profundos.

## Quality Criteria

- [ ] Os ganchos despertam curiosidade no leitor imediatamente.
- [ ] O conceito âncora é fiel aos padrões observados na base esotérica.
- [ ] A dor do público é clara e realista.
