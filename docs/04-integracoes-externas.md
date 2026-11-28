# 04 — Integrações Externas

## 1. API HTTP do backend

Base local: `http://localhost:8000` (docs interativas em `/docs`). O CORS libera `http://localhost:5173`.

| Método | Rota | Corpo | Resposta | Função em `api.js` | Dono |
|---|---|---|---|---|---|
| GET | `/pacientes` | — | `list[Paciente]` | `listarPacientes()` | A |
| GET | `/pacientes/{id}/prontuario` | — | `Prontuario` | `buscarProntuario(id)` | A |
| POST | `/pacientes/{id}/registros` | `NovoRegistro` | `Registro` (só em memória) | `criarRegistro(id, registro)` | A |
| POST | `/pacientes/{id}/agentes/{agente}` | `{}` | `RespostaAgente` | `rodarAgente(id, agente)` | B |
| POST | `/pacientes/{id}/sintese` | `PedidoSintese` | `RespostaSintese` | `gerarSintese(id, achados)` | C |
| POST | `/transcricao` | multipart, campo `audio` | `Transcricao` | `transcrever(audio)` | C |

Erros: `404` para paciente ou agente inexistente. Quando o LLM falhar, devolva o mock (fallback) ou `502` com `detail`, nunca a mensagem crua do provedor.

## 2. LLM: Google Gemini
- **SDK:** `google-genai`, usado **só** em `backend/llm.py`.
- **Interface:** `gerar_json(prompt: str, schema) -> dict`, que pede saída JSON no formato do modelo Pydantic `schema`.
- **Variáveis** (no `.env` da raiz, lido por `python-dotenv`):

  | Variável | Uso |
  |---|---|
  | `GEMINI_API_KEY` | Chave (https://aistudio.google.com/apikey). **Nunca commitar.** |
  | `GEMINI_MODEL` | Modelo usado pelos agentes e pela síntese |

- **Cache:** `data/cache/` pode guardar as respostas por (paciente, agente, hash do prontuário), para a demo não depender da rede. Não versione o conteúdo do cache.
- **Falha:** se a chamada falhar, o agente cai no mock de `data/mocks/achados.json` e loga o erro.

## 3. Transcrição
- `POST /transcricao` recebe o áudio (`python-multipart`). Hoje devolve um texto fixo.
- Opções para a versão real (parte C/E): o próprio Gemini com entrada de áudio, ou a Web Speech API no navegador (que dispensa o backend).

## 4. Integração futura com prontuários reais (pitch, fora do escopo)
- Sistemas comuns no Brasil: MV, Tasy e AGHU (rede Ebserh).
- O caminho natural é **HL7 FHIR** (`Observation`, `MedicationRequest`, `DocumentReference`).
