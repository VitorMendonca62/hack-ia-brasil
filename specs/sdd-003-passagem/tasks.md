# Task: Montar a passagem de plantão por paciente, com entrega e ciente

- **Slug:** passagem
- **Parte do time:** C
- **Autor do plano:** Code-Planner (SDD)
- **Data:** 2026-11-28
- **Status:** ready
- **Versão-alvo:** 0.2.0
- **Tipo de mudança:** feature
- **Impacto no contrato:** none (usa `Passagem`, `PassagemPaciente`, `NotaIPASS`, `Ponto`, `Fonte` e `PedidoCiente` da task 001 sem mudar nada)

> O template da skill ainda fala dos 4 agentes e dos `docs/01-04`. O `AGENTS.md` vale mais, então a rastreabilidade aponta para o `AGENTS.md` e para o `docs/05`.

## 1. Contexto e Motivação
- Hoje a passagem de plantão da enfermagem é verbal e depende da memória de quem sai; o que não foi dito se perde, e o que foi dito não fica registrado (`docs/05` §2).
- O produto precisa transformar a fala de quem sai numa nota I-PASS por paciente, em que cada ponto cita o prontuário ou o próprio áudio, e entregar para quem assume, que dá ciente (`AGENTS.md` › "O produto", item 3).
- Não existe `passagem.py`. A síntese antiga (`22fc461:backend/sintese.py`) serve de base só para a montagem da nota e para a substituição do rascunho (`AGENTS.md` › "Situação atual").
- Pedido original: `specs/tasks.txt`, TASK 003.
- Rastreabilidade: `AGENTS.md` › "Regras" 1–4, "Contrato v2", "Endpoints", "Funções compartilhadas" (`app/passagem.py`), "Demo" passos 3 e 4; `docs/05` §3.3, §7.1, §7.2 e §12.

## 2. Escopo
**Inclui**
- `backend/prompts/passagem.md`: instruções para escrever a passagem I-PASS de **um** paciente, a partir do prontuário e da fala de quem sai.
- `backend/app/passagem.py`:
  - passagens em memória, com ids `PS-1`, `PS-2`...;
  - as funções `preparar`, `entregar`, `passagens_para` e `ciente`;
  - um `APIRouter` com `GET /enfermeiros/{id}/passagens`, `GET /passagens/{id}` e `POST /passagens/{id}/ciente`.
- `backend/tests/test_passagem.py`, que roda sem internet, com `gerar_json_async` falso.

**Exclui**
- `transcricao.py`: não é criado. A transcrição fica no `llm.transcrever` (B), conforme o `sdd-002` §4.1.
- As tools `preparar_passagem` e `entregar_passagem`, que são do B (`sdd-002` §4.2). Aqui elas só são consumidas.
- O cache de demo (task 008). O prefixo `passagem_` dos arquivos de cache fica reservado para ela.
- O frontend: `NotaPassagem` e `MeuPlantao` (task 007).
- Notificação real (push, WhatsApp, e-mail), login e o aviso à coordenação depois de 15 minutos.
- Qualquer mudança em `contrato.py`, `prontuario.py`, `enfermeiros.py` ou `main.py` (A). O `main.py` já registra `app.passagem.router` sozinho (task 001).

## 3. Impacto Arquitetural
| Arquivo | Dono | O que muda |
|---|---|---|
| `backend/app/passagem.py` | C | **novo** (`router`) |
| `backend/prompts/passagem.md` | C | **novo** |
| `backend/tests/test_passagem.py` | C | **novo** |
| `backend/prompts/enfermagem.md` | B | só é **lido** (os critérios entram no prompt da passagem); o B reescreve no `sdd-002` |

Usa sem editar:
- do A: `prontuario.paciente`, `registros`, `buscar_registro`, `fontes_validas`, `substituir_rascunho_passagem`, `normalizar`, `enfermeiros.enfermeiros` e `enfermeiro`;
- do B: `llm.gerar_json_async` e `prompts.carregar_prompt`.

