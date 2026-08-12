---
execution: inline
agent: reviewer
inputFile: squads/esoteric-social-content/output/instagram-content.md
outputFile: squads/esoteric-social-content/output/review-report.md
on_reject: 3
---

# Step 07: Revisão Final

## Context Loading

Load these files before executing:
- `squads/esoteric-social-content/output/instagram-content.md` — Copys do Instagram.
- `squads/esoteric-social-content/output/visual-assets.md` — Direcionamentos visuais da Designer.
- `squads/esoteric-social-content/pipeline/data/anti-patterns.md` — Regras do que não deve ser feito.
- `squads/esoteric-social-content/pipeline/data/quality-criteria.md` — Regras de ouro da qualidade.

## Instructions

### Process
1. Avalie todos os arquivos gerados contra os critérios de qualidade do squad (retenção, limites de palavras, regras de CTAs).
2. Avalie o tom e a estética sugeridos para garantir aderência ao nicho esotérico e estoico.
3. Atribua uma nota de 0 a 10.
4. Se houver falhas críticas ou nota menor que 8, o status deve ser "Reprovado" e o feedback deve ser claro o suficiente para Iago ou Diana corrigirem.

## Output Format

The output MUST follow this exact structure:
```yaml
review_report:
  resultado: "Aprovado" | "Reprovado"
  nota: 0-10
  feedback_detalhado:
    - problema: "..."
      regra_violada: "..."
      sugestao_correcao: "..."
```

## Output Example

```yaml
review_report:
  resultado: "Reprovado"
  nota: 6
  feedback_detalhado:
    - problema: "O slide 2 tem 80 palavras, bloco muito denso."
      regra_violada: "Máximo de 50 palavras por slide de carrossel."
      sugestao_correcao: "Transformar o texto do slide 2 em duas frases curtas ou dividir o conteúdo com o slide 3."
```

## Veto Conditions

Reject and redo if ANY of these are true:
1. Você forneceu feedback "sanduíche" inútil em vez de pontuar a regra exata violada.
2. Você aprovou conteúdo com falhas óbvias nos limites de palavras.

## Quality Criteria

- [ ] O relatório é prático e fácil para os agentes criadores lerem e corrigirem.
- [ ] A decisão de aprovar ou reprovar é clara e inequívoca.
- [ ] A formatação YAML foi rigidamente seguida.
