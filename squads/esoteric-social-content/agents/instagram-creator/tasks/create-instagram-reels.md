---
task: "Criar Roteiro para Instagram Reels"
order: 2
input: |
  - selected-angle: O gancho selecionado.
output: |
  - reels: Roteiro temporal para Reel de alto impacto.
---

# Criar Roteiro para Instagram Reels

Esta tarefa adapta o gancho estratégico em um roteiro hiper-otimizado para o Instagram Reels, com foco em retenção inicial.

## Processo

1. **Definir o Hook Temporal**: Os primeiros 3 segundos devem apresentar a dor de forma agressiva.
2. **Construir o Roteiro (Corpo)**: Desenvolver a explicação de 10 a 20 segundos de forma falada rápida, sem jargões desnecessários, indo direto ao conceito (Amor fati, vibração de atração).
3. **Instruções Visuais**: Insira b-rolls (vídeos de fundo) que correspondam ao clima sombrio/misterioso.
4. **Fechamento e Legenda**: Crie a frase final para gerar "Loop" no vídeo, ou que encaminhe o usuário para ler a legenda ("Leia a legenda para o passo a passo").

## Output Format

```yaml
instagram_reels:
  roteiro:
    - tempo: "0:00 - 0:03"
      visual: "..."
      fala: "..."
    - tempo: "0:03 - 0:15"
      visual: "..."
      fala: "..."
  legenda_do_post: "..."
```

## Output Example

> Use as quality reference, not as rigid template.

```yaml
instagram_reels:
  roteiro:
    - tempo: "0:00 - 0:03"
      visual: "B-roll do usuário olhando pensativo para a janela, cor dessaturada"
      fala: "Você acha que está bloqueado na vida, né? Preste muita atenção."
    - tempo: "0:03 - 0:12"
      visual: "B-roll de uma bússola girando ou fogo suave em câmera lenta"
      fala: "A verdade é que você está pedindo coisas grandes para o universo, mas tomando decisões pequenas todos os dias por medo de perder o pouco que tem."
    - tempo: "0:12 - 0:18"
      visual: "Texto na tela: 'Pare de vibrar na escassez', foco no rosto"
      fala: "A lei da atração não funciona com desespero. Quer mudar o jogo? Vá ler a legenda agora."
  legenda_do_post: "O medo é a assinatura energética da escassez.\n\nEnquanto você vibrar no medo, você vai atrair situações assustadoras. O universo espelha o seu interior.\n\nPara quebrar isso hoje:\n1. Agradeça pelas coisas mínimas.\n2. Visualize seu objetivo, mas solte o resultado.\n\nSiga o perfil se você quer dominar a sua energia."
```

## Quality Criteria

- [ ] O roteiro tem uma quebra de padrão (mudança de visual) dentro dos primeiros 5 segundos.
- [ ] O áudio sugere um tom misterioso e direto.
- [ ] O roteiro possui menos de 60 segundos de tempo falado estimado (max 150 palavras).

## Veto Conditions

Reject and redo if ANY are true:
1. Começar o roteiro com cumprimentos ("Oi gente").
2. Texto da fala muito coloquial que tire a autoridade da marca.
