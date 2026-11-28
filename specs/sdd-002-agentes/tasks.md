# Task: Implementar os 4 agentes, o cache de demo e o painel da equipe

- **Slug:** agentes
- **Parte do time:** B
- **Autor do plano:** Code-Planner (SDD)
- **Data:** 2026-11-28
- **Status:** ready
- **Versão-alvo:** 0.2.0
- **Tipo de mudança:** feature
- **Impacto no contrato:** none

## 1. Contexto e Motivação
- Hoje o backend tem `get_llm()` (langchain-openai) e os prompts dos 4 agentes, mas não tem `gerar_json_async` nem o endpoint dos agentes: o `agentes.py` antigo (`git show 312191e:backend/agentes.py`) se perdeu no merge do PR #5 e usava o SDK `openai` direto, que não existe mais.
- O C (síntese) depende de `gerar_json_async`; o front não tem painel da equipe.
- Pedido original: `docs/tasks/B.md` (B1–B4). Entrada: não há `specs/sdd-002-*/tasks.txt`, então o plano parte do `docs/tasks/B.md`.
- Rastreabilidade: `docs/01` §1, §3, §4; `docs/02` §1, §2; `docs/03` (schemas internos); `docs/04` (OpenAI).

**Divergências resolvidas a favor do `AGENTS.md`** (o `docs/tasks/B.md` e o `docs/04` estão desatualizados; a Gabi deve corrigir):
| Doc antigo diz | Vale (AGENTS.md / código) |
|---|---|
| SDK `openai`, `responses.parse`, `ErroLLM` | `gerar_json_async` em cima de `get_llm()` (langchain), erro vira `LLMIndisponivel` |
| `backend/llm.py`, `backend/agentes.py` | `backend/app/llm.py`, `backend/app/agentes.py` |
| `.env` na raiz | `backend/.env` |
| `revisao.js`, `*.jsx` | `revisao.ts`, `*.tsx` |
| `gerar_json` síncrono | só `gerar_json_async` (ninguém usa a versão síncrona) |

## 2. Escopo
- **Inclui:**
  - B1: `gerar_json_async(prompt, schema) -> dict` em `app/llm.py`.
  - B2: `app/agentes.py` com `APIRouter` e `POST /pacientes/{id}/agentes/{agente}`, portado do commit `312191e`.
  - B3: `frontend/src/revisao.ts`, `PainelEquipe.tsx`, `CardAgente.tsx`, `Alerta.tsx` e os `.css` de cada um.
  - B4: cache em `data/cache/{paciente}_agente_{agente}.json`, modo `DEMO_CACHE`, cache real commitado dos leitos 3 e 5.
  - Testes: `backend/tests/test_agentes.py` e `backend/tests/test_llm.py`.
- **Exclui:** síntese e assinar (C), `main.py`/`config.py`/`api.ts`/`tipos.ts` (A, ver §8), transcrição, mudanças no contrato, mudanças no `/chat`, `data/mocks/achados.json` (obsoleto: usa ids `leito3-r3`; não é usado por nada deste plano).

## 3. Impacto Arquitetural

| Arquivo | Dono | Mudança |
|---|---|---|
| `backend/app/llm.py` | B | + `gerar_json_async` |
| `backend/app/agentes.py` (novo) | B | endpoint, prompt, validação, cache |
| `backend/app/prompts.py` | B | reutilizado (`carregar_prompt`) |
| `backend/prompts/*.md` | B | só ajuste de critério geral se B2 falhar |
| `data/cache/*_agente_*.json` (novos) | B | respostas reais do modelo |
| `frontend/src/revisao.ts`, `PainelEquipe.tsx`, `CardAgente.tsx`, `Alerta.tsx` + `.css` (novos) | B | painel |
| `backend/app/main.py` | **A** | `app.include_router(agentes.router)` |
| `backend/app/config.py` | **A** | `demo_cache: bool = False`; `openai_temperature: float \| None` (ver §8) |
| `frontend/src/api.ts`, `tipos.ts` | **A** | `rodarAgente`, `sintetizar`; tipos do contrato |

Posição no fluxo (`docs/01` §1):

