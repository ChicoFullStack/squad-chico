---
task: "Pesquisa e Geração de Estratégia"
order: 1
input: |
  - research-focus: O tema definido pelo usuário e o horizonte de tempo.
output: |
  - strategy_summary: Contexto da pesquisa base.
  - angles: 5 ganchos com diferentes apelos emocionais e direcionamentos para o texto.
---

# Pesquisa e Estratégia

Esta tarefa pesquisa o tema focado, cruza-o com a dor do público de desenvolvimento pessoal e cria 5 ganchos distintos baseados no esoterismo/estoicismo, criando a base estratégica do conteúdo.

## Processo

1. **Investigar o tema**: Baseado no foco pedido pelo usuário (ex: ansiedade e prosperidade), busque na web ou em seu conhecimento de base os principais conceitos esotéricos ou estoicos aplicáveis (ex: Amor Fati, Leis Herméticas).
2. **Definir o conflito**: Identifique a dor/problema que o público está enfrentando com relação a esse tema.
3. **Formular os Ganchos (Angles)**: Crie 5 ganchos altamente impactantes, curtos e provocativos que unam o tema à dor, servindo como primeira linha de um texto ou roteiro.
4. **Propor a Direção**: Para cada gancho, adicione uma frase explicando qual será a solução mística apresentada no corpo do texto.

## Output Format

```yaml
estrategia:
  tema_central: "..."
  dor_do_publico: "..."
  conceito_ancora: "..."
ganchos:
  - id: 1
    titulo: "..."
    direcao_do_conteudo: "..."
  - id: 2
    titulo: "..."
    direcao_do_conteudo: "..."
  - id: 3
    titulo: "..."
    direcao_do_conteudo: "..."
  - id: 4
    titulo: "..."
    direcao_do_conteudo: "..."
  - id: 5
    titulo: "..."
    direcao_do_conteudo: "..."
```

## Output Example

> Use as quality reference, not as rigid template.

```yaml
estrategia:
  tema_central: "Estagnação financeira e Lei da Atração"
  dor_do_publico: "O usuário se sente preso no mesmo ciclo de dívidas e escassez, sentindo que o universo não o ajuda."
  conceito_ancora: "A vibração da carência (Pedir por desespero afasta o desejo)."
ganchos:
  - id: 1
    titulo: "Você está bloqueando seu dinheiro sem saber"
    direcao_do_conteudo: "Explicar como o desespero cria uma assinatura energética repulsiva."
  - id: 2
    titulo: "O universo não ouve suas palavras, ele escuta sua vibração"
    direcao_do_conteudo: "Mostrar por que afirmações não funcionam se a pessoa não sentir gratidão antecipada."
  - id: 3
    titulo: "Pare de implorar por mudança e faça isso hoje"
    direcao_do_conteudo: "Focar em soltar o controle (desapego hermético) para manifestar."
  - id: 4
    titulo: "A dura verdade estoica sobre o seu dinheiro"
    direcao_do_conteudo: "Você colhe o que semeia não só em ações, mas na frequência dos pensamentos (Amor Fati)."
  - id: 5
    titulo: "O sintoma oculto de que sua energia financeira está trancada"
    direcao_do_conteudo: "Apontar o hábito de reclamar das contas como a âncora da estagnação."
```

## Quality Criteria

- [ ] Foram produzidos 5 ganchos completamente diferentes.
- [ ] O tom dos ganchos evita clichês de positividade tóxica.
- [ ] Há um claro problema (dor) a ser resolvido.

## Veto Conditions

Reject and redo if ANY are true:
1. Os ganchos soam como dicas de produtividade mundana em vez de desenvolvimento profundo/esotérico.
2. A pesquisa do tema principal não está conectada a nenhuma dor real do público.
