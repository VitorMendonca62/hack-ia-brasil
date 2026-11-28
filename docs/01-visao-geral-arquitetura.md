# 01 — Visão Geral da Arquitetura

## 1. Propósito
Quatro agentes de IA revisam o prontuário inteiro de um paciente internado, cruzando disciplinas e dias. Um sintetizador transforma os achados em **alertas com prova**, em que cada um aponta o trecho de onde saiu, e num **rascunho de nota de passagem I-PASS**.

## 2. Componentes

```
┌──────────── Frontend (React 19 + Vite, JSX) ────────────┐
│ App.jsx                                                 │
│  ├ Prontuario.jsx      registros agrupados por dia      │
│  ├ PainelEquipe.jsx    dispara os 4 agentes → síntese   │
│  │   └ Alerta.jsx      clique destaca as fontes         │
│  ├ NotaPassagem.jsx    nota I-PASS (rascunho)           │
│  └ Ditar.jsx           grava áudio → transcrição        │
│ api.js  (uma função por endpoint)                       │
└───────────────────────────┬─────────────────────────────┘
                            │ HTTP/JSON
┌──────────── Backend (FastAPI) — main.py ────────────────┐
│ prontuario.py   GET /pacientes, GET .../prontuario,     │
│                 POST .../registros, trecho_existe()     │
│ agentes.py      POST .../agentes/{agente}               │
│                   prompt + prontuário → llm.gerar_json  │
│                   → valida fontes → RespostaAgente      │
│ sintese.py      POST .../sintese {achados}              │
│                   → alertas + NotaIPASS                 │
│ transcricao.py  POST /transcricao (áudio → texto)       │
│ llm.py          gerar_json(prompt, schema) → Gemini     │
│ contrato.py     modelos Pydantic                        │
└───────────────────────────┬─────────────────────────────┘
                            ▼
                Google Gemini (google-genai)
```

## 3. Camadas e donos

| Camada | Arquivos | Dono | Pode | Não pode |
|---|---|---|---|---|
| Contrato | `contrato.py` | A | definir modelos | ter lógica |
| Dados/prontuário | `prontuario.py`, `data/pacientes/` | A | ler e gravar registros, validar trechos | chamar o LLM |
| LLM | `llm.py` | B | falar com o Gemini | conhecer HTTP ou regras clínicas |
| Agentes | `agentes.py`, `prompts/` | B | montar o prompt, chamar o `llm`, validar fontes | gerar a nota |
| Síntese | `sintese.py` | C | cruzar, priorizar e escrever a I-PASS | chamar o Gemini fora do `llm.py` |
| Transcrição | `transcricao.py`, `Ditar.jsx` | C/E | áudio → texto | gravar como `assinado` |
| Frontend | `frontend/src/` | A/B/C | exibir e chamar o `api.js` | ter chave de LLM ou decidir regra clínica |

## 4. Fluxos principais

**4.1 Abrir o prontuário (A):** `App.jsx` → `listarPacientes()` → `buscarProntuario(id)` → `Prontuario.jsx` agrupa os registros por `dia`.

**4.2 Revisão da equipe (B → C):**
1. `PainelEquipe.jsx` chama `rodarAgente(id, agente)` para os 4 agentes, em paralelo (`Promise.all`).
2. Cada chamada de `agentes.py` monta o prompt (`prompts/<agente>.md` + prontuário com os `registro_id`), chama `llm.gerar_json(prompt, RespostaAgente)` e remove as fontes que não passam em `trecho_existe()`. O achado que fica sem fonte é descartado.
3. O painel junta todos os achados e chama `gerarSintese(id, achados)`.
4. `sintese.py` devolve `{alertas, nota}`. Clicar num `Alerta.jsx` destaca os registros e trechos das `fontes`.

**4.3 Ditado (C/E):** `Ditar.jsx` grava o áudio → `transcrever(audio)` → `{texto}` → `criarRegistro(id, {tipo: "evolucao", ..., status: "rascunho"})` → a revisão roda de novo.

## 5. Mocks
- `agentes.py` lê `data/mocks/achados.json` até `llm.gerar_json` ficar pronto.
- `sintese.py` devolve `RESPOSTA_FIXA` até a síntese real ficar pronta.
- `transcricao.py` devolve um texto fixo.

O mock continua como **fallback** se o Gemini falhar durante a demo.

## 6. Por que 4 agentes e não um só
- Cada agente tem um prompt focado na sua disciplina, o que reduz o que passa despercebido.
- As 4 chamadas rodam em paralelo, então a latência é a do agente mais lento.
- A autoria de cada achado fica clara, e o **sintetizador é quem cruza** as disciplinas (ex.: um alerta com `agentes: ["clinico", "farmacia"]`).
