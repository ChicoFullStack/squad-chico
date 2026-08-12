---
execution: inline
agent: instagram-creator
format: instagram-feed
inputFile: squads/esoteric-social-content/output/strategy.md
outputFile: squads/esoteric-social-content/output/instagram-content.md
---

# Step 03: Criação de Conteúdo Instagram

## Context Loading

Load these files before executing:
- `squads/esoteric-social-content/output/strategy.md` — O foco e gancho aprovados na etapa anterior.
- `squads/esoteric-social-content/pipeline/data/output-examples.md` — Exemplos de alta qualidade para referência de formatação.
- `squads/esoteric-social-content/pipeline/data/tone-of-voice.md` — As diretrizes de tom da marca.

## Instructions

### Process
1. Peça ao usuário qual tom deve ser utilizado (ofereça as opções presentes no `tone-of-voice.md`).
2. Utilize o gancho selecionado da estratégia para formular 1 Roteiro de Carrossel (4-6 slides) E 1 Roteiro de Reels.
3. Para cada slide do carrossel, crie um texto de máximo 50 palavras e instrução de visual de fundo (foco escuro e místico).
4. Para o Reels, crie um roteiro temporal com a regra dos 3 segundos no hook.

## Output Format

The output MUST follow this exact structure:
```yaml
instagram_feed:
  slides:
    - numero: 1
      instrucao_visual: "..."
      texto_alternativo: "..."
      texto_imagem: "..."
      texto_legenda: "..."
  legenda_do_post: "..."
  hashtags: ["#...", "#..."]

instagram_reels:
  roteiro:
    - tempo: "0:00 - 0:03"
      visual: "..."
      fala: "..."
  legenda_do_post: "..."

metadata:
  tom_de_voz: "misterioso-profundo"
  natureza: "reflexao" | "opiniao" | "educativo"
  fontes:
    - titulo: "..."
      url: "https://..."
```

## Output Example

```yaml
instagram_feed:
  slides:
    - numero: 1
      instrucao_visual: "Fundo preto cósmico, texto prateado"
      texto_alternativo: "Constelação discreta sobre fundo preto com brilho prateado central."
      texto_imagem: "O motivo sombrio pelo qual você afasta dinheiro."
      texto_legenda: ""
    - numero: 2
      instrucao_visual: "Pessoa de costas em meio a fumaça"
      texto_alternativo: "Silhueta de costas cercada por fumaça escura e luz roxa suave."
      texto_imagem: "O universo sente o cheiro do medo."
      texto_legenda: ""
    - numero: 3
      instrucao_visual: "Fundo minimalista"
      texto_alternativo: "Símbolo dourado de expansão sobre fundo preto minimalista."
      texto_imagem: "Salve este post para lembrar de quebrar o padrão."
      texto_legenda: ""
  legenda_do_post: "Leia para entender como reprogramar a vibração...\n\n#esoterismo"
  hashtags: ["#leidaatração"]

metadata:
  tom_de_voz: "misterioso-profundo"
  natureza: "reflexao"
  fontes: []
```

## Veto Conditions

Reject and redo if ANY of these are true:
1. Foi excedido o limite de 50 palavras por slide.
2. O conteúdo usa gírias de "coach" incompatíveis com o nicho esotérico/estoico.
3. Algum slide não possui texto alternativo que descreva a composição visual.
4. Conteúdo educativo não declara ao menos uma fonte HTTPS.

## Quality Criteria

- [ ] O Carrossel incentiva a retenção usando transições que geram curiosidade.
- [ ] O Reel possui um Hook fortíssimo nos primeiros segundos.
- [ ] A formatação YAML foi rigidamente seguida.
