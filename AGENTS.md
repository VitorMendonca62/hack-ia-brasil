# AGENTS.md — Hack IA Brasil (Saúde)

> Fonte de verdade para agentes de IA e para o time.
> Em caso de divergência entre este arquivo e o código, **o código prevalece**: corrija este arquivo.

Quatro agentes de IA (clínico, enfermagem, farmácia e nutrição) leem o prontuário de um paciente internado. Um sintetizador junta os achados em alertas e escreve um rascunho da nota de passagem de plantão no formato **I-PASS**. **Cada achado cita o trecho literal do registro de onde saiu.**

---

## 1. Comandos do Projeto

Rode tudo a partir da **raiz do repositório**, salvo quando indicado.

| Comando | Descrição | Quando usar |
|---|---|---|
| `python3 -m venv .venv && source .venv/bin/activate` | Cria e ativa o ambiente virtual (Windows: `.venv\Scripts\Activate.ps1`). | Primeira vez. |
| `pip install -r backend/requirements.txt` | Instala as dependências do backend. | Primeira vez ou após mudar `requirements.txt`. |
| `cp .env.example .env` | Cria o `.env` na raiz (preencha `GEMINI_API_KEY` e `GEMINI_MODEL`). | Primeira vez. **Nunca commitar o `.env`.** |
| `cd backend && uvicorn main:app --reload` | Sobe a API em `http://localhost:8000` (docs em `/docs`). | Desenvolvimento. |
| `python -m compileall -q backend` | Checagem mínima de sintaxe do backend. | Antes de commit/PR. |
| `cd backend && pytest` | Roda os testes do backend (quando houver `backend/tests/`). | Antes de commit/PR. |
| `cd frontend && npm install` | Instala as dependências do frontend. | Primeira vez ou após mudar `package.json`. |
| `cd frontend && npm run dev` | Sobe o frontend em `http://localhost:5173`. | Desenvolvimento. |
| `cd frontend && npm run lint` | Lint do frontend (oxlint). | Antes de commit/PR. |
| `cd frontend && npm run build` | Build de produção (Vite). | Antes de PR e antes da demo. |

> Ainda não há `pytest` nem lint de Python no `requirements.txt`. Se alguém adicionar, atualize esta tabela.

---

## 2. Arquitetura e Padrões

Backend FastAPI com **um módulo por responsabilidade**, cada um com o seu `APIRouter` registrado em `main.py`. O frontend é React (JSX) com Vite e **uma função por endpoint** em `api.js`. O LLM é o **Google Gemini**, via `google-genai`, chamado **só** em `backend/llm.py`.

```
Frontend (React/JSX)
  App.jsx ─ Prontuario.jsx            (linha do tempo por dia)
          └ PainelEquipe.jsx ─ Alerta.jsx
                 │  1. POST /pacientes/{id}/agentes/{agente}  × 4 (em paralelo no front)
                 │  2. POST /pacientes/{id}/sintese  {achados}
                 └ NotaPassagem.jsx · Ditar.jsx
                          │ HTTP/JSON  (api.js)
Backend (FastAPI)  main.py
  prontuario.py  pacientes, registros, trecho_existe()
  agentes.py     1 agente por chamada → llm.gerar_json() → valida fontes
  sintese.py     achados → alertas + NotaIPASS
  transcricao.py áudio → texto
  llm.py         ÚNICO ponto de chamada ao Gemini
  contrato.py    todos os modelos Pydantic (o contrato do time)
```

| Padrão | Onde | Por quê |
|---|---|---|
| Módulo = router + lógica | `backend/*.py` | Cada parte (A, B, C) tem arquivos próprios, o que gera pouco conflito. |
| Contrato único | `backend/contrato.py` | É o que liga as partes, e todos importam dele. |
| Saída estruturada | `llm.gerar_json(prompt, schema)` | O agente devolve JSON validado por Pydantic, nunca texto livre. |
| Validação de fonte por código | `prontuario.trecho_existe()` | A regra "sem fonte, sem achado" não depende do prompt. |
| Mocks primeiro | `data/mocks/achados.json`, `sintese.RESPOSTA_FIXA` | O front funciona antes de o LLM estar pronto. |
| Uma função por endpoint | `frontend/src/api.js` | Os componentes nunca chamam `fetch` direto. |

