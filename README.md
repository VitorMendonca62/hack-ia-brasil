# Hack IA Brasil

Monorepo com:

- **`backend/`**: API em Python com [FastAPI](https://fastapi.tiangolo.com/) e [LangGraph](https://langchain-ai.github.io/langgraph/), gerenciada com [uv](https://docs.astral.sh/uv/).
- **`frontend/`**: app em React + TypeScript com [Vite](https://vite.dev/).

## Requisitos

- Python 3.11+ e `uv`
- Node.js 20+

## Backend

```bash
cd backend
cp .env.example .env
uv sync
uv run fastapi dev app/main.py   # http://localhost:8000 (docs em /docs)
```

Checagens:

```bash
uv run pytest
uv run ruff check .
uv run ruff format .
```

Estrutura:

```
backend/
├── app/
│   ├── main.py        # app FastAPI, CORS e rotas
│   ├── config.py      # configurações (pydantic-settings, lê .env)
│   ├── schemas.py     # modelos de request/response
│   ├── llm.py         # cliente da OpenAI (único lugar que o cria) e tradução de erros
│   ├── prompts.py     # carrega os prompts de backend/prompts/
│   ├── contrato.py    # modelos do contrato v1 (Paciente, Registro, Achado, Alerta, NotaIPASS)
│   ├── prontuario.py  # prontuário em memória (carrega data/pacientes/*.json) e rotas /pacientes
│   └── graph/
│       ├── state.py   # estado do grafo
│       └── workflow.py# definição e compilação do grafo LangGraph
└── tests/
```

O grafo tem um nó (`responder`) que manda a conversa para o modelo da OpenAI, com o prompt de `backend/prompts/clinico.md` como mensagem de sistema.

### Configurando a OpenAI

No `backend/.env`:

| Variável | Obrigatória | Padrão | O quê |
|---|---|---|---|
| `OPENAI_API_KEY` | sim | — | chave gerada em https://platform.openai.com/api-keys |
| `OPENAI_MODEL` | sim | — | nome do modelo (o time usa `gpt-6-luna`) |
| `OPENAI_TEMPERATURE` | não | `0` | |
| `OPENAI_TIMEOUT_SECONDS` | não | `30` | |
| `OPENAI_MAX_RETRIES` | não | `2` | |

O `.env` não é versionado: a chave fica só na sua máquina. Sem chave ou modelo, a API sobe normalmente e `/chat` responde 503. Os testes usam um LLM falso e não precisam de chave nem de internet.

## Frontend

```bash
cd frontend
cp .env.example .env
npm install
npm run dev     # http://localhost:5173
```

Checagens:

```bash
npm run lint
npm run build
```

A URL da API vem de `VITE_API_URL` (padrão `http://localhost:8000`). Todas as chamadas HTTP ficam em `src/api.ts`.

## Endpoints

| Método | Rota      | Descrição                                     |
|--------|-----------|-----------------------------------------------|
| GET    | `/health` | Health check                                  |
| POST   | `/chat`   | `{ "message": str }` → `{ "reply": str }` via grafo |
| GET    | `/pacientes` | Lista de `Paciente` |
| GET    | `/pacientes/{id}/prontuario` | `{ paciente, registros }` (404 se não existir) |
| POST   | `/pacientes/{id}/registros` | Registro sem `id` → `Registro` com id gerado (EV-4, PA-1...) |

Erros de `/chat` (corpo `{ "detail": str }`, sem detalhes internos):

| Situação | Status |
|---|---|
| Chave ou modelo não configurados | 503 |
| Chave inválida | 502 |
| Rate limit | 503 |
| Timeout | 504 |
| Outro erro do provedor | 502 |