```
useRevisao.rodar()  (revisao.ts)
  ├─ POST /agentes/clinico ───┐
  ├─ POST /agentes/enfermagem ┤  Promise.allSettled, cada card atualiza sozinho
  ├─ POST /agentes/farmacia ──┤
  └─ POST /agentes/nutricao ──┘
         │  agentes.revisar(pid, agente)
         │    registros(pid) sem "passagem" → linhas → prompt (agente.md + comum.md + paciente + prontuário)
         │    DEMO_CACHE? lê data/cache/{pid}_agente_{agente}.json + sleep 1–3s
         │    senão: gerar_json_async(prompt, RespostaModelo) → grava cache
         │    validar(): trecho_existe por fonte → descarta achado sem fonte → ids "farmacia-1"...
         ▼
  achados dos que deram certo → POST /sintese (C) {achados, alertas_anteriores}
         ▼
  alertas → PainelEquipe → Alerta.onClick → onSelecionarAlerta (App/A acende as fontes)
```

- Passa a ser real: chamada ao modelo pelos agentes, painel. Fica "mock": nada; o cache guarda só respostas reais (regra 2 do `AGENTS.md`).

## 4. Contratos e Interfaces
Sem mudança no `contrato.py`. Usa `Achado`, `Fonte`, `Gravidade`, `NomeAgente`, `RespostaAgente`.

**`app/llm.py`**
```
async def gerar_json_async(prompt: str, schema: type[BaseModel]) -> dict
    estruturado = get_llm().with_structured_output(schema, method="json_schema", strict=True)
    try: resposta = await estruturado.ainvoke(prompt)
    except openai.APIError as exc: raise traduzir_erro(exc)
    if resposta is None: raise LLMIndisponivel(502, "Modelo não devolveu o formato pedido")
    return resposta.model_dump()
```
`get_llm()` já lança `LLMIndisponivel(503)` sem chave; o handler do `main.py` transforma em HTTP.

**Schema interno** (`agentes.py`, `docs/03`), todos os campos obrigatórios:
```
class AchadoModelo(BaseModel): titulo, gravidade: Gravidade, explicacao, acao_sugerida, fontes: list[Fonte]
class RespostaModelo(BaseModel): achados: list[AchadoModelo]
```

**`app/agentes.py`**
```
AGENTES = ("clinico", "enfermagem", "farmacia", "nutricao"); MAX_ACHADOS = 3
linha(r) -> "[PR-3 | prescricao | Dia 3 11:30 | Dr. Ricardo Lima] texto"
montar_prompt(pid, agente) -> str          # carregar_prompt(agente) + carregar_prompt("comum") + paciente + prontuário
validar(pid, agente, dados) -> (list[Achado], int)
async revisar(pid, agente) -> RespostaAgente
router.post("/pacientes/{paciente_id}/agentes/{agente}") -> RespostaAgente   # 404 se agente inválido ou paciente inexistente
```
Ordem: validar `agente` → `paciente(pid)` (404) → prompt → modelo/cache → validar.

**Cache:** `data/cache/{pid}_agente_{agente}.json` guarda o `dict` cru do modelo (`{"achados": [...]}`), antes da validação. Na leitura, passa pelo mesmo `validar`, então ids e fontes são sempre recalculados contra o prontuário atual. Só grava quando a chamada real dá certo.

**Front (`AGENTS.md`, "Componentes")**
```
type StatusAgente = "nao_revisado" | "lendo" | "concluido" | "erro"
type EstadoAgente = { status: StatusAgente; total: number }
useRevisao(pacienteId) -> { estados: Record<NomeAgente, EstadoAgente>, alertas: Alerta[], nota: NotaIPASS | null,
                            revisando: boolean, rodar(): Promise<void>, tentarDeNovo(agente): Promise<void> }
PainelEquipe {estados, alertas, alertaAtivoId, onSelecionarAlerta, onTentarDeNovo}
CardAgente  {agente, estado}
Alerta      {alerta, ativo, onClick}
```
- `rodar()`: 4 cards em `lendo` → 4 `rodarAgente` em `Promise.allSettled`, cada `.then` atualiza o próprio card → junta os achados dos que deram certo → `sintetizar(pid, achados, alertasAnteriores)` → guarda `alertas` e `nota`. `useRef` guarda os achados por agente e os alertas da última revisão.
- `tentarDeNovo(agente)`: roda só aquele agente, troca os achados dele e refaz a síntese.
- Ao trocar de paciente, os estados voltam para `nao_revisado`.
- Ordem no painel: ativos por gravidade (alta → média → baixa), resolvidos no fim, riscados com "Resolvido em {resolvido_em}".
- Funções de `api.ts` que o B precisa do A: `rodarAgente(pid, agente): Promise<RespostaAgente>` e `sintetizar(pid, achados, alertas_anteriores): Promise<RespostaSintese>`.