```
 voz.py / ferramentas.preparar_passagem (B)
        │ preparar(de, para, paciente_ids, transcricao)
        ▼
 passagem.preparar ── valida para / de / escala ── ValueError → texto para o agente
        │ id = PS-n ; audio_id = "AUDIO-PS-n"
        │ para cada leito da escala de `de` (asyncio.gather):
        │     prompt = passagem.md + critérios (enfermagem.md) + paciente + prontuário (sem "passagem")
        │              + fala (se mencionado) ou "não mencionado"
        │     bruto  = llm.gerar_json_async(prompt, NotaModelo)
        │     pontos/acoes: fontes_validas(paciente_id, fontes, transcricao); vazio sai
        │     registro = substituir_rascunho_passagem(paciente_id, {tipo: "passagem", status: "rascunho", nota})
        ▼
 Passagem{status: "rascunho"} ── entregar ──► "entregue" ── ciente ──► "ciente"
                                                 │                        │
                     GET /enfermeiros/{para}/passagens        PA-n viram "assinado"
```

**Mock vs. real:** o LLM é real em execução e falso nos testes. Nada de mock na demo.

## 4. Contratos e Interfaces
Nenhum modelo novo no `contrato.py`.

### 4.1. Schema do modelo (local ao `passagem.py`, não sai na API)
```
FonteModelo{registro_id: str, trecho: str}
ItemModelo{texto: str, fontes: [FonteModelo]}
NotaModelo{gravidade_geral: "estavel"|"atencao"|"instavel", resumo: str,
           pontos: [ItemModelo], acoes: [ItemModelo], contingencias: str}
```
Todos os campos são obrigatórios e não há `sintese_receptor`: é o código que põe `""`. Isso mantém o schema compatível com o modo estrito do `with_structured_output` (`sdd-002` R9).

### 4.2. Funções (`AGENTS.md` › "Funções compartilhadas" › `app/passagem.py`)
```
async def preparar(de: str, para: str, paciente_ids: list[str], transcricao: str) -> Passagem
    escala = {e.id: e for e in enfermeiros()}
    de ∉ escala                       → ValueError("Enfermeiro <de> não encontrado")
    para ∉ escala                     → ValueError("Não achei o enfermeiro <para>")
    para == de                        → ValueError("A passagem precisa ser para outro enfermeiro")
    pid ∈ paciente_ids ∉ escala[de].leitos → ValueError("Leito <pid> não está na sua escala")
    id = proximo_id(); audio_id = f"AUDIO-{id}"
    notas = await gather(nota_paciente(pid, pid in paciente_ids, transcricao, audio_id)
                         for pid in escala[de].leitos)
    para cada (pid, nota): registro = substituir_rascunho_passagem(pid, {
        tipo: "passagem", status: "rascunho", dia: paciente(pid).dia_internacao, hora: HH:MM,
        autor: f"Passagem de {escala[de].nome} para {escala[para].nome}", texto: nota.resumo, nota})
    guarda e devolve Passagem(status="rascunho", pacientes=[PassagemPaciente(pid, registro.id, mencionado)])

async def nota_paciente(pid, mencionado, transcricao, audio_id) -> NotaIPASS
    prompt = montar_prompt(pid, transcricao if mencionado else None, audio_id)
    bruto  = await llm.gerar_json_async(prompt, NotaModelo)
    pontos = itens_validos(pid, bruto["pontos"], transcricao if mencionado else "", audio_id)
    acoes  = itens_validos(pid, bruto["acoes"],  ..., audio_id)
    resumo = bruto["resumo"] if mencionado else "Não mencionado no áudio. " + bruto["resumo"]
    return NotaIPASS(..., sintese_receptor="")

def itens_validos(pid, itens, transcricao, audio_id) -> [Ponto]
    para cada item:
        fontes = [f com registro_id "audio-…" (qualquer caixa) reescrito para audio_id]
        fontes = [f que não cita registro "passagem"]          # evita a nota citar a nota anterior
        fontes = fontes_validas(pid, fontes, transcricao)      # única validação (AGENTS.md)
        se fontes: Ponto(texto, fontes)
    log: paciente, mantidos, descartados

def entregar(passagem_id) -> Passagem           # rascunho → entregue; entregue/ciente: devolve sem mudar
def passagens_para(enfermeiro_id) -> [Passagem]  # para == id e status ∈ {entregue, ciente}, mais nova primeiro
def ciente(passagem_id, sintese_receptor) -> Passagem
    status == "rascunho" → 409 ; status == "ciente" → devolve sem mudar
    para cada PassagemPaciente: registro = buscar_registro(...)
        registro.nota.sintese_receptor = sintese_receptor
        registro.status = "assinado"; registro.autor = f"Ciente: {nome de para} às HH:MM"
    status = "ciente"; ciente_em = HH:MM
def buscar(passagem_id) -> Passagem              # 404 se não existir
```