Detalhes: [`docs/01-visao-geral-arquitetura.md`](docs/01-visao-geral-arquitetura.md).

---

## 3. Princípios de Decisão

- **Código prevalece sobre documentação.**
- **Sem fonte, sem achado:** todo `Achado` traz `fontes: [{registro_id, trecho}]`, e cada `trecho` precisa passar em `prontuario.trecho_existe()`. Um achado sem nenhuma fonte válida é descartado antes de sair da API.
- **A demo manda:** na dúvida, escolha o que garante o roteiro da demo (ver `README.md` e `docs/02 §6`).
- **IA rascunha, médico assina:** registros gerados por IA entram com `status="rascunho"`.
- **Mock até o real funcionar:** não quebre o mock de uma rota antes de a versão real estar pronta.

### Atualização de documentação

| Tipo de alteração | Atualizar |
|---|---|
| Rota nova ou payload alterado | `README.md` (Endpoints), `docs/04`, `frontend/src/api.js` |
| Campo novo ou alterado em `contrato.py` | `docs/03`, `CHANGELOG.md` |
| Regra de alerta, gravidade, validação ou I-PASS | `docs/02` |
| Módulo novo, troca de dono ou mudança de fluxo | `docs/01`, este arquivo, `README.md` (Estrutura) |
| Troca de modelo ou provedor de LLM | `docs/04`, `.env.example`, `README.md` |

---

## 4. Estrutura de Pastas

```
hack-ia-brasil/
├── backend/
│   ├── main.py           A  app, CORS e routers
│   ├── contrato.py       A  modelos Pydantic do contrato
│   ├── prontuario.py     A  pacientes, registros e trecho_existe
│   ├── llm.py            B  chamada ao Gemini
│   ├── agentes.py        B  agentes por especialidade
│   ├── prompts/          B  um .md por agente
│   ├── sintese.py        C  alertas e nota I-PASS
│   ├── transcricao.py    C  áudio para texto
│   └── requirements.txt
├── data/
│   ├── pacientes/        A  prontuários sintéticos (leito3.json, leito5.json)
│   ├── mocks/            B  achados de exemplo
│   ├── cache/               respostas do LLM em cache (não versionar conteúdo sensível)
│   └── audio/
├── frontend/src/
│   ├── api.js            A  uma função por endpoint
│   ├── App.jsx           A  layout
│   ├── Prontuario.jsx    A  registros por dia
│   ├── estilos.css       A
│   ├── PainelEquipe.jsx  B
│   ├── Alerta.jsx        B
│   ├── NotaPassagem.jsx  C
│   └── Ditar.jsx         C
├── docs/
│   ├── 01-visao-geral-arquitetura.md
│   ├── 02-regras-de-negocio.md
│   ├── 03-modelos-de-dominio.md
│   ├── 04-integracoes-externas.md
│   ├── pitch.md          D
│   └── submissao.md      D
├── specs/
│   ├── tasks.txt
│   └── sdd-<NNN>-<slug>/{tasks.txt, tasks.md}
└── .agents/skills/
    ├── code-planner/SKILL.md
    ├── code-implementer/SKILL.md
    ├── code-reviewer/SKILL.md
    ├── hackia-architecture/SKILL.md
    └── open-pull-request/SKILL.md
```

A primeira linha de cada arquivo de código diz o dono (`# dono: A`, `// dono: B`). Ao mexer no arquivo de outra parte, avise o dono.

---

## 5. Convenções de Código

