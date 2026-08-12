# Performance do dashboard

## Baseline

Medição local de build de produção em 12 de agosto de 2026. O dashboard gerava um único chunk JavaScript porque `App.tsx` importava `PhaserGame` estaticamente.

| Métrica | Antes | Depois | Variação |
|:--|--:|--:|--:|
| JavaScript inicial raw | 1.702.029 B | 203.802 B | -88,0% |
| JavaScript inicial gzip | 406.680 B | 64.736 B | -84,1% |
| Assets públicos no build | 422.110 B | 211.055 B | -50,0% |
| Chunks JavaScript | 1 | 4 | carga segmentada |

O total de JavaScript continua próximo de 1,70 MB, pois Phaser permanece necessário para o escritório. A diferença é que seu chunk de 1.481.733 bytes é assíncrono: o shell, a lista de squads e o status podem aparecer antes de baixar e avaliar a engine 2D.

## Arquitetura de carregamento

1. O shell React inicia e conecta ao estado do squad.
2. `OfficePanel` carrega `PhaserGame` com `lazy` após a conexão.
3. Vite separa `react-vendor`, `phaser`, o wrapper do escritório e a entrada.
4. `PhaserGame` lê o estado atual do Zustand ao montar para não perder snapshots recebidos antes do chunk assíncrono.
5. Uma boundary exibe uma mensagem estável caso o chunk do escritório falhe.

## Orçamento automatizado

Os limites vivem em `dashboard/bundle-budget.json` e são verificados após o build por `npm run test:bundle`.

| Limite | Orçamento |
|:--|--:|
| JavaScript inicial raw | 225.000 B |
| JavaScript inicial gzip | 75.000 B |
| JavaScript total raw | 1.750.000 B |
| JavaScript total gzip | 430.000 B |
| Chunk Phaser raw | 1.550.000 B |
| Chunk Phaser gzip | 350.000 B |
| Assets estáticos | 250.000 B |
| Arquivos `.bak` no build | 0 |

O verificador percorre a closure de imports estáticos do entry no manifest do Vite. Imports dinâmicos não entram na carga inicial, mas continuam sujeitos aos limites de chunk e total.

## Validação

```powershell
cd dashboard
npm test
npm run build
npm run test:bundle
npm run test:e2e
```

O teste E2E bloqueia deliberadamente o download do módulo Phaser, seleciona o squad e então libera o chunk. Isso protege a hidratação do estado contra regressões de ordem de carregamento.
