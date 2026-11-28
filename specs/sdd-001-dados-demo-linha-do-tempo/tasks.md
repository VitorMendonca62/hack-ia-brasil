# Task: Montar o caso da demo no leito 3, a linha do tempo e o destaque de trecho

- **Slug:** dados-demo-linha-do-tempo
- **Parte do time:** A
- **Autor do plano:** Code-Planner (SDD)
- **Data:** 2026-11-28
- **Status:** ready
- **Versão-alvo:** 0.2.0
- **Tipo de mudança:** feature
- **Impacto no contrato:** none (nenhum modelo, rota ou função de `api.js` muda; só dados, mocks e props internas do front)

## 1. Contexto e Motivação
- O caso da demo foi decidido (insulina mantida em jejum para endoscopia), mas `data/pacientes/leito3.json`, `data/mocks/achados.json` e `sintese.RESPOSTA_FIXA` ainda trazem o caso antigo (hipocalemia com furosemida).
- `Prontuario.jsx` só lista parágrafos; não há linha do tempo legível nem como "acender" a fonte de um alerta, que é o momento-chave do pitch.
- Pedido original: `specs/sdd-001-dados-demo-linha-do-tempo/tasks.txt` (derivado de `specs/tasks.txt`, "Próximas tarefas").
- Rastreabilidade: `docs/02 §6.2–6.3` (roteiro e dados mínimos), `docs/02 §1` (regra da fonte), `docs/01 §4.1` e `§4.2 passo 4` (prontuário por dia; clique destaca as fontes), `docs/03 §2` (`Registro`).

## 2. Escopo
- **Inclui:**
  1. Reescrever `data/pacientes/leito3.json` com o caso da demo (tabela na §5), 3 dias, ids `leito3-r1..r8` sequenciais.
  2. Atualizar `data/mocks/achados.json` (dono B) e `sintese.RESPOSTA_FIXA` (dono C) para citar o novo leito 3, **no mesmo commit** dos dados, para o mock continuar válido em `trecho_existe()` (`AGENTS.md §3`, "Mock até o real funcionar").
  3. `Prontuario.jsx`: linha do tempo agrupada por `dia` (ordem numérica) e, dentro do dia, por `hora`; selo de `tipo`, `autor`, selo "rascunho" quando `status === "rascunho"`.
  4. Destaque: o registro citado numa fonte ganha classe de destaque, o `trecho` aparece dentro de `<mark>`, e a tela rola até o primeiro registro citado.
  5. `App.jsx`: estado `fontesAtivas` que liga o painel (B) ao prontuário (A).
  6. `estilos.css`: estilos da linha do tempo e do destaque.
- **Exclui:**
  - Implementar `Alerta.jsx`/`PainelEquipe.jsx` (sdd-002, B). Aqui só se define a prop que eles devem chamar.
  - Prontuários de avaliação com erros plantados (`docs/02 §6.4`, sdd-004, D) e mudanças no `leito5.json`.
  - Qualquer mudança em `contrato.py`, rotas ou `api.js`.
  - Divergência OpenAI × Gemini no `llm.py` (ver §8).

## 3. Impacto Arquitetural
- **Módulos e donos:**
  | Arquivo | Dono | Mudança |
  |---|---|---|
  | `data/pacientes/leito3.json` | A | reescrito |
  | `frontend/src/Prontuario.jsx` | A | linha do tempo + destaque |
  | `frontend/src/App.jsx` | A | estado `fontesAtivas`, novas props |
  | `frontend/src/estilos.css` | A | classes novas |
  | `data/mocks/achados.json` | **B** | só textos/fontes trocados para o novo caso — **avisar B** |
  | `backend/sintese.py` (`RESPOSTA_FIXA`, `FONTE_K`) | **C** | só a constante — **avisar C** |
- **Posição no fluxo:** início (dados do prontuário) e fim (exibição da prova). Não toca em agentes, LLM, validação nem síntese real.
  ```
  leito3.json ─► GET /prontuario ─► App.jsx ─► Prontuario.jsx  ◄── fontesAtivas ──┐
                                        │                                        │
                                        └► PainelEquipe.jsx ─► Alerta.jsx ── onClick(alerta.fontes)
  ```
- **Arquivos novos:** nenhum de código (só esta spec).
- **Mock × real:** continua tudo mock no backend; os mocks passam a contar o caso novo. O destaque é real e independe de o alerta vir do mock ou do LLM.