## 5. Regras de Negócio Aplicáveis
| # | Regra atual | Comportamento após a mudança | Origem em `docs/` |
|---|---|---|---|
| 1 | Todo achado tem fonte | `validar` remove fonte com `trecho_existe == False` e fonte duplicada; achado sem fonte vai para `descartados` | `docs/02` §1.1–1.3 |
| 2 | Máx. 3 achados | corta em 3 **antes** de validar (o modelo ordena por gravidade) | `docs/02` §2.1 |
| 3 | `passagem` fora do prompt | filtrado em `montar_prompt` | `docs/02` §2.2 |
| 4 | Ids pelo código | `f"{agente}-{n}"`, n sequencial só entre os aceitos; o schema não tem `id` nem `agente` | `docs/02` §2.3, `docs/03` |
| 5 | Prompts sem gabarito | nenhum termo do gabarito em `prompts/*.md`; teste automatizado confere | `docs/02` §2.4 |
| 6 | Cache só com resposta real | gravado só após chamada real com sucesso; nunca editado à mão | `docs/01` §4 |
| 7 | Agente que falha não trava a síntese | `allSettled`; síntese com os que funcionaram; card em `erro` | `docs/01` §1 |

## 6. Critérios de Aceitação
- **Demo:** passos 1–3 do roteiro: os 4 cards terminam em momentos diferentes, aparecem os alertas, clicar no da insulina chama `onSelecionarAlerta` com as fontes PR-3, NU-2, EV-3 (via síntese). Com `DEMO_CACHE=1` o mesmo roteiro roda sem internet.
- **Qualidade (B2):** leito 3, 3 rodadas seguidas: farmácia e nutrição acham insulina+jejum; farmácia acha creatinina+metformina/cetoprofeno; fontes válidas. Leito 5: no máximo 1 achado `baixa` somando os 4.
- **Desempenho:** cada agente < 20 s; revisão completa (4 + síntese) < 40 s com modelo real; < 5 s com cache (1–3 s por agente). Medir e mandar no grupo (B4).
- **Custo:** prompt ≈ 2,5–3,5 mil tokens de entrada por agente (comum.md ≈ 1,5k, agente ≈ 0,6k, prontuário do leito 3 ≈ 0,4k), saída ≤ 800. ≈ 14k entrada / 3k saída por revisão. Modelo: o de `OPENAI_MODEL`.
- **Fontes:** 100% das fontes devolvidas passam em `trecho_existe` (inclusive vindas do cache).
- **Observabilidade:** `logging.info("agente=%s paciente=%s cache=%s ms=%d achados=%d descartados=%d")` por chamada. Nunca loga o prompt inteiro nem a chave.
- **Fallback:** sem chave → 503; erro da OpenAI → 502/503/504 via `traduzir_erro`; o card mostra "Não foi possível revisar. Tentar de novo."; plano B é `DEMO_CACHE=1`. `DEMO_CACHE=1` sem arquivo de cache → cai na chamada real.

