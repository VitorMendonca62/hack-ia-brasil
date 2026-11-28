# Task: Implementar o contrato v2, a escala de enfermeiros e a base do backend

- **Slug:** contrato-v2
- **Parte do time:** A
- **Autor do plano:** Code-Planner (SDD)
- **Data:** 2026-11-28
- **Status:** ready
- **Versão-alvo:** 0.2.0
- **Tipo de mudança:** breaking-change
- **Impacto no contrato:** breaking

> Este plano foi escrito depois da implementação. A TASK 001 foi entregue no PR #12, que já está na `main` (`e925ee7`). O plano registra as decisões tomadas e serve de base para o `code-reviewer`.
>
> Rastreabilidade: os `docs/01-04` descrevem o produto antigo e não valem mais (`AGENTS.md`, topo). As referências abaixo apontam para o `AGENTS.md` (que prevalece) e para o `docs/05-relatorio-tecnico-voz-enfermagem.md`.

## 1. Contexto e Motivação
- O produto mudou: em vez de 4 agentes revisando o prontuário para o médico, agora há um assistente de voz para o enfermeiro, com evolução, resumo e passagem de plantão (`AGENTS.md` › "O produto"; `docs/05` §1).
- O contrato v1 (`Achado`, `Alerta`, síntese) não serve para o produto novo. B e C não começam sem o v2, as funções compartilhadas e a escala de enfermeiros.
- Pedido original: TASK 001 de `specs/tasks.txt`.
- Rastreabilidade: `AGENTS.md` › "Contrato v2", "Endpoints" e "Funções compartilhadas"; `docs/05` §8, §9, §11 e §12.

## 2. Escopo
**Inclui:**
- `contrato.py` no v2: `Ponto`, `NotaIPASS` com `pontos` e `acoes: [Ponto]`, `Enfermeiro`, `Passagem`, `PassagemPaciente`, `AcaoVoz`, `RespostaVoz`, `PedidoVozTexto`, `PedidoCiente` e `PedidoAssinar`. Saem `Achado`, `Alerta`, `RespostaAgente`, `PedidoSintese`, `RespostaSintese`, `NomeAgente` e `AcaoIPASS`.
- `data/enfermeiros.json` com Enf. Paula Martins (noite) e Enf. Marcos Oliveira (dia), os dois com `["leito3", "leito5"]`. `enfermeiros.py` com `enfermeiros()`, `enfermeiro(id)` (404) e `GET /enfermeiros`.
- No `prontuario.py`: `fontes_validas`, `substituir_rascunho_passagem`, `assinar` e `POST /pacientes/{id}/registros/{rid}/assinar`.
- No `config.py` e no `.env.example`: `openai_transcribe_model` (padrão `gpt-4o-transcribe`) e `demo_cache` (`""`, `"ler"` ou `"gravar"`).
- No `main.py`: o router de enfermeiros e o include automático de `app.voz` e `app.passagem`, quando existirem.
- `frontend/src/tipos.ts` e `frontend/src/api.ts`, com uma função por endpoint.
- No `AGENTS.md`: o corpo do assinar e as novas funções compartilhadas.
- Testes de `fontes_validas`, assinar, substituir o rascunho e enfermeiros.

**Exclui:**
- Login, banco e persistência entre reinícios.
- O agente, as tools e o `/voz` (TASK 002).
- O `passagem.py` e a caixa de entrada (TASK 003).
- As telas (TASKs 005, 006 e 007).

## 3. Impacto Arquitetural
| Módulo | Dono | Mudança |
|---|---|---|
| `backend/app/contrato.py` | A | Reescrito para o v2 |
| `backend/app/enfermeiros.py` | A | Novo |
| `backend/app/prontuario.py` | A | 3 funções e 1 rota novas |
| `backend/app/config.py`, `backend/.env.example` | A | 2 variáveis novas |
| `backend/app/main.py` | A | Routers novos |
| `data/enfermeiros.json` | A | Novo |
| `frontend/src/tipos.ts` | A | Novo |
| `frontend/src/api.ts` | A | Reescrito |
| `AGENTS.md` | todos | Seção de funções compartilhadas |

Posição no fluxo (`docs/05` §4):

