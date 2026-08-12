# Contrato canônico de pipeline

## Invariantes

1. `pipeline.yaml.steps` define uma sequência única de nomes de arquivos sem extensão.
2. Cada nome possui um arquivo em `pipeline/steps/{nome}.md` com frontmatter válido.
3. Uma etapa é um `type: checkpoint` ou declara `execution: inline|subagent` e `agent`.
4. Todo agente pertence ao `squad-party.csv` e seu arquivo possui frontmatter.
5. Toda task declarada por um agente existe no caminho direto relativo ao arquivo ou na pasta sidecar `agents/{agent-id}/`.
6. Todo `inputFile` situado em `squads/{squad}/output/` possui um produtor anterior.
7. Referências a outputs no bloco `Context Loading` também precisam de produtor anterior.
8. Checkpoints do frontmatter e a lista `checkpoints` do pipeline precisam coincidir.
9. `on_reject` aponta para uma etapa existente anterior à revisão.
10. Etapas de agente devem declarar `outputFile`; a ausência é permitida apenas quando a etapa realiza deliberadamente um efeito externo ou gera arquivos dinâmicos, devendo ser revisada como warning.
11. Efeitos externos usam `externalActions` com valores `network`, `publication` ou `script_execution`, permitindo bloqueio explícito no dry-run.

## Níveis

- `error`: grafo não executável ou contrato ausente.
- `warning`: comportamento possível, porém não verificável estaticamente.

## Artefatos implícitos

O validador considera apenas caminhos encontrados entre `## Context Loading` e o próximo título de nível 2. Exemplos e texto narrativo fora dessa seção não entram no grafo.
