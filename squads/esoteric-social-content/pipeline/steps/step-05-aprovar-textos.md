---
type: checkpoint
decision: approval
inputFile: squads/esoteric-social-content/output/instagram-content.md
outputFile: squads/esoteric-social-content/output/content-approval.yaml
on_reject: 3
---

# Step 05: Aprovar Textos

Contexto: Checagem antes de passar os roteiros para a Criação Visual.
Verifique o `instagram-content.md` produzido pelo agente redator.

Qualquer conteúdo aprovado aqui seguirá para a designer (Diana) para geração das orientações e prompts visuais.
Deseja aprovar e prosseguir? Ou precisa de alguma correção no texto de Iago?

A aprovação deve ser explícita e ficará vinculada ao SHA-256 do `instagram-content.md`. Uma rejeição retorna ao passo 03 e não produz artefato aprovado.
