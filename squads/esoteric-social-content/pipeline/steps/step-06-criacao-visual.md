---
execution: inline
agent: designer
externalActions:
  - script_execution
inputFile: squads/esoteric-social-content/output/content-approval.yaml
outputFile: squads/esoteric-social-content/output/visual-assets.md
---

# Step 06: Criação Visual

## Context Loading

Load these files before executing:
- squads/esoteric-social-content/output/instagram-content.md — Roteiros do Instagram contendo os textos dos slides.
- squads/esoteric-social-content/output/content-approval.yaml — Aprovação vinculada à versão atual dos textos.

## Instructions

### Process
1. Gere e salve `visual-assets.md` usando o contrato da task `design-assets.md`.
2. Execute o script Python `squads/esoteric-social-content/agents/designer/generate_images.py`.
3. Passe o arquivo `instagram-content.md` da pasta da run atual como primeiro argumento.
4. Passe a pasta `images` dentro do output da run atual como segundo argumento.
   Exemplo: python squads/esoteric-social-content/agents/designer/generate_images.py squads/esoteric-social-content/output/2026-08-11-233130/v1/instagram-content.md squads/esoteric-social-content/output/2026-08-11-233130/v1/images

## Quality Criteria

- [ ] O script rodou sem erros e gerou arquivos .jpg na subpasta de imagens.
- [ ] `visual-assets.md` descreve o conceito visual e a legibilidade de cada slide.
