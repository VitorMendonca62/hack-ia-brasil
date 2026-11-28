# Task: Criar o endpoint dos 4 agentes com validação de fontes

- **Slug:** agentes
- **Parte do time:** B
- **Autor do plano:** Code-Planner (SDD)
- **Data:** 2026-11-28
- **Status:** ready
- **Versão-alvo:** 0.2.0
- **Tipo de mudança:** feature
- **Impacto no contrato:** none

## 1. Contexto e Motivação
- O backend novo (`backend/app/`) ainda não tem agentes: falta `gerar_json_async` em `llm.py` e o endpoint `POST /pacientes/{id}/agentes/{agente}`. Sem isso, a revisão da equipe (passos 1–3 da demo) não roda e a síntese (C) não tem entrada.
- Pedido original: `specs/sdd-002-agentes/tasks.txt` (task B2 de `docs/tasks/B.md`). Implementação nova, sem reaproveitar `312191e:backend/agentes.py`.
- Rastreabilidade: `docs/01` §1 e §3 (fluxo e camada Agentes), `docs/02` §1 e §2 (fontes e agentes), `docs/03` (schema interno da resposta do agente), `docs/04` §OpenAI.

## 2. Escopo
- **Inclui:**
  - `gerar_json_async(prompt, schema)` em `backend/app/llm.py`, com `get_llm().with_structured_output(schema)` + `ainvoke`.
  - `backend/app/agentes.py` com `router = APIRouter()` e a rota `POST /pacientes/{paciente_id}/agentes/{agente}`, que devolve `RespostaAgente`.
  - Formatação dos registros, cabeçalho do paciente, montagem do prompt, validação/deduplicação de fontes, corte em 3, geração de ids.
  - Log por chamada: agente, paciente, latência, nº de achados e de descartados.
  - `backend/tests/test_agentes.py` (e testes de `gerar_json_async` no mesmo arquivo ou em `test_llm.py`), sem rede.
  - Pedido ao A para registrar o router em `main.py`.
- **Exclui:** cache de demo / `DEMO_CACHE` (B4), ajuste de prompts, `revisao.ts` e painel (B3), síntese (C), qualquer mudança no contrato v1, dependências novas.

## 3. Impacto Arquitetural
- **Módulos afetados:**
  | Arquivo | Dono | Mudança |
  |---|---|---|
  | `backend/app/llm.py` | B | + `gerar_json_async` |
  | `backend/app/agentes.py` | B | novo |
  | `backend/tests/test_agentes.py` | B | novo |
  | `backend/app/main.py` | **A** | + `app.include_router(agentes.router)` (1 linha; pedir ao A) |
- **Posição no fluxo:** prontuário → **4 agentes → validação de fontes** → síntese → nota.
- **Só leitura** de `prontuario.py` (`paciente`, `registros`, `trecho_existe`), `prompts.py` (`carregar_prompt`) e `contrato.py` (`Achado`, `Fonte`, `Gravidade`, `RespostaAgente`).

```
POST /pacientes/{pid}/agentes/{agente}
  │ agente ∉ AGENTES ─────────────────────────────► 404 (sem chamar o modelo)
  │ paciente(pid) ────────────────────────────────► 404 se não existe
  ▼
registros(pid) ─ filtra tipo != "passagem" ─ formatar_registro() por linha
  ▼
prompt = carregar_prompt(agente) + carregar_prompt("comum") + cabecalho(paciente) + linhas
  ▼
llm.gerar_json_async(prompt, RespostaModelo) ──► LLMIndisponivel → handler do main (502/503/504)
  ▼
para cada achado: fontes válidas (trecho_existe) e únicas
  sem fonte → descartados += 1
  ▼
corta em 3 → ids "{agente}-1.." → Achado(agente=...)
  ▼
RespostaAgente{agente, achados, descartados}
```

- **Mock × real:** a chamada passa a ser real (OpenAI via `get_llm`). Nos testes, `gerar_json_async` é substituído por monkeypatch. O cache fica para a B4.

## 4. Contratos e Interfaces
- **Contrato v1:** nenhuma alteração. Usa `RespostaAgente`, `Achado` e `Fonte` como estão.
- **Rota:** `POST /pacientes/{paciente_id}/agentes/{agente}` → `RespostaAgente` (já listada no `AGENTS.md`). O front (`api.ts`, A) só precisa chamar; nenhum tipo novo em `tipos.ts`.
- **`agente` no path é `str`**, não `NomeAgente`: com `Literal` o FastAPI devolveria 422, e a task pede 404.
- **Assinaturas (pseudocódigo):**
  ```
  # llm.py
  async def gerar_json_async(prompt: str, schema: type[T]) -> T
      estruturado = get_llm().with_structured_output(schema)   # json_schema estrito (padrão no langchain-openai 1.8.5)
      try: return await estruturado.ainvoke(prompt)
      except openai.APIError as e: raise traduzir_erro(e)
  # get_llm() sem chave já lança LLMIndisponivel(503) — fica fora do try.

  # agentes.py
  AGENTES = ("clinico", "enfermagem", "farmacia", "nutricao")
  LIMITE = 3
  def formatar_registro(r: Registro) -> str      # "[PR-3 | prescricao | Dia 3 11:30 | Dr. Ricardo Lima] texto"
  def cabecalho(p: Paciente) -> str              # idade, motivo, "hoje é o dia N de internação"
  def montar_prompt(agente, paciente_id) -> str
  def validar(paciente_id, agente, brutos) -> tuple[list[Achado], int]
  router.post("/pacientes/{paciente_id}/agentes/{agente}") async def revisar(...) -> RespostaAgente
  ```
