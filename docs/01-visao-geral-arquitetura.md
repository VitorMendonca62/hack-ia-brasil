# 01 — Visão geral da arquitetura

> O `AGENTS.md` é a referência principal (contrato, endpoints, donos, props). Este documento só explica o fluxo.

## 1. Fluxo da revisão

```
App (A) ── useRevisao (B, revisao.js)
              │ 1. 4 × POST /pacientes/{id}/agentes/{agente}   (em paralelo, Promise.allSettled)
              │       agentes.py → registros() → prompt → llm.gerar_json_async → trecho_existe → ids
              │ 2. POST /pacientes/{id}/sintese  {achados, alertas_anteriores?}
              │       sintese.py → agrupar (modelo) → alertas (código) → nota I-PASS (modelo)
              │                  → remove o rascunho anterior → grava o registro "passagem"
              ▼
App busca o prontuário de novo → Prontuario (A) mostra a NotaPassagem (C) no topo
Clique no Alerta (B) → fontesAtivas → Registro (A) marca os trechos e rola até eles
```

## 2. Ditado (task E, com o C)
`Ditar` (C) → `POST /transcricao` → `POST /pacientes/{id}/registros` (EV-4) → o App roda a revisão de novo → o alerta resolvido aparece com "Resolvido em EV-4", ou some.

## 3. Camadas
| Camada | Arquivos | Regra |
|---|---|---|
| Contrato | `backend/contrato.py` (A) | Congelado; só muda com o OK da Gabi e do A |
| Dados | `backend/prontuario.py` (A) | B e C só usam as funções compartilhadas, nunca leem os JSONs |
| LLM | `backend/llm.py` (B) | Único ponto de chamada à OpenAI |
| Agentes | `backend/agentes.py`, `prompts/` (B) | O modelo nunca gera ids; as fontes passam por `trecho_existe` |
| Síntese | `backend/sintese.py` (C) | O modelo agrupa; as fontes e os agentes do alerta são unidos em código |
| Front | `frontend/src/` | Props fixas, ver `AGENTS.md` |

## 4. Plano B
Com `DEMO_CACHE=1`, agentes e síntese leem de `data/cache/`, que guarda respostas reais do modelo. Se o checkpoint falhar, os cortes seguem a ordem do `AGENTS.md`.