```
 áudio/texto ─► voz.py (B) ─► assistente.py + ferramentas.py (B)
                                  │              │
                                  │              └─► passagem.py (C)
                                  ▼                       │
          ┌──────────── prontuario.py (A) ◄───────────────┘
          │   registros, trecho_existe, normalizar
          │   fontes_validas ◄── única validação de fonte
          │   substituir_rascunho_passagem, assinar
          └── enfermeiros.py (A) ◄── escala (data/enfermeiros.json)
                         ▲
             contrato.py v2 (A)  ◄──►  tipos.ts / api.ts (A)
```

- O que fica mock: a escala é um JSON fixo, e o login é simulado pelo seletor de enfermeiro.
- O que passa a ser real: a validação de fonte do áudio e a assinatura com o nome de quem assina.

## 4. Contratos e Interfaces
**Modelos (`contrato.py`), iguais ao `AGENTS.md` › "Contrato v2":**
```
Fonte{registro_id, trecho}               // registro_id pode ser "AUDIO-PS-n"
Ponto{texto, fontes: [Fonte]}
NotaIPASS{gravidade_geral, resumo, pontos: [Ponto], acoes: [Ponto], contingencias, sintese_receptor=""}
Enfermeiro{id, nome, turno: "dia"|"noite", leitos: [str]}
PassagemPaciente{paciente_id, registro_id, mencionado_no_audio}
Passagem{id, de, para, criada_em, transcricao, pacientes, status="rascunho", ciente_em=None}
AcaoVoz{tool, argumentos: dict, resultado: str}
RespostaVoz{transcricao, resposta, acoes, fontes, registros, passagem=None}
PedidoVozTexto{texto, enfermeiro_id, paciente_id=None, modo: "passagem"|None}
PedidoCiente{sintese_receptor=""}
PedidoAssinar{enfermeiro_id}
```

**Funções compartilhadas:**
```
fontes_validas(paciente_id, fontes, transcricao="") -> [Fonte]
  para cada fonte:
    "AUDIO-*" → válida se normalizar(trecho) está em normalizar(transcricao)
    senão     → válida se trecho_existe(paciente_id, registro_id, trecho)
  remove duplicadas
substituir_rascunho_passagem(paciente_id, registro) -> Registro
  remove todo "passagem" em rascunho do paciente; adiciona o novo; assinados ficam
assinar(paciente_id, registro_id, enfermeiro_id) -> Registro
  404 enfermeiro ou registro inexistente
  409 se status != "rascunho" ou tipo não for "enfermagem"/"passagem"
  status = "assinado"; autor = "Assinado por <nome> às HH:MM"
enfermeiros() -> [Enfermeiro];  enfermeiro(id) -> Enfermeiro | 404
```

**Rotas:**
- `GET /enfermeiros`
- `POST /pacientes/{id}/registros/{rid}/assinar`, com corpo `{enfermeiro_id}`.

**`api.ts`:** `listarPacientes`, `buscarProntuario`, `criarRegistro`, `assinarRegistro`, `falar` (FormData), `falarTexto`, `listarEnfermeiros`, `passagensPara`, `buscarPassagem`, `darCiente`, além de `health` e `chat`.

**Mudança BREAKING.** Partes impactadas:
- B: as ações viram `Ponto`, e os agentes antigos não têm mais modelo.
- C: a síntese antiga não compila mais com o v2.
- A (front): os tipos novos.
- O PR #11 precisa ser rebaseado sobre este.

## 5. Regras de Negócio Aplicáveis
| # | Regra atual | Comportamento após a mudança | Origem |
|---|---|---|---|
| 1 | Achado sem fonte é descartado | Ponto sem fonte é descartado; a fonte pode ser o áudio (`AUDIO-PS-n`) e é conferida na transcrição | `AGENTS.md` › Regras 1; `docs/05` §12.1 |
| 2 | Só a nota da síntese era rascunho | Só `enfermagem` e `passagem` em rascunho podem ser assinados; assinado nunca volta | `AGENTS.md` › Regras 2; Endpoints |
| 3 | Autor livre no registro | O autor da assinatura vem do `enfermeiro_id` da sessão, nunca do modelo | `AGENTS.md` › Regras 3; `docs/05` §12.4 |
| 4 | Rascunho da nota substituído | `substituir_rascunho_passagem`: só o rascunho sai; os assinados ficam | `AGENTS.md` › Endpoints (último parágrafo) |
| 5 | Ninguém validava fonte de áudio | Ninguém valida fonte fora do `fontes_validas` | `AGENTS.md` › Funções compartilhadas |

