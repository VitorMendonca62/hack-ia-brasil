# Task: Montar o agente de enfermagem com tools e o POST /voz

- **Slug:** agente-voz
- **Parte do time:** B
- **Autor do plano:** Code-Planner (SDD)
- **Data:** 2026-11-28
- **Status:** ready
- **Versão-alvo:** 0.2.0
- **Tipo de mudança:** feature
- **Impacto no contrato:** none (usa o contrato v2 da task 001 sem mudar nada)

> O template da skill ainda fala dos 4 agentes e dos `docs/01-04`. O `AGENTS.md` vale mais, então a rastreabilidade
> aponta para o `AGENTS.md` e para o `docs/05` (o relatório técnico novo).

## 1. Contexto e Motivação

- Hoje o backend só tem o `/chat` de teste (grafo de um nó com o prompt `clinico.md`). Não existe agente com tools, nem `/voz`.
- O produto novo precisa de **um agente** que escute o enfermeiro e aja no prontuário: registrar evolução, resumir paciente com fontes e disparar a passagem de plantão.
- Pedido original: `specs/tasks.txt`, TASK 002 (cópia em `specs/sdd-002-agente-voz/tasks.txt`).
- Rastreabilidade: `AGENTS.md` ("O produto", "O agente (B)", "Regras que valem para todo mundo", "Funções compartilhadas"); `docs/05` §5 (agente e tools), §6 (transcrição), §12 (segurança).

## 2. Escopo

**Inclui**
- `llm.py`: `gerar_json_async(prompt, schema)` e `transcrever(arquivo, nome, vocabulario)`.
- `backend/prompts/assistente.md` (papel do agente) e `backend/prompts/resumo.md` (prompt do `resumir_paciente`), carregados em `prompts.py`.
- `backend/prompts/enfermagem.md` reescrito só com os **critérios** (sem o formato de "achado"), para ser lido pelo resumo (B) e pela passagem (C).
- `ferramentas.py`: as 7 tools da tabela do `AGENTS.md`, com `response_format="content_and_artifact"`.
- `assistente.py`: `create_react_agent` + `responder(...) -> RespostaVoz`.
- `voz.py`: `APIRouter` com `POST /voz` e `POST /voz/texto`.
- Apagar `backend/prompts/clinico.md`, `farmacia.md` e `nutricao.md`; o `/chat` passa a usar `assistente.md` como prompt de sistema.
- Testes sem internet: `backend/tests/test_voz.py` e `backend/tests/test_ferramentas.py`.

**Exclui**
- Streaming, memória de conversa entre requisições, cache de demo (task 008), frontend (task 006).
- `passagem.py` (C, task 003): aqui ele só é chamado. Nos testes, é trocado por um falso.
- Qualquer mudança em `contrato.py`, `prontuario.py`, `enfermeiros.py` ou `main.py` (A).

## 3. Impacto Arquitetural

| Arquivo | Dono | O que muda |
|---|---|---|
| `backend/app/llm.py` | B | + `gerar_json_async`, `transcrever` |
| `backend/app/prompts.py` | B | carrega `assistente`, `resumo`, `enfermagem`; `SYSTEM_PROMPT` deixa de ser `clinico` |
| `backend/app/ferramentas.py` | B | **novo** |
| `backend/app/assistente.py` | B | **novo** |
| `backend/app/voz.py` | B | **novo** (`router`) |
| `backend/prompts/assistente.md`, `resumo.md` | B | **novos** (`resumo.md` não está na tabela de donos: avisar o A para incluir como B) |
| `backend/prompts/enfermagem.md` | B | só critérios; C lê esse arquivo no `passagem.md` |
| `backend/prompts/clinico.md`, `farmacia.md`, `nutricao.md` | B | apagados |
| `backend/prompts/comum.md` | sem dono na tabela | fica sem uso depois desta task; **não** apagar sem perguntar no grupo |
| `backend/app/graph/*` | B | sem mudança de código; só passa a importar o novo `SYSTEM_PROMPT` |
| `backend/app/main.py` | A | o A faz `include_router(voz.router)` (combinado na task 001) |

