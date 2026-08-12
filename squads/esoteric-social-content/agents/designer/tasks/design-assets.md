---
task: "Geração de Recursos Visuais"
order: 1
input: |
  - roteiros: O conteúdo textual aprovado que requer recursos gráficos de acompanhamento.
output: |
  - assets: Especificações de design, prompts ou imagens geradas para compor o conteúdo.
---

# Geração de Recursos Visuais

Esta tarefa produz a base estética do post ou as orientações/prompts precisos para criação visual.

## Processo

1. **Análise do Requisito Visual**: Verifique no roteiro/carrossel quais foram as instruções dadas pelos redatores.
2. **Definição de Prompts/Estilo**: Crie descrições hiper-específicas de imagem. Inclua paleta de cores (dourado, roxo, preto), estilo (fotografia, 3D abstrato) e iluminação (dramática, baixo contraste).
3. **Validação de Legibilidade**: Especifique nas orientações que deve haver amplo espaço escuro ou liso (espaço negativo) para que os textos sejam legíveis.

## Output Format

```yaml
visual_assets:
  post_id: "..."
  prompts:
    - imagem_1: "..."
      foco_legibilidade: "..."
    - imagem_2: "..."
      foco_legibilidade: "..."
```

## Output Example

> Use as quality reference, not as rigid template.

```yaml
visual_assets:
  post_id: "carrossel_lei_atracao"
  prompts:
    - imagem_1: "Uma estátua de mármore iluminada por um feixe de luz dourado no escuro total. Estilo cinematográfico, alta resolução."
      foco_legibilidade: "Deixar o terço inferior completamente preto para o título."
    - imagem_2: "Galáxia giratória em tons de roxo profundo e azul marinho, minimalista, sem estrelas muito brilhantes que ofusquem o texto."
      foco_legibilidade: "Fundo central deve ser texturizado, mas liso."
```

## Quality Criteria

- [ ] As especificações seguem o padrão "dark mode" / esotérico.
- [ ] O espaço negativo para texto é explicitamente requisitado.
- [ ] O prompt é utilizável em ferramentas de geração visual (Midjourney, DALL-E).

## Veto Conditions

Reject and redo if ANY are true:
1. Prompts que pedem textos ou palavras escritas dentro da imagem.
2. Sugestão de estilos fotográficos coloridos, alegres e diurnos que quebram o tom místico.