**Backend**
- Python 3.11+, FastAPI, Pydantic v2, `google-genai`, `python-dotenv`.
- Imports absolutos simples (`from contrato import ...`), porque o app roda de dentro de `backend/`.
- Nomes de domínio em português, `snake_case` em funções e variáveis e `PascalCase` em modelos.
- O Gemini é chamado **só** por `llm.gerar_json()`. Ninguém instancia `genai.Client` fora de `llm.py`.
- A chave é lida do `.env` na raiz (`GEMINI_API_KEY`). **Nunca a logue nem a devolva em resposta.**
- Caminhos de dados são relativos a `Path(__file__).parent.parent / "data"`.
- Use `HTTPException(404, ...)` para paciente ou agente inexistente.
- Se houver testes, eles não chamam o Gemini real: troque `llm.gerar_json` por um fake.

**Frontend**
- React 19 + Vite, componentes em `.jsx` com nomes em `PascalCase`, um componente por arquivo em `src/`.
- Chamadas HTTP passam só por `api.js`, e a URL base vem de `VITE_API_URL`.
- O frontend **nunca** tem chave de LLM.
- Lint com oxlint (`.oxlintrc.json`).

---

## 6. Fluxo Obrigatório para Mudar o Contrato

Contrato público = **tudo em `backend/contrato.py`** + **as rotas** (tabela "Endpoints" do `README.md`) + **as funções de `frontend/src/api.js`**.

1. Confirme a necessidade no código e em `docs/03` e `docs/04`.
2. **Avise o time no grupo antes de mudar.** Quem consome o modelo precisa saber.
3. Altere o `contrato.py` (a parte A é a dona e precisa revisar).
4. Atualize no mesmo commit os mocks (`data/mocks/`, `sintese.RESPOSTA_FIXA`) e o `api.js`.
5. Atualize `docs/03`, `docs/04` e a tabela de Endpoints do `README.md`.
6. Registre a mudança no `CHANGELOG.md` (uma linha basta).
7. Peça revisão de pelo menos uma pessoa da parte que consome o contrato.

> Tornar `fontes` opcional ou remover esse campo de `Achado`/`Alerta` é **proibido** (ver §10).

---

## 7. Instruções para Agentes de IA

**Autoria de commits:** os commits saem em nome da pessoa do time que está usando o agente. **Não adicione `Co-Authored-By` nem nenhuma outra linha de atribuição a agentes de IA** nas mensagens de commit ou nos PRs.

**Formato de commit:** Conventional Commits (`feat:`, `fix:`, `docs:`, `style:`, `refactor:`, `test:`, `chore:`), opcionalmente com o escopo do módulo: `feat(agentes): ...`, `fix(prontuario): ...`.

**Comportamento geral**
- Nunca exponha, imprima ou commite segredos.
- Confirme regras no código antes de afirmar; cite arquivo e linha nas justificativas.
- Não invente dados clínicos fora de `data/pacientes/`. Os dados são **sintéticos**.
- Respeite o dono de cada arquivo (§4).

---

## 8. Fluxo de Trabalho com SDD

```
1. Escreva a tarefa em specs/<feature-id>/tasks.txt   (ou specs/tasks.txt para uma tarefa avulsa)
2. code-planner     → specs/<feature-id>/tasks.md  (10 seções)
                      ambiguidade → status: blocked + "Perguntas em Aberto"
3. Revise o plano com quem consome o seu contrato
4. code-implementer → código (+ testes quando aplicável), roda as checagens, indica o code-reviewer
5. code-reviewer    → git status/diff/log, lê arquivos, roda as checagens
                      → APROVADO ou AJUSTES NECESSARIOS
6. (Opcional) open-pull-request, só quando pedido
```

> Como várias pessoas trabalham em paralelo, **cada parte tem a sua pasta de spec**, com o seu `tasks.txt`, para evitar conflito num arquivo único: `sdd-001` A · `sdd-002` B · `sdd-003` C · `sdd-004` D · `sdd-005` E. Tarefas extras começam em `sdd-006`.
>
> `specs/` é versionado. Não use `docs/specs/` nem outro caminho.