Usa, sem editar: `prontuario.paciente`, `registros`, `adicionar_registro`, `fontes_validas` (A); `enfermeiros.enfermeiros`, `enfermeiro` (A); `passagem.preparar`, `entregar` (C).

```
POST /voz (multipart) ──► voz.py ── transcrever(bytes, nome, vocabulario) ──┐
POST /voz/texto (json) ─► voz.py ───────────────────────────────────────────┤ texto
                                                                            ▼
                     assistente.responder(texto, enfermeiro_id, paciente_id, modo, transcricao)
                                   │ config.configurable = {enfermeiro_id, paciente_id, transcricao}
                                   ▼
                     create_react_agent(get_llm(), FERRAMENTAS, prompt=assistente.md), recursion_limit 12
                                   │ tool_calls
       ┌──────────────┬────────────┼──────────────────┬─────────────────────┬──────────────────┐
 listar_pacientes  ler_prontuario  registrar_evolucao  resumir_paciente      preparar_passagem  entregar_passagem
 listar_enfermeiros     │          adicionar_registro  gerar_json_async      passagem.preparar  passagem.entregar
                        │          (rascunho)          → fontes_validas      (C)                (C)
                        ▼                                    ▼
                 ToolMessage(content=texto p/ modelo, artifact=objeto do contrato)
                                   │
                                   ▼
       RespostaVoz {transcricao, resposta, acoes, fontes, registros, passagem}
```

**Mock vs. real:** o LLM, a transcrição e o `passagem.py` são reais em execução e falsos nos testes. Nada de mock na demo.

## 4. Contratos e Interfaces

Nenhum modelo novo em `contrato.py`. Usa `Registro`, `Fonte`, `Ponto`, `Passagem`, `AcaoVoz`, `RespostaVoz`, `PedidoVozTexto` da task 001.

### 4.1. `llm.py`

```
async def gerar_json_async(prompt: str, schema: type[BaseModel]) -> dict
    llm = get_llm().with_structured_output(schema)
    try: saida = await llm.ainvoke(prompt)
    except openai.APIError as exc: raise traduzir_erro(exc)
    return saida.model_dump()

async def transcrever(arquivo: bytes, nome: str, vocabulario: str) -> str
    cliente = openai.AsyncOpenAI(api_key, timeout, max_retries do config)   # 503 se não houver chave
    r = await cliente.audio.transcriptions.create(
            model=settings.openai_transcribe_model, file=(nome, arquivo),
            language="pt", prompt=vocabulario)
    erros openai.APIError → traduzir_erro
    return r.text
```

Obs.: a task 002 no `tasks.txt` dá a assinatura `transcrever(arquivo: bytes, nome: str, vocabulario: str)`; o `AGENTS.md` lista `transcrever(arquivo, vocabulario)`. Fica a da task (o `nome` com extensão é o que a OpenAI usa para saber o formato do webm). Pedir ao A para atualizar a linha do `AGENTS.md`.

### 4.2. `ferramentas.py`

Cada tool: `@tool(response_format="content_and_artifact")`, docstring de uma linha, último parâmetro `config: RunnableConfig` (o LangGraph injeta e o modelo não vê). Retorna `(texto_para_o_modelo, artifact)`.

| Tool | Assinatura (o que o modelo vê) | content | artifact |
|---|---|---|---|
| `listar_pacientes` | `()` | `"leito3: José ..., leito 3, 68 anos, pneumonia"` por linha | `None` |
| `ler_prontuario` | `(paciente_id, tipos: list[str] \| None, desde_dia: int \| None)` | registros no formato `[ID \| tipo \| Dia N HH:MM \| autor] texto` | `None` |
| `registrar_evolucao` | `(paciente_id, texto)` | `"Registrou EN-3 em rascunho."` | `Registro` |
| `resumir_paciente` | `(paciente_id)` | os pontos validados, um por linha, com os ids das fontes | `{"pontos": [Ponto]}` |
| `listar_enfermeiros` | `()` | `"marcos: Enf. Marcos Oliveira (dia)"` por linha | `None` |
| `preparar_passagem` | `(para, paciente_ids: list[str])` | `"Passagem PS-1 preparada: ..."` | `Passagem` |
| `entregar_passagem` | `(passagem_id)` | `"Passagem PS-1 entregue para ..."` | `Passagem` |

