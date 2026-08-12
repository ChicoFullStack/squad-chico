---
execution: inline
agent: reviewer
inputFile: squads/esoteric-social-content/output/visual-assets.md
outputFile:
  - squads/esoteric-social-content/output/quality-report.json
  - squads/esoteric-social-content/output/review-report.md
on_reject: 3
---

# Step 07: Revisão Final

## Context Loading

Load these files before executing:
- `squads/esoteric-social-content/output/instagram-content.md` — Copys do Instagram.
- `squads/esoteric-social-content/output/visual-assets.md` — Direcionamentos visuais da Designer.
- `squads/esoteric-social-content/output/content-approval.yaml` — Aprovação dos textos.
- `squads/esoteric-social-content/pipeline/data/anti-patterns.md` — Regras do que não deve ser feito.
- `squads/esoteric-social-content/pipeline/data/quality-criteria.md` — Regras de ouro da qualidade.

## Instructions

### Process
1. Execute `skills/evaluate-content-quality/scripts/evaluate_content.py` com o conteúdo, `visual-assets.md`, a pasta `images`, `--output` apontando para `quality-report.json` desta run e `--fail-on none`.
2. Leia o JSON gerado. Se `passed` não for `true` ou `scope` não for `publication`, o resultado editorial deve ser `Reprovado`.
3. Avalie tom, retenção, coerência e estética; a avaliação humana pode reprovar mesmo quando as regras determinísticas passam.
4. Atribua nota de 0 a 10. Nota menor que 8 deve ser `Reprovado`.
5. Copie exatamente `input_fingerprint` do relatório para `quality_fingerprint` no relatório editorial.
6. Calcule o SHA-256 dos bytes de `quality-report.json` e registre-o em `quality_report_sha256`.

## Output Format

The output MUST follow this exact structure:
```yaml
review_report:
  resultado: "Aprovado" | "Reprovado"
  nota: 0-10
  quality_fingerprint: "sha256 de quality-report.json.input_fingerprint"
  quality_report_sha256: "sha256 dos bytes de quality-report.json"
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
  quality_fingerprint: "0123456789abcdef..."
  quality_report_sha256: "abcdef0123456789..."
  feedback_detalhado:
    - problema: "O slide 2 tem 80 palavras, bloco muito denso."
      regra_violada: "Máximo de 50 palavras por slide de carrossel."
      sugestao_correcao: "Transformar o texto do slide 2 em duas frases curtas ou dividir o conteúdo com o slide 3."
```

## Veto Conditions

Reject and redo if ANY of these are true:
1. Você forneceu feedback "sanduíche" inútil em vez de pontuar a regra exata violada.
2. Você aprovou conteúdo com falhas óbvias nos limites de palavras.
3. Você aprovou quando `quality-report.json.passed` não é `true`.
4. `quality_fingerprint` não coincide exatamente com o relatório determinístico.
5. `quality_report_sha256` não coincide com os bytes do relatório determinístico.

## Quality Criteria

- [ ] O relatório é prático e fácil para os agentes criadores lerem e corrigirem.
- [ ] A decisão de aprovar ou reprovar é clara e inequívoca.
- [ ] A formatação YAML foi rigidamente seguida.
