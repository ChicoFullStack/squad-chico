# Contrato de diagnóstico

## Saída

O auditor retorna um objeto com:

- `schema_version`: versão do contrato.
- `generated_at`: instante UTC da auditoria.
- `project_root`: raiz analisada.
- `health`: estado `healthy`, `degraded` ou `critical`.
- `score`: pontuação indicativa entre 0 e 100.
- `summary`: contagem por severidade.
- `findings`: lista ordenada por severidade e identificador.

Cada achado contém `id`, `severity`, `category`, `title`, `evidence` e `remediation`.

## Severidades

- `critical`: impede execução confiável ou pode expor dados.
- `high`: contrato importante quebrado ou entrega sem proteção.
- `medium`: inconsistência operacional com impacto provável.
- `low`: dívida técnica ou higiene preventiva.

## Evolução de regras

Adicionar uma regra somente quando:

1. O problema puder ser provado por um artefato local.
2. A regra funcionar em mais de um projeto ou possuir uma condição de ativação explícita.
3. A evidência não depender de conteúdo secreto.
4. Houver ao menos um teste positivo ou negativo para a classe de problema.

Manter identificadores estáveis. Alterar a severidade sem alterar o identificador quando a semântica do achado continuar a mesma.