## 7. Plano de Testes
- **Unit (pytest, sem internet)** em `backend/tests/test_agentes.py`, com `gerar_json_async` trocado por monkeypatch em `app.agentes`:
  - fonte com trecho inexistente é removida e o achado fica com as outras;
  - `registro_id` inexistente → fonte removida; achado sem fonte → `descartados == 1`;
  - trecho com maiúsculas/espaços diferentes é aceito;
  - ids `farmacia-1`, `farmacia-2` sequenciais mesmo com descarte no meio;
  - mais de 3 achados → só 3;
  - lista vazia → `{achados: [], descartados: 0}`;
  - agente inválido → 404; paciente inexistente → 404;
  - `LLMIndisponivel(503)` → HTTP 503;
  - prompt não contém registro `passagem` e contém a linha formatada `[PR-3 | prescricao | Dia 3 11:30 | ...]`;
  - `DEMO_CACHE` ligado lê o arquivo (pasta de cache apontada para `tmp_path`, sleep zerado) e não chama o modelo;
  - nenhum `prompts/*.md` contém `insulina`, `jejum`, `creatinina`, `clonazepam`, `endoscopia`, `metformina`, `cetoprofeno`.
- `backend/tests/test_llm.py`: `get_llm` trocado por um fake com `with_structured_output` → `gerar_json_async` devolve `dict`; `openai.APIError` vira `LLMIndisponivel` com o status certo; resposta `None` → 502.
- **Avaliação:** script/rodada manual (`python -m app.agentes leito3`, como o `__main__` antigo) 3× no leito 3 e 3× no leito 5; anotar acertos do gabarito e alarmes falsos. Ajustar só critérios gerais.
- **Smoke manual:** passos 1–3 da demo com modelo real e com `DEMO_CACHE=1`; derrubar a chave e ver o card em erro + "Tentar de novo".
- **Checagens:** `cd backend && uv run pytest && uv run ruff check . && uv run ruff format --check .`; `cd frontend && npm run lint && npm run build`.

## 8. Dependências e Riscos
| Risco | Probabilidade | Impacto | Mitigação |
|---|---|---|---|
| `main.py` não registra o router (A) | média | alto | pedir ao A `app.include_router(agentes.router)` junto com o merge 2 |
| `config.py` sem `demo_cache` (A) | alta | médio | pedir ao A `demo_cache: bool = False`; enquanto isso, B4 não fecha |
| `temperature=0` rejeitado por modelo de raciocínio (`docs/04` diz para não passar) | média | alto | pedir ao A `openai_temperature: float \| None = None` e o B só passa a temperatura em `get_llm` quando não for `None` |
| `api.ts`/`tipos.ts` sem as funções e tipos (A) | média | alto | combinar as assinaturas da §4; B pode começar com tipos locais e trocar depois |
| Timeout de 30 s curto para 4 chamadas paralelas | média | médio | medir em B4; pedir ao A para subir `OPENAI_TIMEOUT_SECONDS` no `.env.example` se preciso |
| Modelo parafraseia o trecho → descartes | média | alto | `comum.md` já exige cópia literal; acompanhar `descartados` no log |
| Gabarito não achado em 3/3 rodadas | média | alto | ajustar só critérios gerais dos `.md`; cache de uma rodada boa como plano B |
| `with_structured_output(strict=True)` recusa o schema | baixa | alto | schema sem defaults, lista embrulhada (`docs/03`); teste rápido no B1 antes de avisar o C |
| Protótipo da Gabi não está no repo | média | baixo | painel funcional primeiro; fidelidade visual no B4 |
| Docs (`B.md`, `docs/04`, `.github/copilot-instructions.md`) desatualizados | alta | baixo | avisar a Gabi (dona de `docs/`) para alinhar com a §1 |

## 9. Perguntas em Aberto (bloqueantes)
Nenhuma. As decisões que dependem de outra pessoa estão na §8 como pedidos ao A, sem mudar o contrato.

## 10. Checklist de Conformidade
- [x] Todas as decisões citam `docs/`.
- [x] Nenhum código de produção foi escrito.
- [x] A seção 6 foi preenchida de verdade.
- [x] As mudanças de contrato estão na seção 4 e no "Impacto no contrato" (nenhuma).
- [x] A regra `{registro_id, trecho}` foi preservada (inclusive no cache).
- [x] Sem dados reais e sem exposição da chave.
- [x] Os donos dos arquivos tocados foram identificados.
- [x] As perguntas em aberto foram esgotadas.