Pseudocódigo das que escrevem:

```
registrar_evolucao(paciente_id, texto, config):
    sessao = config["configurable"]
    p = paciente(paciente_id)                          # KeyError/404 → "Paciente não encontrado"
    autor = enfermeiro(sessao["enfermeiro_id"]).nome   # nunca do modelo
    ditado = sessao.get("transcricao") or ""
    corpo = texto + (f"\n\nDitado: {ditado}" if ditado else "")
    reg = adicionar_registro(paciente_id, {tipo: "enfermagem", status: "rascunho",
                             dia: p.dia_internacao, hora: agora_hhmm(), autor, texto: corpo})
    return f"Registrou {reg.id} em rascunho.", reg

resumir_paciente(paciente_id, config):
    prompt = PROMPT_RESUMO.format(criterios=ENFERMAGEM, prontuario=formatar(registros(paciente_id)))
    bruto = await gerar_json_async(prompt, SaidaResumo)        # SaidaResumo = {pontos: [Ponto]}, local ao ferramentas.py
    pontos = []
    for ponto in bruto["pontos"]:
        fontes = fontes_validas(paciente_id, ponto["fontes"])  # sem transcrição: resumo só cita registro
        if fontes: pontos.append(Ponto(texto=ponto["texto"], fontes=fontes))
    log: paciente, nº de pontos, nº descartados
    return texto_dos_pontos, {"pontos": pontos}

preparar_passagem(para, paciente_ids, config):
    try: ps = await passagem.preparar(de=sessao["enfermeiro_id"], para, paciente_ids, sessao["transcricao"] or texto)
    except ValueError as e: return f"Não foi possível preparar: {e}", None   # o agente pergunta
    return f"Passagem {ps.id} preparada ...", ps
```

As tools assíncronas (`resumir_paciente`, `preparar_passagem`, `entregar_passagem`) são `async def`. Erros de validação (paciente ou enfermeiro inexistente, `ValueError` do C) voltam como texto; `LLMIndisponivel` sobe e vira 502/503/504 (não adianta o agente seguir sem o modelo).

`SaidaResumo` não entra no `contrato.py` porque não sai na API, só é o schema do `with_structured_output`.

### 4.3. `assistente.py`

```
def montar(llm=None):
    return create_react_agent(llm or get_llm(), FERRAMENTAS, prompt=PROMPT_ASSISTENTE)

async def responder(texto, enfermeiro_id, paciente_id=None, modo=None, transcricao="", agente=None) -> RespostaVoz:
    enfermeiro(enfermeiro_id)                          # 404 antes de chamar o modelo
    fala = texto
    if paciente_id: fala += f"\n\n(Paciente aberto na tela: {paciente_id})"
    if modo == "passagem": fala += "\n\n(O enfermeiro apertou 'Passar plantão': esta fala é uma passagem de plantão.)"
    config = {"configurable": {enfermeiro_id, paciente_id, transcricao: transcricao or texto}, "recursion_limit": 12}
    try: estado = await (agente or montar()).ainvoke({"messages": [("user", fala)]}, config)
    except GraphRecursionError: ver risco R5
    return montar_resposta(estado["messages"], transcricao or texto)

def montar_resposta(mensagens, transcricao) -> RespostaVoz:
    pareia cada tool_call do AIMessage com o ToolMessage de mesmo tool_call_id
    acoes     = [AcaoVoz(tool=nome, argumentos=args, resultado=tool_msg.artifact serializado ou tool_msg.content)]
    registros = só os Registro criados por registrar_evolucao (os PA-n o front vê ao rebuscar o prontuário)
    fontes    = todas as fontes dos pontos do resumir_paciente (sem repetir)
    passagem  = o último artifact Passagem (o entregue vence o preparado)
    resposta  = conteúdo do último AIMessage
```

