# 03 — Modelos de domínio

O **contrato v1 congelado** está no `AGENTS.md` e é implementado em `backend/contrato.py` (A). Este documento não repete o contrato, para não haver duas versões.

## Schemas internos do modelo (fora do contrato)
São modelos Pydantic que existem só para a saída estruturada da OpenAI. Ficam no arquivo de quem usa, e não no `contrato.py`.

| Schema | Onde | Campos |
|---|---|---|
| Resposta do agente | `agentes.py` (B) | `achados: [{titulo, gravidade, explicacao, acao_sugerida, fontes}]`, sem `id` e sem `agente` |
| Grupos da síntese | `sintese.py` (C) | `grupos: [{titulo, gravidade, achado_ids}]` |
| Nota | `sintese.py` (C) | `{gravidade_geral, resumo, acoes: [{texto, alerta_id}], contingencias}` |
| Resolvidos | `sintese.py` (C) | `resolvidos: [{alerta_id, registro_id}]` |

Regras da saída estrita da OpenAI: o schema é sempre um `BaseModel`; todos os campos são obrigatórios (sem default); listas vão embrulhadas num campo.
