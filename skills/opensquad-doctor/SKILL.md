---
name: opensquad-doctor
description: Audit Opensquad projects without modifying them. Use when diagnosing project health, validating squads and pipelines, checking agent and skill wiring, investigating state or run inconsistencies, preparing a refactor, or verifying that a project is safe to commit and evolve.
---

# Opensquad Doctor

Diagnosticar a integridade estrutural e operacional de um workspace Opensquad com evidências reproduzíveis. Manter a auditoria somente leitura, salvo quando o usuário solicitar explicitamente a gravação do relatório.

## Executar a auditoria

1. Confirmar a raiz do projeto que contém `_opensquad/`, `skills/` e `squads/`.
2. Executar:

   ```powershell
   python skills/opensquad-doctor/scripts/audit_project.py .
   ```

3. Para integração com outras ferramentas, solicitar JSON:

   ```powershell
   python skills/opensquad-doctor/scripts/audit_project.py . --format json
   ```

4. Para gravar um relatório, usar `--output` somente após confirmar que uma escrita local faz parte da tarefa:

   ```powershell
   python skills/opensquad-doctor/scripts/audit_project.py . --format markdown --output opensquad-health.md
   ```

5. Tratar o código de saída como gate quando `--fail-on` for informado. Exemplo: `--fail-on high` retorna código 2 quando existir achado high ou critical.

## Interpretar resultados

- Corrigir `critical` antes de executar um pipeline.
- Corrigir `high` antes de integrar ou publicar.
- Planejar `medium` no ciclo atual.
- Tratar `low` como higiene e prevenção.
- Citar sempre o identificador e a evidência do achado; não inferir valores de segredos.

Ler [diagnostic-contract.md](references/diagnostic-contract.md) quando for necessário integrar o JSON, alterar severidades ou adicionar uma nova regra.

## Regras de segurança

- Não imprimir conteúdo de `.env`, tokens ou credenciais.
- Não corrigir arquivos automaticamente.
- Não instalar dependências durante a auditoria.
- Não considerar ausência de achados como prova de correção funcional.
- Validar mudanças no auditor executando:

  ```powershell
  python -m unittest discover -s skills/opensquad-doctor/scripts/tests -v
  ```
