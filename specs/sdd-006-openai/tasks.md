# Plano: Task 001, integração com a API da OpenAI

Referência: `specs/sdd-006-openai/tasks.txt`. Versões instaladas hoje: `langgraph 1.2.24`, `langchain-core 1.8.5`, `fastapi 0.165.0`, `pydantic-settings 2.16.3`.

## Decisões de design

1. **Grafo montado sob demanda, não no import.** Hoje `workflow.py` compila o grafo no import (`graph = build_graph()`). O `ChatOpenAI` falha ao ser criado sem chave, então montar o grafo no import derrubaria a API inteira quando a chave faltasse. O grafo passa a ser obtido por `get_graph()` (com cache), usado na rota via `Depends`.
2. **Injeção do LLM.** `build_graph(llm)` recebe o modelo como parâmetro. Em produção, `get_graph()` usa `get_llm()`. Nos testes, `app.dependency_overrides[get_graph]` injeta um grafo com LLM falso, sem rede.
3. **Chave e modelo obrigatórios, sem default no código.** `OPENAI_API_KEY` e `OPENAI_MODEL` sem valor padrão. Se faltar qualquer um, `/chat` responde 503. Assim nenhum nome de modelo fica fixo no código.
4. **Erros do provedor tratados num lugar só.** `app/llm.py` define a exceção `LLMIndisponivel`. Um exception handler no `main.py` converte as falhas em resposta HTTP com mensagem genérica, sem detalhes internos nem a chave.

| Situação | Status | Mensagem |
|---|---|---|
| Chave ou modelo não configurados | 503 | "LLM não configurado" |
| Chave inválida (`openai.AuthenticationError`) | 502 | "Falha ao autenticar com o provedor de LLM" |
| Rate limit (`openai.RateLimitError`) | 503 | "Provedor de LLM sobrecarregado, tente novamente" |
| Timeout (`openai.APITimeoutError`) | 504 | "Provedor de LLM não respondeu a tempo" |
| Outros `openai.APIError` | 502 | "Erro no provedor de LLM" |

## Passos

### 1. Dependência
- `uv add langchain-openai` (traz o SDK `openai` junto).

### 2. Configuração: `backend/app/config.py`, `backend/.env.example`
- Adicionar em `Settings`:
  - `openai_api_key: SecretStr | None = None`
  - `openai_model: str | None = None`
  - `openai_temperature: float = 0`
  - `openai_timeout_seconds: float = 30`
  - `openai_max_retries: int = 2`
- `.env.example`: `OPENAI_API_KEY=` e `OPENAI_MODEL=` vazios, mais os opcionais com os defaults.

### 3. Cliente: novo `backend/app/llm.py`
- `class LLMIndisponivel(Exception)`, com `status_code` e `detail`.
- `get_llm() -> ChatOpenAI`, com `@lru_cache`:
  - sem chave ou modelo → `raise LLMIndisponivel(503, "LLM não configurado")`;
  - senão, cria `ChatOpenAI(model=..., api_key=..., temperature=..., timeout=..., max_retries=...)`.
- `traduzir_erro(exc) -> LLMIndisponivel`: mapeia as exceções do `openai` conforme a tabela.
- Único arquivo do projeto que importa `langchain_openai`/`openai`.

### 4. Prompt: novo `backend/app/prompts.py`
- `SYSTEM_PROMPT = "..."`: texto curto e genérico (o conteúdo de domínio fica para outra task).

### 5. Grafo: `backend/app/graph/workflow.py`
- `build_graph(llm: BaseChatModel)`: o nó `responder` vira `async`, monta `[SystemMessage(SYSTEM_PROMPT), *state["messages"]]`, chama `await llm.ainvoke(...)` e devolve `{"messages": [resposta]}`.
  - Envolve a chamada em `try/except openai.APIError` → `raise traduzir_erro(exc)`.
- `get_graph()` com `@lru_cache`: `return build_graph(get_llm())`.
- Remover a variável global `graph` e atualizar `app/graph/__init__.py`.

### 6. API: `backend/app/main.py`
- `POST /chat` recebe `graph = Depends(get_graph)`. O contrato `{ message } → { reply }` não muda.
- `@app.exception_handler(LLMIndisponivel)` → `JSONResponse(status_code, {"detail": ...})`.
- Nenhum log com o conteúdo da chave ou do `Settings`.

### 7. Testes: `backend/tests/`
- `conftest.py`: fixture `client_com_llm(respostas)` que faz override de `get_graph` com `build_graph(FakeListChatModel(responses=[...]))` e limpa o override ao final.
- Casos:
  - sucesso: `/chat` devolve o texto do fake;
  - o prompt de sistema é enviado como primeira mensagem (fake que registra as mensagens recebidas);
  - sem chave: `Settings` sem `OPENAI_API_KEY` → 503 (limpar o cache de `get_llm`/`get_graph` na fixture);
  - erro do provedor: fake que levanta `openai.RateLimitError` → 503, `openai.AuthenticationError` → 502, `openai.APITimeoutError` → 504;
  - a resposta de erro não contém a chave configurada.
- `/health` continua passando sem chave.

### 8. Documentação: `README.md`
- Seção "Configurando a OpenAI": variáveis, onde gerar a chave, que o `.env` não é versionado.
- Tabela de endpoints: incluir os códigos de erro de `/chat`.

## Checagens

```bash
cd backend && uv run pytest && uv run ruff check . && uv run ruff format --check .
```

Teste manual: com uma chave real no `backend/.env`, `POST /chat` devolve texto do modelo e o frontend exibe a resposta. Sem a chave, `/chat` responde 503 e `/health` responde 200.

## Riscos

- **Nomes de exceção do SDK `openai`**: confirmar na versão instalada antes de mapear (`AuthenticationError`, `RateLimitError`, `APITimeoutError`, `APIError`).
- **Cache de `get_llm`/`get_graph` nos testes**: o `lru_cache` precisa ser limpo entre testes que mudam o `Settings`, senão um teste contamina o outro.
- **`max_retries` + `timeout`**: com os defaults, uma falha pode levar até cerca de 90 s antes de virar 504. Se isso atrapalhar o frontend, reduzir.

## Perguntas em aberto

1. Qual modelo o time vai usar em `OPENAI_MODEL`? (Só vai no `.env`, não no código.)
2. Os códigos HTTP da tabela estão bons, ou o frontend prefere um único código (ex.: 503) para todo erro de LLM?
3. Qual deve ser o texto do prompt de sistema por enquanto?