## 4. Contratos e Interfaces
- `contrato.py`, rotas e `api.js`: **sem mudança** (`docs/03`, `docs/04 §1`).
- **Interface interna do front (A ↔ B, não é contrato público, mas B precisa saber):**
  ```
  App.jsx
    estado: fontesAtivas: Fonte[]            // [] = nada destacado
    <Prontuario registros={...} fontesAtivas={fontesAtivas} />
    <PainelEquipe pacienteId={...} onSelecionarFontes={setFontesAtivas} />
      // B repassa a Alerta: onClick → onSelecionarFontes(alerta.fontes);
      // clicar no alerta já ativo → onSelecionarFontes([])
    trocar de paciente → setFontesAtivas([])
  ```
- **Pseudocódigo do destaque em `Prontuario.jsx`:**
  ```
  normalizar(s) = colapsa espaços + minúsculas          // espelha prontuario.normalizar (docs/02 §1.3)
  trechosDe(registro_id) = fontesAtivas.filter(f => f.registro_id == id).map(f => f.trecho)
  marcar(texto, trechos):
     para cada trecho: acha o intervalo no texto original cuja forma normalizada == normalizar(trecho)
     (mapa índice-normalizado → índice-original); devolve pedaços [texto | <mark>trecho</mark>]
     trecho não achado → não marca, mas o registro continua destacado
  useEffect(fontesAtivas): rola até o primeiro registro citado (scrollIntoView, smooth)
  ```
  Registro recebe `id={r.id}` no DOM e a classe `registro--destacado` quando citado.
- Schema para `llm.gerar_json()`: não se aplica.

## 5. Regras de Negócio Aplicáveis
| # | Regra atual | Comportamento após a mudança | Origem em `docs/` |
|---|---|---|---|
| 1 | leito 3 com caso de hipocalemia | leito 3 com prescrição de insulina em horário fixo, evolução com jejum para EDA e registro de nutrição + enfermagem confirmando o jejum | `docs/02 §6.3` |
| 2 | mocks citam `leito3-r2/r3/r4/r5` antigos | toda fonte de `achados.json` e `RESPOSTA_FIXA` passa em `trecho_existe()` com os dados novos | `docs/02 §1.2–1.4` |
| 3 | alerta fixo com `agentes: ["clinico","farmacia"]` | alerta `a1` "Insulina mantida com o paciente em jejum para endoscopia", `agentes: ["farmacia","nutricao"]`, fontes de dias/disciplinas diferentes | `docs/02 §4.2, §6.3` |
| 4 | clique no alerta não faz nada | clique acende a prescrição e a evolução de origem, com o trecho marcado | `docs/02 §6.2`, `docs/01 §4.2` |
| 5 | trecho comparado normalizado no backend | o front usa a mesma normalização para achar o trecho | `docs/02 §1.3` |
| 6 | dados sintéticos | nome fictício ("Paciente Exemplo 3"), nada real | `docs/02 §6.1` |

**Proposta de registros do leito 3** (texto final pode ajustar redação; os trechos citados nos mocks devem existir literalmente):

| id | dia | hora | tipo | autor | texto (resumo/proposta) |
|---|---|---|---|---|---|
| r1 | 1 | 08:00 | evolucao | Médico plantonista | DM2 em insulina, internado para investigar anemia; glicemias controladas. |
| r2 | 1 | 09:00 | prescricao | Médico plantonista | "Insulina NPH 10 UI SC às 7h e às 19h. Insulina regular conforme glicemia capilar. Dieta para diabético. Sulfato ferroso 300 mg VO 1x/dia." |
| r3 | 1 | 10:00 | exame | Laboratório | "Hb 8,2, ferritina 9, creatinina 1,0, glicemia 168." |
| r4 | 1 | 22:00 | enfermagem | Enfermagem | Glicemia capilar 182 mg/dL às 21h; sem intercorrências. |
| r5 | 2 | 16:00 | evolucao | Médico plantonista | "Solicitada endoscopia digestiva alta para amanhã. Jejum a partir de 0h para EDA." |
| r6 | 2 | 17:00 | nutricao | Nutrição | "Dieta suspensa a partir de 0h, jejum absoluto até liberação após a EDA." |
| r7 | 2 | 18:00 | prescricao | Médico plantonista | "Prescrição renovada sem alterações: Insulina NPH 10 UI SC às 7h e às 19h. ..." (o erro plantado: não ajustou para o jejum) |
| r8 | 3 | 06:00 | enfermagem | Enfermagem | "Paciente em jejum desde 0h, aguardando EDA. Glicemia capilar 112 mg/dL às 6h." |

Mocks propostos: `farmacia` → r7 "Insulina NPH 10 UI SC às 7h" (alta); `nutricao` → r6 "jejum absoluto" (alta); `clinico` → r3 "Hb 8,2" (media); `enfermagem` → r8 "Glicemia capilar 112 mg/dL" (media, risco de hipoglicemia). `RESPOSTA_FIXA.a1.fontes` = r7 + r5 + r6; nota I-PASS reescrita para o caso (ação ligada a `a1`).

