# Hack IA Brasil - Saúde

Quatro agentes de IA (clínico, enfermagem, farmácia e nutrição) leem o prontuário de um paciente internado. Um sintetizador junta os achados em alertas e escreve um rascunho da nota de passagem de plantão no formato I-PASS. Cada achado cita o trecho literal do registro de onde saiu.

## Como rodar

Precisa de Python 3.11+ e Node 20+. Use dois terminais, ambos abertos na raiz do repositório.

### Terminal 1: backend (http://localhost:8000)

Linux/Mac:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
cp .env.example .env
cd backend
uvicorn main:app --reload
```

Windows (PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
copy .env.example .env
cd backend
uvicorn main:app --reload
```

A documentação interativa fica em http://localhost:8000/docs.

### Terminal 2: frontend (http://localhost:5173)

Os comandos são os mesmos no Linux, no Mac e no Windows:

```bash
cd frontend
npm install
npm run dev
```

## Variáveis de ambiente

Ficam no arquivo `.env`, na raiz do repositório. Use o `.env.example` como modelo.

| Variável | Para que serve |
|---|---|
| `OPENAI_API_KEY` | chave da API da OpenAI (https://platform.openai.com/api-keys) |
| `OPENAI_MODEL` | nome do modelo da OpenAI usado pelos agentes e pela síntese |

## APIs e modelos usados

- OpenAI, chamada pelo SDK `openai` (em `backend/llm.py`), com saída estruturada (Responses API).

## Estrutura

```
backend/
  main.py           A  app, CORS e routers
  contrato.py       A  modelos Pydantic do contrato
  prontuario.py     A  pacientes, registros e trecho_existe
  llm.py            B  chamada à OpenAI
  agentes.py        B  agentes por especialidade
  prompts/          B  um prompt por agente
  sintese.py        C  alertas e nota I-PASS
  transcricao.py    C  áudio para texto
data/
  pacientes/        A  prontuários de exemplo
  mocks/            B  achados de exemplo
  cache/
  audio/
frontend/src/
  api.js            A  uma função por endpoint
  App.jsx           A  layout
  Prontuario.jsx    A  registros por dia
  estilos.css       A
  PainelEquipe.jsx  B
  Alerta.jsx        B
  NotaPassagem.jsx  C
  Ditar.jsx         C
docs/                  submissão e pitch
```

## Endpoints

| Método | Rota | Resposta |
|---|---|---|
| GET | `/pacientes` | lista de pacientes |
| GET | `/pacientes/{id}/prontuario` | `{paciente, registros}` |
| POST | `/pacientes/{id}/registros` | registro criado (fica só em memória) |
| POST | `/pacientes/{id}/agentes/{agente}` | `{agente, achados}` |
| POST | `/pacientes/{id}/sintese` | `{alertas, nota}` |
| POST | `/transcricao` | `{texto}` (upload no campo `audio`) |

## Documentação e Spec-Driven Development (SDD)

### Documentação técnica

| Documento | Consulte quando... |
|---|---|
| [`docs/01-visao-geral-arquitetura.md`](docs/01-visao-geral-arquitetura.md) | precisar entender o fluxo prontuário → agentes → síntese, as camadas ou os donos. |
| [`docs/02-regras-de-negocio.md`](docs/02-regras-de-negocio.md) | for mexer em fontes, gravidade, alertas, nota I-PASS, ditado ou no caso da demo. |
| [`docs/03-modelos-de-dominio.md`](docs/03-modelos-de-dominio.md) | for tocar em `backend/contrato.py`. |
| [`docs/04-integracoes-externas.md`](docs/04-integracoes-externas.md) | for mexer em rotas, `api.js`, OpenAI ou transcrição. |

> A fonte de verdade é o código. Este README é só um resumo. Guia para agentes de IA: [`AGENTS.md`](AGENTS.md).

### Como trabalhar com SDD

Antes de implementar uma tarefa não trivial, escreve-se um **plano técnico** que liga cada decisão às regras de `docs/`.

1. **Escreva a tarefa** em `specs/<feature-id>/tasks.txt`: o que precisa ser feito e por quê.
2. **Gere o plano** com a skill [`code-planner`](.agents/skills/code-planner/SKILL.md). Ela produz `specs/<feature-id>/tasks.md`. Se houver ambiguidade, o plano sai com `status: blocked` e uma seção **Perguntas em Aberto**.
3. **Revise o plano** com quem consome o seu contrato (ex.: C revisa o plano de B).
4. **Implemente** com a skill [`code-implementer`](.agents/skills/code-implementer/SKILL.md).
5. **Revise** com a skill [`code-reviewer`](.agents/skills/code-reviewer/SKILL.md) antes de commit/PR.
6. **(Opcional) Abra o PR** com a skill [`open-pull-request`](.agents/skills/open-pull-request/SKILL.md), só quando pedido.
7. **Atualize o `CHANGELOG.md`** se mudou o contrato.

**Convenções:**

- `specs/` é **versionado**, com uma pasta por parte: `sdd-001` A · `sdd-002` B · `sdd-003` C · `sdd-004` D · `sdd-005` E.
- Nenhuma decisão entra no plano sem citar uma seção de `docs/01-04`.
- Latência, custo de tokens, paralelismo dos agentes e validação das fontes são **critérios de aceitação implícitos**.
- Mudanças no contrato seguem o §6 do `AGENTS.md`: avisar o time, atualizar os mocks e o `api.js` e registrar no `CHANGELOG.md`.
- Trabalhe em branch e abra PR; não faça push direto na `main`.
