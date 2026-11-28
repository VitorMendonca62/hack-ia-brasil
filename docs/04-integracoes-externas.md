# 04 — Integrações externas

Os endpoints do backend estão no `AGENTS.md`.

## OpenAI
- **SDK:** `openai`, usado só em `backend/llm.py`.
- **Funções:** `gerar_json(prompt, schema)` e `gerar_json_async(prompt, schema)`, com Responses API (`responses.parse`, `text_format=schema`). Devolvem um `dict` e lançam `ErroLLM` quando falham.
- **`.env`, na raiz:**

  | Variável | Uso |
  |---|---|
  | `OPENAI_API_KEY` | Chave (https://platform.openai.com/api-keys). Nunca commitar |
  | `OPENAI_MODEL` | Modelo dos agentes e da síntese |
  | `DEMO_CACHE` | `1` = ler de `data/cache/` em vez de chamar o modelo |

- **Temperatura:** não é passada, porque alguns modelos de raciocínio não aceitam o parâmetro.

## Transcrição (task C4)
- `POST /transcricao` → `audio.transcriptions.create` com `language="pt"`.
- O áudio de exemplo fica em `data/audio/exemplo.mp3` (Gabi).
- Antes de tudo, teste se o `audio/webm` do navegador é aceito.

## Fora do escopo (pitch)
Integração com prontuários reais (MV, Tasy, AGHU) via HL7 FHIR.