Decisão sobre os pontos do resumo: o `RespostaVoz` v2 não tem campo `pontos`. Eles vão em `acoes[i].resultado = {"pontos": [...]}` da ação `resumir_paciente`, e `RespostaVoz.fontes` traz a união das fontes. A task 006 (também B) lê os pontos daí. Isso depende de `AcaoVoz.resultado` aceitar objeto (`dict | str | None` ou `Any`) na task 001; confirmar com o A no Merge 1. Se for `str`, serializar em JSON e o front faz `JSON.parse` (sem mudar contrato).

### 4.4. `voz.py`

```
router = APIRouter()
MAX_BYTES = 25 * 1024 * 1024

@router.post("/voz/texto") async def voz_texto(pedido: PedidoVozTexto) -> RespostaVoz:
    return await responder(pedido.texto, pedido.enfermeiro_id, pedido.paciente_id, pedido.modo)

@router.post("/voz") async def voz(arquivo: UploadFile, enfermeiro_id: Form, paciente_id: Form | None, modo: Form | None) -> RespostaVoz:
    dados = await arquivo.read();  len > MAX_BYTES → 413;  vazio → 400
    vocabulario = vocabulario_de(enfermeiro_id)        # nomes dos pacientes da escala + textos das prescrições
    texto = await transcrever(dados, arquivo.filename or "audio.webm", vocabulario)
    if not texto.strip(): 422 "Não entendi o áudio"
    return await responder(texto, enfermeiro_id, paciente_id, modo, transcricao=texto)
```

O limite de 2 min é aplicado no navegador (task 006); no servidor vale o de 25 MB (limite da OpenAI), porque medir a duração do webm exigiria ffprobe (dependência nova).

`vocabulario_de` usa só `enfermeiro(...).leitos`, `paciente(...)` e `registros(...)` filtrando `tipo == "prescricao"`, cortado em ~800 caracteres (o `prompt` da transcrição aceita pouco texto; cortar pelo fim, que tem a prescrição mais recente). É contexto do próprio prontuário, permitido pelo `docs/05` §6.

### 4.5. Rotas

| Rota | Função | Front (`api.ts`, A) |
|---|---|---|
| `POST /voz` | `voz.voz` | `enviarVoz(FormData)` (task 001) |
| `POST /voz/texto` | `voz.voz_texto` | `enviarTexto(...)` (task 001) |

Nada **breaking**.

## 5. Regras de Negócio Aplicáveis

| # | Regra atual | Comportamento após a mudança | Origem |
|---|---|---|---|
| 1 | Sem fonte, sem frase | `resumir_paciente` passa cada ponto em `fontes_validas`; ponto sem fonte sai. O prompt do assistente manda a resposta final ser **uma linha curta** apontando para o resumo, sem repetir os pontos com outras palavras (assim não aparece frase sem fonte na tela) | AGENTS.md regra 1; docs/05 §12.1 |
| 2 | Humano no circuito | `registrar_evolucao` só cria `status: "rascunho"`; nenhuma tool assina | AGENTS.md regra 2 |
| 3 | Identidade pelo código | autor = `enfermeiro(config.enfermeiro_id).nome`; `de` da passagem = `config.enfermeiro_id`. O modelo só preenche `para`, conferido pelo C | AGENTS.md regra 3; docs/05 §5.3 |
| 4 | Ditado não ganha coisa nova | o texto reescrito + `"\n\nDitado: <transcrição>"` no fim, para auditoria | docs/05 §12.3; TASK 002 item 3 |
| 5 | Nada de fingir | `assistente.md`, `resumo.md` e `enfermagem.md` sem insulina, jejum, NPH, creatinina, metformina, cetoprofeno, clonazepam, endoscopia. `grep` no teste | AGENTS.md regra 4 |
| 6 | Tela só mostra o que o agente fez | `acoes` sai dos `tool_calls` reais do histórico | AGENTS.md regra 4; docs/05 §5.1 |
| 7 | Limites do agente | `recursion_limit` 12, `temperature` 0 (já no config), tool que falha por validação devolve texto | docs/05 §12.5 |
| 8 | Passagem detectada pelo modelo | prompt descreve quando é passagem; `modo: "passagem"` força | AGENTS.md "O agente"; docs/05 §5.3 |

