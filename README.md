# Opensquad

Crie squads de agentes de IA que trabalham juntos — direto do seu IDE.

## Como Usar

Abra esta pasta no seu IDE e digite:

```
/opensquad
```

Isso abre o menu principal. De lá você pode criar squads, executá-los e mais.

Você também pode ser direto — descreva o que quer em linguagem natural:

```
/opensquad crie um squad para escrever posts no LinkedIn sobre IA
/opensquad execute o squad meu-squad
```

## Criar um Squad

Digite `/opensquad` e escolha "Criar squad" no menu, ou seja direto:

```
/opensquad crie um squad para [o que você precisa]
```

O Arquiteto fará algumas perguntas, projetará o squad e configurará tudo automaticamente.

## Executar um Squad

Digite `/opensquad` e escolha "Executar squad" no menu, ou seja direto:

```
/opensquad execute o squad <nome-do-squad>
```

O squad executa automaticamente, pausando apenas nos checkpoints de decisão.

## Escritório Virtual

O Escritório Virtual é uma interface visual 2D que mostra seus agentes trabalhando em tempo real.

**Passo 1 — Gere o dashboard** (no seu IDE):

```
/opensquad dashboard
```

**Passo 2 — Sirva localmente** (no terminal):

```bash
npx serve squads/<nome-do-squad>/dashboard
```

**Passo 3 —** Abra `http://localhost:3000` no seu navegador.

## Desenvolvimento e qualidade deste projeto

O dashboard versionado em `dashboard/` usa Vite, Vitest e Playwright. Os testes E2E sobem um servidor isolado e usam somente fixtures em `dashboard/e2e/fixtures/`; eles não alteram o estado real dos squads.

```powershell
cd dashboard
npm install
npm test
npm run build
npm run test:bundle
npm run test:e2e
```

Na raiz do projeto, execute a validação integrada antes de entregar mudanças:

```powershell
python skills/run-quality-gates/scripts/run_quality_gates.py . --profile fast
python skills/run-quality-gates/scripts/run_quality_gates.py . --profile full
```

O GitHub Actions executa esses perfis automaticamente. Consulte [Integração contínua](docs/continuous-integration.md) para gatilhos, segurança e diagnóstico.
Para diagnosticar runs, métricas e recuperação segura, consulte [Operação e diagnóstico](docs/operations.md).

---

# Opensquad (English)

Create AI squads that work together — right from your IDE.

## How to Use

Open this folder in your IDE and type:

```
/opensquad
```

This opens the main menu. From there you can create squads, run them, and more.

You can also be direct — describe what you want in plain language:

```
/opensquad create a squad for writing LinkedIn posts about AI
/opensquad run my-squad
```

## Create a Squad

Type `/opensquad` and choose "Create squad" from the menu, or be direct:

```
/opensquad create a squad for [what you need]
```

The Architect will ask a few questions, design the squad, and set everything up automatically.

## Run a Squad

Type `/opensquad` and choose "Run squad" from the menu, or be direct:

```
/opensquad run the <squad-name> squad
```

The squad runs automatically, pausing only at decision checkpoints.

## Virtual Office

The Virtual Office is a 2D visual interface that shows your agents working in real time.

**Step 1 — Generate the dashboard** (in your IDE):

```
/opensquad dashboard
```

**Step 2 — Serve it locally** (in terminal):

```bash
npx serve squads/<squad-name>/dashboard
```

**Step 3 —** Open `http://localhost:3000` in your browser.

## Development and quality for this project

The versioned dashboard in `dashboard/` uses Vite, Vitest, and Playwright. E2E tests start an isolated server and only use fixtures from `dashboard/e2e/fixtures/`; they do not modify real squad state.

```powershell
cd dashboard
npm install
npm test
npm run build
npm run test:bundle
npm run test:e2e
```

From the project root, run the integrated validation before delivering changes:

```powershell
python skills/run-quality-gates/scripts/run_quality_gates.py . --profile fast
python skills/run-quality-gates/scripts/run_quality_gates.py . --profile full
```

GitHub Actions runs these profiles automatically. See [Continuous integration](docs/continuous-integration.md) for triggers, security, and diagnostics.
For run diagnostics, metrics, and safe recovery, see [Operation and diagnostics](docs/operations.md).