---

## 9. Skills de Automação

| Skill | Quando usar |
|---|---|
| `code-planner` | Planejar qualquer tarefa não trivial, antes de codar. |
| `code-implementer` | Implementar a partir de `specs/<feature-id>/tasks.md` com `status: ready`. |
| `code-reviewer` | Fazer a revisão técnica antes de commit/PR. |
| `hackia-architecture` | Tirar dúvidas sobre onde criar arquivos, quem é o dono, fluxo agentes → síntese, contrato. |
| `open-pull-request` | **Só quando explicitamente invocada.** Cria o PR com `gh`. |

---

## 10. Proibições Globais

- Não versionar segredos (`GEMINI_API_KEY`, tokens, `.env`, certificados).
- Não chamar o LLM pelo frontend nem fora de `backend/llm.py`.
- Não usar dados reais de pacientes.
- Não devolver ao frontend achado ou alerta sem fonte que passe em `trecho_existe()`.
- Não gravar nota ou registro gerado por IA como `assinado`.
- Não usar o `README.md` como fonte de verdade de regras; confirme no código e em `docs/`.
- Não ignorar lint sem justificar.
- Não alterar o contrato sem seguir o §6.
- Não fazer `rm -rf`, `git reset --hard`, `git push -f` ou reescrita de histórico sem confirmação explícita.
- Não fazer push direto na `main`: use branch + PR.
- Não carregar `open-pull-request` automaticamente.

---

## 11. Dependências Externas

| Biblioteca/serviço | Versão | Uso | Onde |
|---|---|---|---|
| Python | 3.11+ | Backend | `backend/` |
| fastapi, uvicorn | sem pin | API HTTP | `backend/main.py` e routers |
| pydantic | v2 (via fastapi) | Contrato | `backend/contrato.py` |
| google-genai | sem pin | Chamada ao Gemini | `backend/llm.py` |
| python-dotenv | sem pin | Ler o `.env` da raiz | `backend/llm.py` |
| python-multipart | sem pin | Upload de áudio | `backend/transcricao.py` |
| Node.js | 20+ | Frontend | `frontend/` |
| react, react-dom | ^19.3 | Interface | `frontend/src/` |
| vite, @vitejs/plugin-react | ^8.4 / ^6.3 | Dev server e build | `frontend/vite.config.js` |
| oxlint | ^1.94 | Lint | `frontend/.oxlintrc.json` |

---

## 12. Contexto do Projeto

| Item | Valor |
|---|---|
| Repositório | `VitorMendonca62/hack-ia-brasil` |
| Parte A | `main.py`, `contrato.py`, `prontuario.py`, dados de pacientes, `api.js`, `App.jsx`, `Prontuario.jsx`, `estilos.css` |
| Parte B | `llm.py`, `agentes.py`, `prompts/`, mocks, `PainelEquipe.jsx`, `Alerta.jsx` |
| Parte C | `sintese.py`, `transcricao.py`, `NotaPassagem.jsx`, `Ditar.jsx` |
| Parte D (Gabi) | Design (Claude Design), negócio, validação, `docs/pitch.md`, `docs/submissao.md` |
| Parte E | Transcrição, depois do checkpoint (hoje `transcricao.py` e `Ditar.jsx` estão marcados como C; ver `specs/sdd-000-setup-sdd/tasks.md §8`) |
| LLM | Google Gemini (`GEMINI_MODEL` no `.env`), decidido em 2026-11-28 |
| Caso da demo | Leito 3: "Insulina mantida com o paciente em jejum para endoscopia" (Farmácia + Nutrição), ver `docs/02 §6` |
| Diferencial | Revisores de nota única (ex.: IA Auditora da Telepatía) olham uma nota por vez; aqui se cruzam disciplinas e dias do mesmo prontuário, sempre com prova. |
| Regra do contrato | Todo achado traz `{registro_id, trecho}`. Sem fonte, o achado não aparece. |
