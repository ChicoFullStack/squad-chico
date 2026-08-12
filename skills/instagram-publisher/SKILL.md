---
name: instagram-publisher
description: Safely preview and publish approved Instagram carousels through the Graph API. Validates deterministic quality, reviewer approval, content-bound final approval, public image URLs, explicit confirmation, and a local idempotency ledger before any network call. Use only after content and images are final; use preview mode to inspect readiness without credentials, network, containers, or publication.
metadata:
  opensquad:
    type: script
    version: "2.0.0"
    script:
      path: scripts/publish.js
      runtime: node
      invoke: "node {skill_path}/scripts/publish.js --content \"{content}\" --images \"{images}\" --quality-report \"{quality_report}\" --review \"{review}\" --approval \"{approval}\""
    env:
      - INSTAGRAM_ACCESS_TOKEN
      - INSTAGRAM_USER_ID
      - INSTAGRAM_GRAPH_VERSION
---

# Instagram Publisher

Tratar publicação como operação irreversível. O modo padrão é um preview offline e não lê credenciais.

## Pré-requisitos

- Node `22.22.0` e `npm ci` em `skills/instagram-publisher/scripts`.
- Relatório `evaluate-content-quality` com `scope: publication` e `passed: true`.
- Revisão `Aprovado` vinculada ao `quality_fingerprint` atual.
- Aprovação final vinculada ao SHA-256 da revisão.
- De duas a dez imagens JPEG locais e o mesmo número de URLs HTTPS públicas.

A API da Meta busca a mídia por URL pública. Hospedar as imagens é uma etapa externa separada; esta skill não abre túnel local nem faz upload implícito.

## Gerar preview seguro

Preparar um arquivo JSON temporário com as URLs, sem registrá-lo no Git:

```json
{"urls":["https://.../slide_01.jpg","https://.../slide_02.jpg"]}
```

Executar sem `.env`:

```powershell
node skills/instagram-publisher/scripts/publish.js `
  --content <instagram-content.md> `
  --images "<slide_01.jpg>,<slide_02.jpg>" `
  --quality-report <quality-report.json> `
  --review <review-report.md> `
  --approval <publication-approval.yaml> `
  --image-urls-file <urls.json> `
  --result <publication-preview.json>
```

Sem URLs, o preview continua offline mas retorna `preview_only` e não gera confirmação. Com URLs válidas, retorna `ready_for_confirmation` e um `confirmation_token` vinculado ao conteúdo, imagens e URLs exatos.

## Publicar

Apresentar ao usuário o preview, a ordem das imagens, o tamanho da legenda e a chave de idempotência. Somente após confirmação explícita, repetir o comando com:

```powershell
node --env-file=.env skills/instagram-publisher/scripts/publish.js <argumentos-do-preview> `
  --publish `
  --confirm <confirmation_token> `
  --ledger <publication-ledger.json> `
  --result <publication-result.json>
```

Definir `INSTAGRAM_GRAPH_VERSION` conscientemente após conferir a versão suportada pela documentação da Meta; não há versão silenciosa padrão.

## Estados de segurança

- `duplicate_blocked`: a chave já foi publicada; retornar o recibo anterior sem rede.
- `uncertain`: houve falha após registrar a intenção; não repetir automaticamente.
- `LEDGER_LOCKED`: outra tentativa está ativa; não executar em paralelo.
- `*_MISMATCH`: conteúdo, imagens, revisão ou aprovação mudaram; refazer avaliação e aprovação.

O ledger e o resultado podem conter IDs técnicos e permalink, mas nunca tokens, URLs assinadas ou corpos brutos de erro da API.

Usar um único ledger persistente por conta/ambiente. O ledger protege apenas publicações realizadas por este fluxo; postagens externas ou um ledger removido exigem reconciliação manual no Instagram antes de tentar novamente.

`--dry-run` foi removido porque criava containers remotos. Preview é o único modo seguro sem publicação.

## Validar

```powershell
npm test --prefix skills/instagram-publisher/scripts
npm audit --prefix skills/instagram-publisher/scripts --audit-level=high
```