## 6. Critérios de Aceitação
- **Demo:** os passos 1 (assinar EN-3), 2 (fontes clicáveis) e 4 (ciente assina os PA-n) dependem do `assinar` e do `fontes_validas`. O nome da Paula bate com o autor de EN-1 e EN-2, para a demo ficar coerente.
- **Desempenho:** sem LLM nesta task. `fontes_validas` é O(fontes × tamanho do registro), desprezível.
- **Custo:** zero tokens.
- **Fontes:** a função `fontes_validas` é o único ponto de validação, e o teste cobre registro, áudio, trecho inventado, outro registro, maiúsculas e espaços.
- **Observabilidade:** fora do escopo; o `assinar` deixa a hora e o autor no próprio registro.
- **Fallback:** o `main.py` sobe sem `voz.py` e `passagem.py`, que só entram quando existirem.
- **Checagens:** `uv run pytest`, `uv run ruff check .`, `uv run ruff format --check .`, `npm run build` e `npm run lint` passam; nenhum import de `Achado` ou `Alerta` sobra.

## 7. Plano de Testes
- **Unit (`backend/tests/test_contrato_v2.py`):**
  - `fontes_validas`: fonte do registro válida; maiúsculas e espaços repetidos; trecho inventado; trecho de outro registro; registro inexistente; fonte de áudio válida e inválida; áudio sem transcrição; duplicada entra uma vez.
  - `substituir_rascunho_passagem`: duas passagens seguidas deixam um rascunho só, e o assinado fica.
  - `assinar`: sucesso com "Assinado por Enf. Paula Martins às"; 409 ao assinar de novo; 409 numa prescrição; 404 em registro inexistente; 404 em enfermeiro inexistente.
  - Enfermeiros: `GET /enfermeiros` na ordem paula e marcos; nome da Paula igual ao autor de EN-1 e EN-2; a escala só aponta para pacientes que existem; o v1 saiu do contrato.
- **Avaliação:** não se aplica (sem LLM).
- **Smoke manual:** `uv run uvicorn app.main:app`, `GET /enfermeiros`, criar um registro `enfermagem` em rascunho e assinar pelo `/docs`.
- **Checagens:** as da seção 6.

## 8. Dependências e Riscos
| Risco | Probabilidade | Impacto | Mitigação |
|---|---|---|---|
| O PR #11 (B e C) conflita com o v2 | Alta | Médio | Rebasear o #11 sobre a `main` e trocar as validações locais por `fontes_validas` e `substituir_rascunho_passagem` |
| O include automático no `main.py` esconde um erro de import em `voz.py` ou `passagem.py` | Baixa | Alto | Só ignora `ModuleNotFoundError` do próprio módulo; qualquer outro erro sobe |
| Os tipos do front divergirem do `contrato.py` | Média | Médio | `tipos.ts` revisado junto com o contrato; mudança de contrato só com OK da Gabi e do A |
| A RN01 da v4 da Gabi (nada enviado sem confirmação) conflita com a tool `entregar_passagem` do `AGENTS.md` | Média | Médio | Fora desta task; decidir antes da 002 e da 003. Não muda nenhum modelo do v2 |
| O autor da assinatura apaga o autor original do registro | Média | Baixo | Aceito para a demo: o registro mostra quem assinou e a hora; o nome de quem ditou continua na evolução e na escala |

## 9. Perguntas em Aberto (bloqueantes)

Nenhuma para a TASK 001. As dúvidas abaixo não bloqueiam esta task, mas precisam de resposta antes das TASKs 002 e 003:
- O `entregar_passagem` fica como tool do agente (`AGENTS.md`) ou vira confirmação na tela (RN01/RN02 da v4 da Gabi)?
- Entra uma tool `registrar_alerta` (v4)? Ela exigiria um tipo novo no contrato.

## 10. Checklist de Conformidade
- [x] Todas as decisões citam a fonte (`AGENTS.md` e `docs/05`, já que `docs/01-04` não valem mais).
- [x] Nenhum código de produção foi escrito neste plano.
- [x] A seção 6 foi preenchida de verdade.
- [x] As mudanças de contrato estão na seção 4 e no "Impacto no contrato".
- [x] A regra `{registro_id, trecho}` foi preservada e estendida ao áudio.
- [x] Sem dados reais e sem exposição da chave.
- [x] Os donos dos arquivos tocados foram identificados.
- [x] As perguntas em aberto foram esgotadas para esta task.