Sobre a regra 5: o `enfermagem.md` atual traz dois exemplos ("medicamento que reduz o nível de alerta num paciente que já estava confuso", "medicamento que pode reduzir a diurese de quem já urina pouco") que descrevem quase exatamente dois casos do gabarito. Na reescrita, os exemplos saem e os critérios ficam gerais (os 4 critérios do `AGENTS.md`). Se depois disso o resumo deixar de achar um ponto, ajustar a redação do critério, nunca citar o caso.

## 6. Critérios de Aceitação

- **Demo (passos 1 e 2):** com Paula e o leito 3 aberto, `POST /voz/texto {"texto": "leito 3, três da manhã, paciente desorientado, tentou sair do leito, grades elevadas", "enfermeiro_id": "paula", "paciente_id": "leito3"}` cria EN-3 em rascunho com autor "Enf. Paula Martins" e devolve `acoes[0].tool == "registrar_evolucao"`. "como está o leito 3?" devolve pontos com fontes válidas cobrindo os 3 pontos do gabarito.
- **Demo (passo 3):** "passando o plantão pro Marcos, leito 3 ..." chama `preparar_passagem(para="marcos", paciente_ids=["leito3"])` e depois `entregar_passagem`, e `RespostaVoz.passagem.status == "entregue"` (depende da task 003).
- **Desempenho:** `/voz/texto` de evolução < 8 s; resumo < 15 s (1 chamada do agente + 1 `gerar_json_async` + resposta final). Prontuário do leito 3 tem 12 registros curtos (< 2 mil tokens), cabe inteiro no prompt; `desde_dia` existe para prontuário maior.
- **Custo:** `OPENAI_MODEL` do `.env`. Evolução ≈ 2 chamadas (~3k tokens). Resumo ≈ 3 chamadas (~8k tokens). Passagem: 3 chamadas do agente + as do C.
- **Fontes:** 100% dos pontos devolvidos passam em `fontes_validas`; nenhum ponto sem fonte.
- **Observabilidade:** `logging` em `assistente.responder` (tempo total, tools chamadas) e em `resumir_paciente` (pontos, descartados). Nunca logar a chave nem o áudio.
- **Fallback:** OpenAI fora → `LLMIndisponivel` → 502/503/504 com a mensagem do `traduzir_erro`; o front mostra erro com "Tentar de novo" (006). Microfone falhou → `/voz/texto`. Rede do palco → `DEMO_CACHE=ler` (008).

## 7. Plano de Testes

Sem internet. LLM falso = subclasse de `FakeMessagesListChatModel` com `bind_tools` retornando `self` (a classe original lança `NotImplementedError` no `bind_tools`, conferido no ambiente). `gerar_json_async`, `transcrever` e `passagem.preparar/entregar` trocados com `monkeypatch`. O `prontuario.carregar()` roda antes de cada teste para zerar os registros em memória (fixture no `conftest.py`, que é do dono do módulo testado: combinar com o A se precisar mexer no `conftest` dele; preferir fixture local no `test_voz.py`).

**`backend/tests/test_ferramentas.py`**
- `registrar_evolucao` cria `EN-3`, `status == "rascunho"`, `autor == "Enf. Paula Martins"` mesmo se o modelo tentar mandar outro autor, e o texto termina com `Ditado: ...`.
- `registrar_evolucao` com paciente inexistente devolve texto de erro e não cria nada.
- `resumir_paciente` com `gerar_json_async` falso devolvendo 3 pontos: um com fonte válida, um com `trecho` inventado, um com `registro_id` inexistente → sobra 1 ponto, 2 descartados.
- `resumir_paciente` com ponto que tem uma fonte boa e uma ruim → fica com a boa.
- `preparar_passagem` com `passagem.preparar` lançando `ValueError` → devolve texto, sem exceção.

