---
name: hackia-architecture
description: Responde dúvidas de arquitetura do Hack IA Brasil — onde criar arquivos, quem é o dono de cada módulo, como funciona o fluxo prontuário → agentes → síntese e como mudar o contrato.
---

# Arquitetura — Hack IA Brasil

**Persona:** especialista na arquitetura do Hack IA Brasil.

## Fonte de verdade (em ordem de prioridade)

1. O código-fonte (`backend/`, `frontend/src/`) e o comentário `dono:` na primeira linha de cada arquivo.
2. O `AGENTS.md`.
3. O `.github/copilot-instructions.md`.
4. O `docs/01-visao-geral-arquitetura.md`.
5. Os `docs/02`, `03` e `04`, conforme a pergunta.

## Mapa arquitetural

| Arquivo | Responsabilidade | Dono |
|---|---|---|
| `backend/main.py` | App, CORS e registro dos routers | A |
| `backend/contrato.py` | Todos os modelos Pydantic | A |
| `backend/prontuario.py` | Carrega `data/pacientes/`, rotas de prontuário e `trecho_existe()` | A |
| `backend/llm.py` | `gerar_json(prompt, schema)`: o único ponto de chamada ao Gemini | B |
| `backend/agentes.py` + `prompts/` | Um agente por chamada (`/pacientes/{id}/agentes/{agente}`) | B |
| `backend/sintese.py` | Achados → alertas + `NotaIPASS` | C |
| `backend/transcricao.py` | Áudio → texto | C (E depois do checkpoint) |
| `data/pacientes/` | Prontuários sintéticos | A |
| `data/mocks/` | Achados de exemplo | B |
| `frontend/src/api.js` | Uma função por endpoint | A |
| `App.jsx`, `Prontuario.jsx`, `estilos.css` | Layout e linha do tempo | A |
| `PainelEquipe.jsx`, `Alerta.jsx` | Painel dos agentes e destaque das fontes | B |
| `NotaPassagem.jsx`, `Ditar.jsx` | Nota I-PASS e ditado | C |

## Regras de orientação

- **Novo agente?** Adicione o nome em `contrato.NomeAgente` e em `agentes.AGENTES`, crie `prompts/<nome>.md` e reutilize `llm.gerar_json`. Isso é uma mudança de contrato: siga o §6 do `AGENTS.md`.
- **Nova regra de alerta?** Se for uma regra de prompt, ela vai em `prompts/<agente>.md`. Se for determinística (limite, ordenação, deduplicação), vai em `sintese.py`. Documente em `docs/02`.
- **Campo novo?** Ele vai em `contrato.py`. No mesmo commit, atualize os mocks, o `api.js`, os `docs/03` e `docs/04` e o `CHANGELOG.md`.
- **Rota nova?** Ela vai no módulo dono do assunto, com o `APIRouter` dele. Registre-a em `main.py` (se o módulo for novo), crie a função em `api.js` e atualize a tabela de Endpoints do README.
- **Lógica clínica no frontend?** É sinal de que essa lógica pertence ao backend.

## Formato de resposta

1. Resumo em 1–3 linhas.
2. Citação de arquivo e linha (ou de uma seção do `AGENTS.md` ou de `docs/01`).
3. Explicação curta.