Sobre os erros:
- `preparar` usa `ValueError`, como a TASK 003 pede. A tool do B devolve a mensagem como texto para o agente (`sdd-002` §4.2).
- Id inexistente vira `HTTPException(404)` e ciente antes da entrega vira `HTTPException(409)`, no mesmo padrão do `prontuario.paciente`.
- Para o B: `entregar_passagem` deve tratar também o `HTTPException(404)`.
- `preparar` é `async` e `entregar` é síncrona, como o `sdd-002` R2 espera.

### 4.3. Prompt (`passagem.md`)
- **Papel:** um enfermeiro assistencial que escreve a passagem de **um** paciente para quem assume agora, para ser lida em pé.
- **Entrada:** o paciente, o prontuário no formato `[ID | tipo | Dia N HH:MM | autor] texto` (sem os registros `passagem`), os critérios lidos de `enfermagem.md` com `carregar_prompt("enfermagem")` (sem copiar o texto) e a fala de quem sai, ou o aviso de que o paciente não foi mencionado.
- **Método:** primeiro o estado atual (a prescrição que vale agora, o que o paciente pode ingerir, o que está programado, a tendência dos exames). Depois, os cuidados das próximas 12 horas cruzados com esse estado, aplicando os critérios de enfermagem, e por fim o que o áudio acrescentou.
- **Saída:**
  - `gravidade_geral`;
  - `resumo` de 2 ou 3 frases;
  - de 2 a 5 `pontos`;
  - de 0 a 4 `acoes` de enfermagem. Quando a dúvida é da prescrição, a ação é "Confirmar com o médico antes da dose das HHh se …";
  - `contingencias` no formato "Se X, fazer Y".
- **Fontes:** o `registro_id` exato, ou `{audio_id}` para a fala; o `trecho` é copiado letra por letra, com 3 a 15 palavras. Um paciente estável sem pendências é uma boa resposta: nada de inventar problema.
- **Proibido:** citar qualquer caso do gabarito.

### 4.4. Rotas
| Rota | Função | Erros | Front (`api.ts`, A, já existe) |
|---|---|---|---|
| `GET /enfermeiros/{id}/passagens` | `passagens_para` | 404 se o enfermeiro não existe | `passagensPara` |
| `GET /passagens/{id}` | `buscar` | 404 | `buscarPassagem` |
| `POST /passagens/{id}/ciente` body `PedidoCiente` | `ciente` | 404, 409 | `darCiente` |

Nada é **breaking**.