**`backend/tests/test_voz.py`**
- `/voz/texto` evolução: LLM falso faz `tool_call registrar_evolucao` e depois responde → 200, `acoes[0].tool`, `registros[0].id == "EN-3"`.
- `/voz/texto` resumo: `acoes` traz `resumir_paciente` com `resultado.pontos`; `fontes` sem fonte inventada.
- `/voz/texto` passagem com `modo: "passagem"`: a fala enviada ao modelo contém o aviso de passagem; as tools são chamadas na ordem `preparar_passagem`, `entregar_passagem`; `passagem.status == "entregue"`.
- `/voz/texto` com `para` inválido: a tool devolve erro, o modelo falso responde "Para quem é a passagem?", status 200.
- `/voz/texto` com `enfermeiro_id` inexistente → 404 sem chamar o modelo.
- `/voz` multipart: `transcrever` falso devolve a frase de evolução → mesmo resultado do `/voz/texto` e `transcricao` preenchida; o `vocabulario` recebido contém o nome do paciente do leito 3.
- `/voz` com arquivo > 25 MB → 413; transcrição vazia → 422.
- `/voz/texto` com o LLM falso lançando `RateLimitError` → 503 (reaproveita `erro_status` do `test_api.py`).
- Prompts: nenhum arquivo em `backend/prompts/` contém as palavras do gabarito (lista da regra 5).
- `test_api.py` continua passando (o `SYSTEM_PROMPT` muda de arquivo, o teste compara com a constante).

**Avaliação (com chave, manual, antes do checkpoint):** rodar "como está o leito 3?" 3 vezes e anotar quantos dos 3 pontos do gabarito saíram e quantos pontos extras apareceram no leito 3. Mesmo para o leito 5: esperado 0 pontos graves. Se faltar ponto, ajustar o critério no `enfermagem.md`.

**Smoke manual:** passos 1, 2 e 3 da demo com `curl` em `/voz/texto`; depois com um webm gravado no Chrome em `/voz`.

**Checagens:** `cd backend && uv run pytest`, `uv run ruff check .`, `uv run ruff format --check .`.

## 8. Dependências e Riscos

| # | Risco | Probabilidade | Impacto | Mitigação |
|---|---|---|---|---|
| R1 | Task 001 (contrato v2, `enfermeiros.py`, `fontes_validas`) atrasa. Hoje a `a-prontuario` ainda está no v1 | média | alto | Começar por `llm.py`, prompts e testes do agente com uma tool só (`ler_prontuario`, que só usa o que já existe). Plugar `registrar_evolucao`/`resumir_paciente` assim que o Merge 1 entrar. Não criar cópia local do contrato |
| R2 | `passagem.py` (C) não está pronto no checkpoint | média | médio | `preparar_passagem`/`entregar_passagem` importam `passagem` dentro da função; testes usam falso. Combinar com o C a assinatura `async def preparar(...)` (é async porque usa `gather`) |
| R3 | `create_react_agent` está deprecado no LangGraph 1.x (aviso para usar `langchain.agents.create_agent`, pacote `langchain` que não está no `uv.lock`) | certa | baixo | Manter `create_react_agent` (é o que o `AGENTS.md` pede e funciona no `langgraph-prebuilt 1.1.3`); silenciar o aviso no `pytest` via `filterwarnings` no `pyproject.toml` (A) ou deixar o aviso |
| R4 | Modelo parafraseia o resumo na resposta final e cria frase sem fonte | média | alto | Prompt manda resposta de 1 linha depois do `resumir_paciente`; a tela mostra os pontos validados, não a paráfrase. Conferir na avaliação manual |
| R5 | Agente entra em loop e estoura `recursion_limit` | baixa | médio | Capturar `GraphRecursionError` e devolver 200 com `resposta = "Não consegui concluir. Tente de novo."` e `acoes` vazia (o estado parcial se perde; o que já foi gravado aparece quando o front rebusca o prontuário) |
| R6 | Agente não percebe a passagem sem o botão | média | médio | `modo: "passagem"` como plano B (corte 1 do cronograma). Testar com o áudio da Gabi antes do freeze |
| R7 | Transcrição erra nome de remédio ou de enfermeiro ("Marcus") | média | médio | `vocabulario` com nomes da escala, nomes dos pacientes e prescrições; `listar_enfermeiros` deixa o modelo casar o nome aproximado |
| R8 | Resumo não acha um dos 3 pontos do gabarito depois de tirar os exemplos do `enfermagem.md` | média | alto | Ajustar a redação dos critérios (ex.: "cruze cada prescrição vigente com o que a nutrição e a enfermagem registraram depois dela"), nunca citar o caso |
| R9 | `with_structured_output` com schema que tem lista aninhada falha no modo estrito | baixa | médio | `SaidaResumo` só com `str` e listas de `Ponto`/`Fonte`; testar uma vez com a chave real |
| R10 | `hora` da evolução é a do relógio (ex.: 15:30 no palco) e não a da madrugada | certa | baixo | Aceitar: é a hora real do registro, a madrugada fica no texto. Não deixar o modelo escolher a hora |

