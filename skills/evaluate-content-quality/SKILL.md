---
name: evaluate-content-quality
description: Deterministically evaluate Instagram carousel content and publication assets for structure, word limits, CTA count, declared tone, prohibited language, source metadata, accessibility text, JPEG count and 1080x1350 dimensions. Produces a machine-readable quality report and content fingerprint. Use after generating social content, after rendering images, before reviewer approval, and before any Instagram preview or publication.
metadata:
  opensquad:
    type: script
    version: "1.0.0"
    script:
      path: scripts/evaluate_content.py
      runtime: python
      dependencies:
        - PyYAML==6.0.2
        - Pillow==11.2.1
      invoke: "python {skill_path}/scripts/evaluate_content.py --content \"{content}\" --visual-assets \"{visual_assets}\" --images-dir \"{images_dir}\" --output \"{output}\""
---

# Evaluate Content Quality

Executar regras objetivas sem rede, agentes ou publicação. Não usar o resultado como substituto da revisão editorial; exigir ambos antes de publicar.

## Executar

Instalar `requirements-dev.txt` e executar a partir da raiz do projeto.

Avaliação textual:

```powershell
python skills/evaluate-content-quality/scripts/evaluate_content.py --content <instagram-content.md>
```

Avaliação pronta para publicação:

```powershell
python skills/evaluate-content-quality/scripts/evaluate_content.py `
  --content <instagram-content.md> `
  --visual-assets <visual-assets.md> `
  --images-dir <images> `
  --output <quality-report.json> `
  --fail-on error
```

O processo retorna `2` quando o nível selecionado em `--fail-on` reprova. O padrão é `error`. Usar `--format markdown` somente para leitura humana; o publisher consome JSON.

## Interpretar

- `passed: true`: nenhuma regra de erro falhou.
- `scope: content`: somente texto foi avaliado; não autoriza publicação.
- `scope: publication`: texto, especificação visual e imagens foram avaliados.
- `input_fingerprint`: SHA-256 determinístico do conteúdo e das imagens ordenadas.
- `normalized.caption`: legenda vinculada ao fingerprint.

Exigir `scope: publication`, `passed: true` e fingerprint atual antes de publicar. Corrigir a origem diante de erro; não editar o relatório.

Ler [quality-contract.md](references/quality-contract.md) ao mudar schema, regras ou integração com o publisher.

## Validar a skill

```powershell
python -m unittest discover -s skills/evaluate-content-quality/scripts/tests -v
python C:/Users/franc/.codex/skills/.system/skill-creator/scripts/quick_validate.py skills/evaluate-content-quality
```