- **Schema da saída estruturada** (interno, `docs/03`; fica em `agentes.py`, não em `contrato.py`):
  ```
  FonteModelo   {registro_id: str, trecho: str}
  AchadoModelo  {titulo: str, gravidade: Gravidade, explicacao: str, acao_sugerida: str, fontes: [FonteModelo]}
  RespostaModelo{achados: [AchadoModelo]}
  ```
  Todos os campos obrigatórios, sem default, lista embrulhada (`docs/03`). Pode reaproveitar `Fonte` do contrato no lugar de `FonteModelo`, já que tem os mesmos campos e nenhum default.
- **Não é BREAKING.**

## 5. Regras de Negócio Aplicáveis
| # | Regra atual | Comportamento após a mudança | Origem em `docs/` |
|---|---|---|---|
| 1 | Todo achado tem `fontes: [{registro_id, trecho}]` | Cada fonte passa em `trecho_existe(pid, registro_id.strip(), trecho)`; inválida é removida | `docs/02` §1.1–1.2 |
| 2 | Achado sem fonte é descartado e conta | Fica fora da lista e incrementa `descartados` | `docs/02` §1.3 |
| 3 | — | Fontes repetidas (mesmo `registro_id` + `normalizar(trecho)`) viram uma só | tasks.txt §2.5 |
| 4 | Máx. 3 achados por agente | Corte em código **depois** da validação (o modelo já ordena por gravidade; o excedente não conta em `descartados`) | `docs/02` §2.1 |
| 5 | `passagem` não entra no prompt | Filtrado antes de formatar | `docs/02` §2.2 |
| 6 | Ids gerados pelo código | `f"{agente}-{i}"`, i = 1.. só entre os que ficaram | `docs/02` §2.3 |
| 7 | Prompts não citam o gabarito | Nenhum texto novo de prompt; o cabeçalho só tem idade, motivo e dia | `docs/02` §2.4 |
| 8 | LLM só no backend, um ponto de criação | `gerar_json_async` usa `get_llm()`; nada cria outro cliente | `docs/01` §3 |

## 6. Critérios de Aceitação
- **Demo:** passos 1–3 do roteiro dependem disto. `POST /pacientes/leito3/agentes/{farmacia,nutricao,clinico,enfermagem}` devolve achados válidos; no leito 3 a farmácia/nutrição devem trazer o risco com PR-3/NU-2/EV-3 nas fontes (checagem manual contra o gabarito, sem tocar nos prompts).
- **Contrato:** resposta `{agente, achados, descartados}`; todo achado com `id`, `agente` e ≥ 1 fonte válida.
- **Erros:** agente `xyz` → 404 sem chamar o modelo; paciente inexistente → 404; sem `OPENAI_API_KEY` → 503 e `/health` continua 200.
- **Desempenho:** cada agente < 15 s com o modelo configurado; as 4 chamadas rodam em paralelo no front (B3), então a revisão sem síntese fica perto do agente mais lento. Sem cache nesta task.
- **Custo:** prompt ≈ 2,5k tokens de entrada (agente ≈ 0,7k + comum ≈ 1,3k + 12 registros ≈ 0,3k + cabeçalho) e ≈ 0,5–0,8k de saída por chamada; 4 chamadas por revisão.
- **Fontes:** 100% dos achados devolvidos passam em `trecho_existe()`.
- **Observabilidade:** `logging.getLogger(__name__).info("agente=%s paciente=%s %.1fs achados=%d descartados=%d", ...)`. Nunca logar a chave nem o prompt inteiro.
- **Fallback:** falha da OpenAI vira 502/503/504 pelo handler do `main.py`; o card do agente mostra erro (B3) e a síntese roda com os outros. O plano B com cache é a B4.
- **Checagens:** `uv run pytest`, `uv run ruff check .` e `uv run ruff format --check .` passam sem internet.

