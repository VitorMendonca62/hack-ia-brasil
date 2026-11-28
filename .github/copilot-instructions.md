# Instruções para Copilot e agentes — Hack IA Brasil

Leia o [`AGENTS.md`](../AGENTS.md) primeiro: ele é a fonte de verdade. Este arquivo resume o que mais importa ao sugerir código.

## Regras que nunca podem ser quebradas

1. **Sem fonte, sem achado.** Todo `Achado` e todo `Alerta` têm `fontes: list[Fonte]` com `{registro_id, trecho}`, e cada fonte precisa passar em `prontuario.trecho_existe(paciente_id, registro_id, trecho)`. Não sugira código que pule essa checagem.
2. **O LLM fica só no backend:** o Gemini é chamado apenas por `backend/llm.py` (`gerar_json`), e a chave `GEMINI_API_KEY` vem do `.env` na raiz. Nunca a coloque no frontend, em código ou em log.
3. **Só dados sintéticos**, em `data/pacientes/`.
4. **A IA rascunha e o médico assina:** registros gerados por IA saem com `status="rascunho"`.
5. **O contrato fica em `backend/contrato.py`.** Mudou? Atualize também os mocks, o `frontend/src/api.js` e os `docs/03` e `docs/04`.
6. **Commits sem atribuição a IA:** não adicione `Co-Authored-By` nem outra linha de atribuição a agentes.

## Onde cada coisa vive

- Rotas: cada módulo tem o seu `APIRouter`, registrado em `backend/main.py`.
- Prompts: `backend/prompts/<agente>.md` (clinico, enfermagem, farmacia, nutricao).
- Fluxo: o frontend chama os 4 agentes (`/pacientes/{id}/agentes/{agente}`) e depois a síntese (`/pacientes/{id}/sintese`).
- Frontend: um componente `.jsx` por arquivo em `frontend/src/`; HTTP só via `api.js`.
- A primeira linha de cada arquivo indica o dono (`# dono: A`). Respeite.

## Estilo

- Python: type hints, Pydantic v2, nomes em português.
- JS: React 19, oxlint (`npm run lint`).
- Commits: Conventional Commits (`feat:`, `fix:`, `docs:`, `test:`, `refactor:`, `chore:`, `style:`).