## 5. Regras de Negócio Aplicáveis
| # | Regra atual | Comportamento após a mudança | Origem |
|---|---|---|---|
| 1 | Sem fonte, sem frase | Ponto ou ação sem fonte válida sai; fonte do áudio vale só se estiver na transcrição; fonte que cita um registro `passagem` sai | `AGENTS.md` Regra 1; `docs/05` §7.1.3 |
| 2 | Humano no circuito | `preparar` cria rascunho; os PA-n só viram `assinado` no ciente de quem assume | `AGENTS.md` Regra 2; `docs/05` §7.2 |
| 3 | Identidade pelo código | `de` vem da sessão (B); `para` sugerido pelo modelo e conferido contra a escala; autores escritos pelo código | `AGENTS.md` Regra 3; `docs/05` §5.3 |
| 4 | Nada de fingir | `passagem.md` sem os termos do gabarito (teste com `grep`) | `AGENTS.md` Regra 4 |
| 5 | Rascunho substituído, assinado fica | Usa `substituir_rascunho_passagem` (A) | `AGENTS.md` › Endpoints |
| 6 | Não mencionado no áudio | Todo leito da escala de `de` entra; `mencionado_no_audio = pid ∈ paciente_ids`; o resumo de quem não foi citado começa com "Não mencionado no áudio." (escrito pelo código) | TASK 003; `docs/05` §7.1.5 |
| 7 | Só quem assume vê | `passagens_para` devolve só as `entregue`/`ciente` daquele `para` | `AGENTS.md` › Endpoints |

## 6. Critérios de Aceitação
- **Demo (passo 3):** a passagem da Paula para o Marcos, citando só o leito 3, gera PA-n em rascunho nos leitos 3 e 5. O leito 3 traz os 3 pontos do gabarito com fontes válidas. O leito 5 aparece com `mencionado_no_audio: false` e resumo começando por "Não mencionado no áudio.".
- **Demo (passo 4):** depois do `entregar`, `GET /enfermeiros/marcos/passagens` mostra PS-1. O ciente grava a síntese, e os PA-n ficam com "Ciente: Enf. Marcos Oliveira às HH:MM".
- **Desempenho:** < 15 s para 2 pacientes, com as chamadas em paralelo (`gather`). Cada prompt tem menos de 3 mil tokens (12 registros curtos mais a fala).
- **Custo:** 1 chamada por paciente da escala (2 na demo), com o `OPENAI_MODEL` do `.env`.
- **Fontes:** 100% dos pontos e ações gravados passam em `fontes_validas`.
- **Observabilidade:** `logging` com, por paciente, os pontos mantidos e descartados, mais o tempo total do `preparar`. Nunca logar a transcrição inteira.
- **Fallback:** se a OpenAI falhar, `LLMIndisponivel` sobe e vira 502/503/504, e nenhum PA-n é gravado (o `gather` falha antes de qualquer gravação). O botão "Passar plantão" do B continua sendo o plano B da detecção. Sem rede no palco, `DEMO_CACHE=ler` (task 008).

## 7. Plano de Testes
**Unit (`backend/tests/test_passagem.py`)**, com `llm.gerar_json_async` trocado por um falso via `monkeypatch` e `prontuario.carregar()` mais a limpeza das passagens antes de cada teste:
- fonte inventada some; fonte de outro registro some; fonte do áudio válida fica; fonte do áudio com trecho que não está na fala some; `audio-ps-1` em minúsculas é reescrita e vale;
- ponto que só cita um registro `passagem` antigo sai;
- leito 5 não citado entra com `mencionado_no_audio: false`, resumo com "Não mencionado no áudio." e prompt sem a fala;
- `para` inexistente, `para == de` e leito fora da escala → `ValueError`, sem nada gravado;
- duas passagens seguidas deixam um rascunho por paciente; o PA assinado antes continua;
- `passagens_para("marcos")` é vazio antes do `entregar` e tem PS-1 depois;
- ciente: grava a síntese, assina os PA-n com "Ciente: Enf. Marcos Oliveira às", status `ciente`; repetir não muda nada;
- ciente antes da entrega → 409; id inexistente → 404 nas três rotas;
- `passagem.md` não contém insulina, jejum, NPH, creatinina, metformina, cetoprofeno, clonazepam nem endoscopia.