## 7. Plano de Testes
- **Unit (pytest, `backend/tests/test_agentes.py`)**, sempre com `monkeypatch.setattr(agentes.llm, "gerar_json_async", fake)` (importar `from app import llm` em `agentes.py` e chamar `llm.gerar_json_async`, para o monkeypatch pegar). O fake guarda o prompt recebido e devolve um `RespostaModelo` fixo.
  1. `formatar_registro` gera exatamente `[PR-3 | prescricao | Dia 3 11:30 | Dr. Ricardo Lima] <texto>`.
  2. Registro `passagem` (adicionado com `adicionar_registro`, removido no fim) não aparece no prompt; os demais IDs aparecem; cabeçalho traz o dia de internação.
  3. Fonte com trecho inexistente é removida e o achado fica com as válidas.
  4. Fonte com `registro_id` inexistente é removida.
  5. Achado com todas as fontes inválidas é descartado e `descartados == 1`.
  6. Fontes duplicadas viram uma.
  7. Ids em sequência só entre os que ficaram (`farmacia-1`, `farmacia-2`, mesmo com um descartado no meio).
  8. Mais de 3 válidos → só 3 voltam.
  9. Lista vazia do modelo → `achados == []`, `descartados == 0`, 200.
  10. Agente `xyz` → 404 e o fake não foi chamado.
  11. Paciente inexistente → 404.
  12. Fake lançando `LLMIndisponivel(504, ...)` → 504.
  13. Sem monkeypatch e com `settings(openai_api_key=None)` → 503 (fixture `settings` do `conftest.py`).
  14. Prompts (`backend/prompts/*.md`) não contêm nenhum termo do gabarito (insulina, jejum, creatinina, clonazepam, endoscopia, metformina, cetoprofeno).
- **`gerar_json_async`:** `monkeypatch` de `llm.get_llm` com um fake cujo `with_structured_output(schema)` devolve um objeto com `ainvoke` (a) que retorna uma instância do schema e (b) que lança `openai.APITimeoutError` → `LLMIndisponivel(504)`. Reusar `erro_timeout()`/`erro_status()` de `test_api.py` (copiar ou mover para o `conftest.py`, combinando com o A).
- **Avaliação (manual, com chave):** rodar os 4 agentes no leito 3 e no leito 5; anotar por agente quantos achados, quantos descartados e quais itens do gabarito apareceram. Leito 5: no máximo um achado baixo no total. Se falhar, ajustar critério do prompt (fora desta task), nunca o gabarito.
- **Smoke manual:** `uv run fastapi dev app/main.py` e `curl -X POST localhost:8000/pacientes/leito3/agentes/farmacia`; repetir com `xyz` e sem a chave no `.env`.

## 8. Dependências e Riscos
| Risco | Probabilidade | Impacto | Mitigação |
|---|---|---|---|
| A não registra o router a tempo | média | alto | Avisar no grupo logo no início; é 1 linha em `main.py` |
| Modelo devolve trechos parafraseados e tudo é descartado | média | alto | `comum.md` já insiste no trecho literal; medir `descartados` na avaliação manual e, se alto, ajustar o prompt (task separada) |
| Modelo de raciocínio rejeita `temperature` (`config.openai_temperature = 0` é passado em `get_llm`, e `docs/04` diz para não passar) | média | médio | Se der erro 400, pedir ao A para tornar a temperatura opcional; não é deste escopo |
| Timeout de 30 s × `max_retries=2` deixa um agente lento travar o card por ~90 s | baixa | médio | Medir na avaliação; ajuste de config é com o A |
| Saída estruturada falha ao parsear (recusa/JSON inválido) e vira 500 | baixa | médio | Em `gerar_json_async`, capturar também `ValidationError`/`OutputParserException` → `LLMIndisponivel(502, "Resposta inválida do modelo")` |
| `docs/04` descreve a API antiga (`responses.parse`, `ErroLLM`, `dict`) | — | baixo | Vale o `AGENTS.md`; avisar a Gabi para atualizar o `docs/04` |
| Estado em memória do prontuário vaza entre testes | média | baixo | Testes que adicionam registro removem com `remover_registro` (ou chamam `prontuario.carregar()`) |

## 9. Perguntas em Aberto (bloqueantes)
Nenhuma. Decisões tomadas pelo plano (avisar no grupo se alguém discordar):
- Corte em 3 **depois** da validação, e o excedente não conta em `descartados`.
- `gerar_json_async` devolve a instância Pydantic (não `dict`), como no tasks.txt.
- Cabeçalho sem nome nem leito do paciente (só idade, motivo e dia), para economizar tokens.

## 10. Checklist de Conformidade
- [x] Todas as decisões citam `docs/`.
- [x] Nenhum código de produção foi escrito.
- [x] A seção 6 foi preenchida de verdade.
- [x] As mudanças de contrato estão na seção 4 e no "Impacto no contrato" (nenhuma).
- [x] A regra `{registro_id, trecho}` foi preservada.
- [x] Sem dados reais e sem exposição da chave.
- [x] Os donos dos arquivos tocados foram identificados (`main.py` é do A).
- [x] As perguntas em aberto foram esgotadas.
