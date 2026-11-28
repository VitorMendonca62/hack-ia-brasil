# Task: Criar a estrutura de governança SDD do Hack IA Brasil

- **Slug:** setup-sdd
- **Parte do time:** A
- **Autor do plano:** Code-Planner (SDD)
- **Data:** 2026-11-28
- **Status:** ready
- **Versão-alvo:** 0.1.0
- **Tipo de mudança:** chore
- **Impacto no contrato:** none (só documenta o `contrato.py` existente)

## 1. Contexto e Motivação
- Várias pessoas, com agentes de IA, vão trabalhar em paralelo num esqueleto que já existe. Sem regras e contratos escritos, a integração no fim quebra.
- Pedido original: `specs/tasks.txt`.
- Rastreabilidade: `docs/01 §2–3` (componentes e donos), `docs/02 §1` (regra da fonte), `docs/03` (espelho do `contrato.py`), `docs/04 §1–2` (rotas e Gemini).

## 2. Escopo
- **Inclui:** `AGENTS.md`, `.github/copilot-instructions.md`, as 5 skills em `.agents/skills/`, os `docs/01-04`, `specs/tasks.txt`, este plano, o `CHANGELOG.md` e a seção SDD no `README.md`.
- **Exclui:** qualquer mudança em `backend/`, `frontend/`, `data/`, `.env.example`, `.gitignore`, `docs/pitch.md` e `docs/submissao.md`.

## 3. Impacto Arquitetural
- Só documentação e governança. Nenhum arquivo de código é alterado.
- Fluxo introduzido:
  ```
  tasks.txt → code-planner → tasks.md (ready) → code-implementer → code-reviewer → (open-pull-request)
  ```

## 4. Contratos e Interfaces
- Nenhuma mudança. Os `docs/03` e `docs/04` espelham o `backend/contrato.py`, o `frontend/src/api.js` e a tabela de Endpoints do `README.md` como estão no commit `8db633f`.

## 5. Regras de Negócio Aplicáveis
| # | Regra atual | Comportamento após a mudança | Origem em `docs/` |
|---|---|---|---|
| 1 | Implícita no README ("cita o trecho literal") | Escrita: sem fonte válida em `trecho_existe()`, o item é descartado | `docs/02 §1` |
| 2 | Não escrita | Máximo de 5 alertas, ordenados por gravidade e cruzamento | `docs/02 §3` |
| 3 | Não escrita | Nota e ditado gerados por IA entram como `rascunho` | `docs/02 §4.4, §5.2` |
| 4 | Não escrita | Commits sem atribuição a IA | `AGENTS.md §7` |

## 6. Critérios de Aceitação
- O `specs/` está versionado (fora do `.gitignore`).
- O `.env` continua no `.gitignore`.
- Toda skill tem frontmatter com `name` e `description`.
- Nenhum arquivo de `backend/`, `frontend/` ou `data/` foi alterado (`git diff --stat` comprova).

## 7. Plano de Testes
- **Manual:**
  - `git check-ignore specs/tasks.txt` não deve retornar nada;
  - `git check-ignore .env` deve retornar `.env`;
  - `git diff --stat origin/main` deve listar só documentação.
- **Checagens:** `python -m compileall -q backend` (não deve mudar nada).

## 8. Dependências e Riscos
| Risco | Probabilidade | Impacto | Mitigação |
|---|---|---|---|
| O contrato mudar durante o hackathon | alta | médio | Fluxo do §6 do `AGENTS.md` com aviso no grupo |
| O SDD ficar pesado demais para o tempo | média | médio | Usar o planner só em tarefas não triviais e preencher de forma enxuta |
| A doc ficar desatualizada em relação ao código | alta | baixo | "O código prevalece"; o code-reviewer cobra a atualização da doc |

### Decisões pendentes do time (não bloqueiam esta tarefa)
- [x] **Caso da demo:** decidido em 2026-11-28 que fica **"insulina mantida com o paciente em jejum para endoscopia"** (Farmácia + Nutrição). Os dados do leito 3, os mocks e o `RESPOSTA_FIXA` precisam ser atualizados (`docs/02 §6.3`), o que afeta A, B e C.
- [x] **Dono da transcrição:** fica com o C (task C4 em `docs/tasks/C.md`).
- ~~Pergunta original:~~ o esqueleto marca `transcricao.py` e `Ditar.jsx` como C; a divisão combinada diz E, depois do checkpoint. Quem fica?
- [x] **LLM:** decidido em 2026-11-28 trocar o Gemini pela **OpenAI**.

## 9. Perguntas em Aberto (bloqueantes)

_(nenhuma)_

## 10. Checklist de Conformidade
- [x] Todas as decisões citam `docs/`.
- [x] Nenhum código de produção foi escrito.
- [x] A seção 6 foi preenchida de verdade.
- [x] Não há mudança de contrato.
- [x] A regra `{registro_id, trecho}` foi preservada.
- [x] Sem dados reais e sem exposição da chave.
- [x] Os donos dos arquivos foram identificados.
- [x] As perguntas em aberto foram esgotadas.

> **Atualização (2026-11-28):** o `AGENTS.md` oficial do time substituiu o desta tarefa. As skills e os `docs/01-04` foram alinhados a ele, e o contrato vale como está no `AGENTS.md`.
