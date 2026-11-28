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
│   └── graph/
│       ├── state.py   # estado do grafo
│       └── workflow.py# definição e compilação do grafo LangGraph
└── tests/
```

O grafo atual é um exemplo com um único nó (`responder`) que ecoa a mensagem. Troque-o pelos nós que chamam o LLM escolhido.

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
