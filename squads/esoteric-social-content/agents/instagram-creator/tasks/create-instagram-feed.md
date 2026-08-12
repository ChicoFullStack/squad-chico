---
task: "Criar Carrossel para Instagram"
order: 1
input: |
  - selected-angle: O gancho e direção selecionados pelo usuário no passo anterior.
output: |
  - carousel: Estrutura do carrossel dividida por slides, com indicação visual.
---

# Criar Carrossel para Instagram

Esta tarefa pega o gancho estratégico aprovado e o transforma em um carrossel escaneável, provocativo e focado em retenção para o feed do Instagram.

## Processo

1. **Estruturar os Slides**: Defina de 4 a 6 slides no total, incluindo capa e CTA.
2. **Aplicar a Regra da Ladeira**: O slide 1 foca 100% no gancho. O slide 2 constrói a narrativa (aprofundando a dor). O slide 3 e 4 trazem a revelação mística. 
3. **Refinar a Copy**: Reduza o texto. Se há uma frase longa, quebre-a em duas frases curtas ou use bullet points. Cada slide não pode ter mais de 50 palavras.
4. **Adicionar Instrução Visual**: Adicione uma instrução rápida em colchetes indicando qual é o mood da imagem que deverá compor o fundo (foco da Diana Design).
5. **Descrever Acessibilidade**: Adicione `texto_alternativo` entre 20 e 200 caracteres, descrevendo a composição visual sem repetir o texto da imagem.
6. **CTA Forte**: O último slide deve ter apenas UM call to action (ex: Salvar, Comentar, ou Clicar no Link).
7. **Declarar Proveniência**: Informe tom, natureza e fontes HTTPS. Conteúdo educativo exige ao menos uma fonte; reflexão e opinião podem usar lista vazia.

## Output Format

```yaml
instagram_feed:
  slides:
    - numero: 1
      instrucao_visual: "..."
      texto_alternativo: "..."
      texto_legenda: "..."
      texto_imagem: "..."
    - numero: 2
      instrucao_visual: "..."
      texto_legenda: "..."
      texto_imagem: "..."
  legenda_do_post: "..."
  hashtags: ["#...", "#..."]
metadata:
  tom_de_voz: "misterioso-profundo"
  natureza: "reflexao"
  fontes: []
```

## Output Example

> Use as quality reference, not as rigid template.

```yaml
instagram_feed:
  slides:
    - numero: 1
      instrucao_visual: "Fundo preto cósmico, constelação sutil"
      texto_alternativo: "Constelação prateada discreta sobre fundo preto com centro livre."
      texto_imagem: "Você está bloqueando seu dinheiro sem perceber."
      texto_legenda: ""
    - numero: 2
      instrucao_visual: "Imagem de pessoa olhando para o infinito, tom escuro"
      texto_alternativo: "Pessoa de costas diante de um horizonte escuro com brilho dourado distante."
      texto_imagem: "Você pede ao universo para sair das dívidas, mas age com medo todos os dias."
      texto_legenda: ""
    - numero: 3
      instrucao_visual: "Estátua estoica com contraste alto"
      texto_alternativo: "Busto de mármore estoico iluminado lateralmente contra fundo preto."
      texto_imagem: "A vibração do medo anula a vibração do desejo. O universo não escuta palavras, ele escuta frequências."
      texto_legenda: ""
    - numero: 4
      instrucao_visual: "Fundo minimalista com detalhes em ouro"
      texto_alternativo: "Três círculos dourados conectados sobre superfície preta minimalista."
      texto_imagem: "Para mudar isso:\n1. Agradeça antes de ter.\n2. Solte a necessidade de controle.\n3. Confie no fluxo invisível."
      texto_legenda: ""
    - numero: 5
      instrucao_visual: "Textura preta imersiva com texto dourado forte"
      texto_alternativo: "Portal dourado luminoso ao centro de uma textura preta profunda."
      texto_imagem: "Salve este post para lembrar de confiar no processo."
      texto_legenda: ""
  legenda_do_post: "A estagnação não é falta de sorte. É falta de alinhamento energético. Quando você muda internamente, a realidade material acompanha.\n\nVocê está pronto para quebrar esse ciclo?\n\nSalva esse post para se lembrar dessa regra de ouro."
  hashtags: ["#leidaatração", "#prosperidade", "#desenvolvimentopessoal", "#estoicismo", "#energia"]
metadata:
  tom_de_voz: "misterioso-profundo"
  natureza: "reflexao"
  fontes: []
```

## Quality Criteria

- [ ] A capa cumpre a promessa do gancho estratégico.
- [ ] O texto em cada imagem é extremamente curto e legível.
- [ ] A progressão entre os slides instiga o usuário a continuar deslizando.

## Veto Conditions

Reject and redo if ANY are true:
1. Mais de 50 palavras em um único slide.
2. Uso de múltiplos CTAs (ex: "Curta, comente e salve" no mesmo slide).
3. Ausência de texto alternativo, tom, natureza ou fontes quando obrigatórias.