**Avaliação (com chave, manual, antes do checkpoint):** rodar a passagem do leito 3 três vezes e anotar quantos dos 3 pontos do gabarito saíram, quantos pontos extras apareceram e quantos foram descartados. No leito 5, o esperado é `estavel` e nenhuma ação grave.

**Smoke manual:** `POST /voz/texto` com `modo: "passagem"`, depois `GET /enfermeiros/marcos/passagens` e `POST /passagens/PS-1/ciente` pelo `/docs`.

**Checagens:** `cd backend && uv run pytest`, `uv run ruff check .` e `uv run ruff format --check .`.

## 8. Dependências e Riscos
| # | Risco | Probabilidade | Impacto | Mitigação |
|---|---|---|---|---|
| R1 | O `llm.gerar_json_async` (B, `sdd-002`) ainda não está na `main` | média | médio | Chamar `llm.gerar_json_async` pelo módulo (`from app import llm`), para os testes trocarem e o merge não exigir mudança; até o B subir, o teste roda com o falso |
| R2 | O agente esquece um leito em `paciente_ids` e ele vira "não mencionado" mesmo tendo sido citado | média | médio | Segue a TASK 003 (o agente decide). A fala inteira continua na `Passagem.transcricao`; se aparecer na avaliação, propor ao time detectar o nome ou o leito na fala pelo código |
| R3 | A RN01/RN02 da v4 da Gabi ("nada enviado sem confirmação") conflita com o `entregar_passagem` automático do `AGENTS.md` | média | médio | O `AGENTS.md` prevalece. O `entregar` fica isolado numa função, então trocar a tool por um botão "Enviar" depois é só uma rota nova (precisaria do OK da Gabi e do A) |
| R4 | O `enfermagem.md` ainda está no formato antigo de achados, e o B vai reescrevê-lo | certa | baixo | O prompt da passagem lê o arquivo e diz para aplicar só os critérios; o formato de saída vem do `passagem.md` |
| R5 | O modelo põe o `audio_id` errado ou escreve "AUDIO" sem o número | média | baixo | Qualquer `registro_id` que comece com "audio" (qualquer caixa) é reescrito para o `audio_id` da passagem antes do `fontes_validas` |
| R6 | A nota cita a nota anterior (PA-n) e o modelo valida o próprio texto | média | médio | Os registros `passagem` saem do prompt, e a fonte que os cita sai antes da validação |
| R7 | Uma passagem nova substitui o rascunho de outra ainda não entregue | baixa | baixo | Aceito para a demo: vale a passagem mais nova |
| R8 | `AcaoVoz.resultado` é `str` no contrato | certa | baixo | A tool do B serializa a `Passagem` em JSON; o `RespostaVoz.passagem` leva o objeto |

Sem dependência nova.

## 9. Perguntas em Aberto (bloqueantes)
Nenhuma bloqueante. Para confirmar no grupo, já com a decisão padrão deste plano:
- RN01 da v4 da Gabi: padrão = seguir o `AGENTS.md` (entrega pela tool). Ver R3.
- "Não mencionado" pelo `paciente_ids` do agente: padrão = sim, como a TASK 003 pede. Ver R2.

## 10. Checklist de Conformidade
- [x] Todas as decisões citam o `AGENTS.md` ou o `docs/05` (os `docs/01-04` não valem mais).
- [x] Nenhum código de produção foi escrito.
- [x] A seção 6 foi preenchida de verdade.
- [x] Nenhuma mudança de contrato ("Impacto no contrato: none").
- [x] A regra `{registro_id, trecho}` foi preservada e só é validada por `fontes_validas`.
- [x] Sem dados reais e sem exposição da chave.
- [x] Os donos dos arquivos tocados foram identificados (só C; `enfermagem.md` do B só é lido).
- [x] As perguntas em aberto foram esgotadas.
