---
task: "Revisão e Quality Assurance"
order: 1
input: |
  - content: O conteúdo final (textos e orientações visuais).
output: |
  - review_report: Feedback rigoroso com nota e checklist, bloqueando se necessário.
---

# Revisão de Qualidade

Esta tarefa audita o conteúdo gerado em busca de erros de tom, lentidão na retenção e quebra de regras da marca. 

## Processo

1. **Auditoria de Retenção**: Avalie se o gancho é forte e se o conteúdo direto ao ponto sem enrolações.
2. **Auditoria de Tom**: O tom é esotérico/estoico? Ou parece um "coach corporativo"?
3. **Regra de CTA**: Verifique se há apenas um CTA claro.
4. **Veredito (Nota)**: Dê uma nota de 0 a 10. Se a nota for menor que 8, o conteúdo falhou e deve retornar com instruções claras de correção.
5. **Gate Determinístico**: Nunca aprove se `quality-report.json` falhar. Copie seu `input_fingerprint` para `quality_fingerprint` e registre o SHA-256 dos bytes do arquivo em `quality_report_sha256`.

## Output Format

```yaml
review_report:
  resultado: "Aprovado" | "Reprovado"
  nota: 0-10
  quality_fingerprint: "..."
  quality_report_sha256: "..."
  feedback_detalhado:
    - problema: "..."
      regra_violada: "..."
      sugestao_correcao: "..."
```

## Output Example

> Use as quality reference, not as rigid template.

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
    - problema: "O CTA final pede para curtir, salvar e compartilhar."
      regra_violada: "O CTA é inegociável: UMA única ação principal."
      sugestao_correcao: "Deixar apenas o pedido de SALVAMENTO."
```

## Quality Criteria

- [ ] O feedback cita a regra exata que foi violada.
- [ ] O processo de avaliação é binário (acima de 8 passa, abaixo reprova).
- [ ] O relatório é prático e fácil para os agentes criadores lerem e corrigirem.

## Veto Conditions

Reject and redo if ANY are true:
1. Fornecer feedback "sanduíche" inútil (elogiar para não ofender).
2. Aprovar algo que fere o limite de tamanho estabelecido para o formato.