Sem dependência nova: `langgraph-prebuilt 1.1.3`, `openai 3.60.0` e `python-multipart 0.0.34` já estão no `uv.lock`.

## 9. Perguntas em Aberto (bloqueantes)

Nenhuma bloqueante. Itens para confirmar no grupo, já com a decisão padrão deste plano:

- `AcaoVoz.resultado` aceita objeto? Padrão: sim (`dict | str | None`); se o A definir `str`, vai JSON (§4.3).
- `passagem.preparar` e `entregar` são `async`? Padrão: `preparar` async, `entregar` sync (§8 R2).
- `resumo.md` entra na tabela de donos como B; `comum.md` fica até alguém decidir apagar.
- Linha do `transcrever` no `AGENTS.md` passa a ser `transcrever(arquivo, nome, vocabulario)`.

## 10. Checklist de Conformidade

- [x] Todas as decisões citam `AGENTS.md` ou `docs/05` (os `docs/01-04` não valem mais).
- [x] Nenhum código de produção foi escrito.
- [x] A seção 6 foi preenchida de verdade.
- [x] Sem mudança de contrato; "Impacto no contrato: none".
- [x] A regra `{registro_id, trecho}` foi preservada (`fontes_validas` em todo ponto).
- [x] Sem dados reais e sem exposição da chave (nada de chave ou áudio em log).
- [x] Os donos dos arquivos tocados foram identificados (só arquivos de B; `main.py` é do A).
- [x] As perguntas em aberto foram esgotadas (as restantes têm decisão padrão).

## 11. Adendo na implementação: paciente pelo nome falado

Pedido do B durante a implementação: o enfermeiro diz o nome do paciente no áudio ("seu José", "dona Maria do 5") e o sistema tem que achar o paciente.

- `ferramentas.resolver_paciente(referencia) -> (paciente_id | None, erro)`: aceita id (`leito3`), número do leito ("leito 3", "o do 3") ou nome, sem acento, ignorando "seu", "dona" etc., com tolerância a erro de transcrição (`difflib`, sem dependência nova).
- `ler_prontuario`, `registrar_evolucao`, `resumir_paciente` e `preparar_passagem` passam o `paciente_id` recebido do modelo por ela. O nome da tool e do argumento não mudam (tabela do `AGENTS.md`).
- Nome desconhecido, ambíguo ou nome e leito que não batem ("José do leito 5") voltam como texto para o agente perguntar; nada é gravado.
- O prompt do assistente manda passar o que foi falado e diz que o paciente falado vence o paciente aberto na tela.
- `AcaoVoz.resultado` é `str` no contrato: o artifact vai serializado em JSON (o resumo fica em `{"pontos": [...]}`).