## 6. Critérios de Aceitação
- **Demo:** leito 3 abre por padrão (primeiro da lista); a linha do tempo mostra Dia 1 → 3; com o mock, o alerta `a1` é "Insulina mantida com o paciente em jejum para endoscopia" e, quando B ligar o clique, os registros r5, r6 e r7 acendem com o trecho em `<mark>`.
- **Desempenho:** sem chamada nova ao backend no clique (destaque 100% no cliente, < 50 ms). Prontuário com 8 registros mantém o prompt dos agentes pequeno (< ~1,5 k tokens de dados).
- **Custo:** zero tokens (nenhuma chamada ao LLM nesta tarefa). Mudar o leito 3 invalida o cache por hash do prontuário (`docs/04 §2`) — esperado.
- **Fontes:** 100% das fontes de `achados.json` e `RESPOSTA_FIXA` passam em `trecho_existe()` (checagem na §7).
- **Observabilidade:** não se aplica (sem LLM). Trecho não encontrado no front gera `console.warn` com `registro_id`.
- **Fallback:** se o trecho não for achado no texto, o registro inteiro continua destacado; se `fontesAtivas` citar registro inexistente, é ignorado sem erro.
- `GET /pacientes/leito3/prontuario` continua validando no modelo `Prontuario` (o backend sobe).

## 7. Plano de Testes
- **Checagem de fontes dos mocks** (sem pytest no `requirements.txt`, rodar de `backend/`): script inline que importa `prontuario`, `sintese` e lê `achados.json`, e faz `assert trecho_existe("leito3", f["registro_id"], f["trecho"])` para todas as fontes. Se o time adicionar `pytest`, virar `backend/tests/test_dados_demo.py` (sem chamar LLM).
- **Unit (se houver pytest):** fonte com `registro_id` errado → `False`; trecho com caixa/espaços diferentes → `True`.
- **Avaliação:** o erro plantado (r7 mantém insulina com jejum em r5/r6) fica documentado nesta spec; medir com o LLM real é sdd-002/sdd-004.
- **Smoke manual:** `uvicorn` + `npm run dev` → leito 3 → linha do tempo ordenada → (provisório, até B) chamar `setFontesAtivas(RESPOSTA_FIXA.alertas[0].fontes)` via botão temporário ou React DevTools e ver r5/r6/r7 acesos e rolagem → trocar para leito 5 limpa o destaque.
- **Checagens:** `python -m compileall -q backend`, `cd frontend && npm run lint`, `npm run build`.

## 8. Dependências e Riscos
| Risco | Probabilidade | Impacto | Mitigação |
|---|---|---|---|
| B e C editarem `achados.json`/`sintese.py` em paralelo → conflito | média | médio | Avisar no grupo antes; mudança só nas constantes; PR pequeno e cedo |
| B implementar `Alerta` com outra prop | média | alto (clique da demo) | Esta spec define `onSelecionarFontes(fontes)`; pedir ok de B na revisão do plano |
| LLM real citar trecho com pontuação diferente e o `<mark>` falhar | média | baixo | Backend já descarta o que não passa em `trecho_existe`; front usa a mesma normalização |
| O LLM real não achar o erro plantado | média | alto | Texto de r5/r6/r7 explícito ("Jejum a partir de 0h", "sem alterações"); mock como fallback |
| `llm.py`, `.env.example`, `requirements.txt` e `README.md` usam **OpenAI**, enquanto `AGENTS.md`, `docs/01` e `docs/04` dizem **Gemini** (commit `a5d0324`) | — | médio (doc errada) | Fora do escopo de A; levar a B/time e atualizar `docs/04`/`AGENTS.md` (§3, "troca de provedor") |
| `criarRegistro` gera id `leito3-r{n+1}`; dados com ids não sequenciais causariam colisão | baixa | médio | Manter `r1..r8` sequenciais |

## 9. Perguntas em Aberto (bloqueantes)

_(nenhuma — as decisões abaixo foram tomadas com default e devem ser confirmadas na revisão do plano)_

- Default: A atualiza os mocks de B e C no mesmo commit, avisando os donos.
- Default: a prop de ligação é `onSelecionarFontes(fontes)` em `PainelEquipe`.

## 10. Checklist de Conformidade
- [x] Todas as decisões citam `docs/`.
- [x] Nenhum código de produção foi escrito.
- [x] A seção 6 foi preenchida de verdade.
- [x] Não há mudança de contrato (seção 4 e cabeçalho).
- [x] A regra `{registro_id, trecho}` foi preservada.
- [x] Sem dados reais e sem exposição da chave.
- [x] Os donos dos arquivos tocados foram identificados (B e C avisados).
- [x] As perguntas em aberto foram esgotadas.
