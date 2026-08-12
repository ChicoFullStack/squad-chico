# Contrato de qualidade de conteúdo

## Schema de entrada

O bloco YAML de `instagram-content.md` deve conter:

```yaml
metadata:
  tom_de_voz: "misterioso-profundo"
  natureza: "reflexao"
  fontes: []
instagram_feed:
  slides:
    - numero: 1
      instrucao_visual: "..."
      texto_alternativo: "..."
      texto_imagem: "..."
      texto_legenda: ""
  legenda_do_post: "..."
  hashtags: ["#..."]
```

Tons aceitos: `inspirador-etereo`, `autoritario-estoico`, `misterioso-profundo`, `provocativo-disruptivo`, `educativo-pratico`, `descontraido-moderno`.

Naturezas aceitas: `reflexao`, `opiniao`, `educativo`. Conteúdo `educativo` exige ao menos uma fonte com `titulo` e URL HTTPS. A validação comprova a forma da referência, não sua veracidade.

## Regras bloqueantes

1. Quatro a seis slides numerados sequencialmente.
2. `texto_imagem` com uma a cinquenta palavras.
3. Instrução visual e texto alternativo distintos do texto exposto.
4. Texto alternativo entre 20 e 200 caracteres.
5. Exatamente uma ação de CTA no último slide.
6. Legenda entre 1 e 2200 caracteres.
7. Tom e natureza declarados; linguagem de anti-pattern proibida.
8. Para escopo de publicação, uma especificação visual legível e uma imagem JPEG 1080x1350 por slide.

## Fingerprint

Calcular SHA-256 sobre os bytes exatos do conteúdo, seguidos de cada imagem ordenada pelo nome. Separar os componentes com os marcadores binários `content\0` e `\0image\0{name}\0`. Qualquer alteração invalida aprovação, preview e chave de idempotência anteriores.

O relatório não consulta URLs, não executa código citado no conteúdo e não lê variáveis de ambiente.
