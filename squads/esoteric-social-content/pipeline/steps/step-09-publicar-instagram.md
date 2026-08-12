---
execution: inline
agent: publisher
externalActions:
  - network
  - publication
inputFile: squads/esoteric-social-content/output/publication-approval.yaml
outputFile: squads/esoteric-social-content/output/publication-result.json
---

# Step 09: Publicar no Instagram

## Context Loading

Load these files before executing:
- `squads/esoteric-social-content/output/instagram-content.md` — Conteúdo vinculado ao fingerprint.
- `squads/esoteric-social-content/output/visual-assets.md` — Contrato visual aprovado.
- `squads/esoteric-social-content/output/quality-report.json` — Gate determinístico em escopo de publicação.
- `squads/esoteric-social-content/output/review-report.md` — Revisão editorial aprovada.
- `squads/esoteric-social-content/output/publication-approval.yaml` — Aprovação final vinculada à revisão.

Contexto: O usuário já revisou e aprovou as imagens e a legenda final (textos) do carrossel gerados na pasta de output deste run do pipeline.

Sua tarefa:
1. Verifique os cinco artefatos de contexto e a ordem dos JPEGs. Não publique se qualquer gate estiver ausente ou divergente.
2. Obtenha do usuário um arquivo temporário com uma URL HTTPS pública para cada JPEG; não abra túnel nem faça upload implícito.
3. Execute `instagram-publisher` sem `.env` para gerar `publication-preview.json`.
4. Apresente ordem, tamanho da legenda, fingerprint, chave de idempotência e token do preview. Aguarde uma nova confirmação explícita para este preview exato.
5. Somente após confirmação, execute com `--publish`, `--confirm`, o ledger estável `squads/esoteric-social-content/_memory/publication-ledger.json` e `.env`. Nunca use um ledger diferente por run.
6. Salve o recibo técnico em `publication-result.json`. Nunca registre tokens, URLs assinadas ou corpos brutos da API.
7. Em `duplicate_blocked`, retorne o recibo anterior. Em estado `uncertain`, pare e solicite reconciliação manual; não tente novamente.
