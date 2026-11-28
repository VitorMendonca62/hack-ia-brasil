# 05 — Relatório técnico: assistente de voz para a enfermagem

> Mudança de rumo aprovada: foco na enfermagem, contrato v2 aceito (seção 8) e só o agente de enfermagem (os outros 3 saem). O `AGENTS.md` ainda descreve o produto antigo e precisa ser atualizado pelo A.
> Onde está escrito **hipótese**, falta validar com o mentor.

## 1. Resumo

O foco passa do médico para o **enfermeiro**. O produto deixa de ser "4 agentes revisam o prontuário" e passa a ser **um agente que escuta o enfermeiro**:

1. **Evolução por voz.** O enfermeiro grava um áudio à beira do leito. O agente transcreve e registra a evolução de enfermagem no prontuário como rascunho.
2. **Resumo sob demanda.** O enfermeiro pergunta ("como está o leito 3?") e recebe um resumo da evolução do paciente, com cada ponto citando o trecho do prontuário de onde saiu.
3. **Passagem de plantão.** O enfermeiro que está saindo grava a passagem falando dos pacientes. O sistema **percebe que é uma troca de plantão**, junta o que foi dito no áudio com o prontuário de cada paciente e **entrega uma passagem I-PASS para o enfermeiro que vai assumir**, que dá ciente.

O agente age chamando **tools do prontuário** (ler registros, registrar evolução, montar passagem, entregar passagem). Ele não acessa os JSONs direto, usa as funções que o `app/prontuario.py` já expõe.

O que continua igual: **sem fonte, sem achado** (agora "sem fonte, sem frase no resumo"), nada entra assinado sem um humano, e nada é escrito à mão no cache.

## 2. Problema e usuário

| | |
|---|---|
| **Quem sente** | Enfermeiro assistencial de enfermaria clínica, com 6 a 10 pacientes por plantão (**hipótese**, confirmar com o mentor). |
| **Dor 1** | Registrar a evolução de enfermagem toma tempo do cuidado, e muito do que foi visto fica só na cabeça ou no papel do bolso. |
| **Dor 2** | A passagem de plantão é verbal, no corredor, e depende da memória de quem sai. O que não foi dito se perde, e o que foi dito não fica registrado. |
| **Dor 3** | Quem assume recebe o prontuário picado por disciplina e por dia, e não tem tempo de ler tudo antes da primeira ronda. |
| **Por que voz** | O enfermeiro está com as mãos ocupadas e de luva. Falar é o jeito mais natural de registrar e de passar o plantão. |

## 3. Fluxos de uso

### 3.1. Evolução por voz
```
Enf. Paula (noite) segura o botão "Falar" no leito 3:
"Leito 3, seu José, três da manhã, desorientado, tentou sair do leito sozinho, subi as grades, tá sem acompanhante."
  → transcrição
  → agente: intenção = registrar evolução, paciente = leito3
  → tool registrar_evolucao(leito3, texto organizado)
  → EN-3 entra como rascunho, autor "Enf. Paula Martins"
  → Paula confere na tela e assina
```

### 3.2. Resumo
```
Enf. Marcos: "Me dá um resumo do leito 3."
  → agente: tool ler_prontuario(leito3)
  → resposta curta em I-PASS, cada frase com fonte [{registro_id, trecho}]
  → frase cuja fonte não passa no trecho_existe é removida
  → tela mostra o resumo; clicar numa frase acende o registro de origem
```

### 3.3. Passagem de plantão
```
Enf. Paula, 7h: "Passando o plantão pro Marcos. Leito 3, seu José, ... Leito 5, dona Maria, ..."
  → agente percebe a troca (quem sai, quem entra, quais pacientes)
  → tool preparar_passagem(para="marcos", pacientes=[leito3, leito5])
       para cada paciente: registros do prontuário + o trecho do áudio sobre ele
       → nota I-PASS com fontes (do prontuário ou do áudio), validadas em código
       → registro "passagem" em rascunho no prontuário de cada paciente
  → tool entregar_passagem(passagem_id)  → cai na caixa do Marcos
  → Marcos abre "Meu plantão", lê, clica nas fontes, escreve a síntese dele e dá ciente
```

## 4. Arquitetura

```
Frontend (React)
  BotaoFalar ── MediaRecorder (audio/webm) ──► POST /voz  (arquivo, enfermeiro_id, paciente_id?)
  RespostaVoz ◄── {transcricao, resposta, acoes[], registros[], passagem?}
  MinhaPassagem ── GET /enfermeiros/{id}/passagens, POST /passagens/{id}/ciente

Backend (FastAPI)
  voz.py         recebe o áudio → transcricao.py → assistente.py
  transcricao.py OpenAI audio.transcriptions (language="pt")
  assistente.py  agente LangGraph (create_react_agent) + tools
  ferramentas.py tools em cima do app/prontuario.py e do passagem.py
  passagem.py    monta a nota I-PASS por paciente, valida fontes, guarda e entrega
  prontuario.py  (já existe) registros em memória + trecho_existe
  llm.py         (já existe) get_llm(); ganha gerar_json_async e transcrever
```

Nenhuma dependência nova: `langgraph-prebuilt` (traz o `create_react_agent`), `openai` e `python-multipart` já estão no `uv.lock`.

## 5. O agente

### 5.1. Grafo

Um agente ReAct do LangGraph com tools, em vez do grafo de um nó só que hoje responde o `/chat`:

```python
from langgraph.prebuilt import create_react_agent

def assistente():
    return create_react_agent(get_llm(), FERRAMENTAS, prompt=PROMPT_ASSISTENTE)

async def responder(texto: str, enfermeiro_id: str, paciente_id: str | None):
    config = {"configurable": {"enfermeiro_id": enfermeiro_id, "paciente_id": paciente_id},
              "recursion_limit": 12}
    estado = await assistente().ainvoke({"messages": [("user", texto)]}, config)
    return estado["messages"]
```

Do histórico de mensagens o backend tira a resposta final e as chamadas de tool (`acoes`), que a tela mostra ("Leu o prontuário do leito 3", "Registrou EN-3"). Assim o enfermeiro vê o que o agente fez, sem animação inventada.

**Quem fala é o código, não o modelo.** O `enfermeiro_id` vem da sessão (seletor na tela) e chega às tools pelo `config`. O modelo nunca escolhe o autor de um registro.

### 5.2. Tools

| Tool | Argumentos (o modelo preenche) | O que faz | Escreve? |
|---|---|---|---|
| `listar_pacientes` | — | Leitos do enfermeiro no plantão (pela escala) | não |
| `ler_prontuario` | `paciente_id`, `tipos?`, `desde_dia?` | Registros do paciente com id, tipo, dia, hora e texto | não |
| `registrar_evolucao` | `paciente_id`, `texto` | `adicionar_registro` com tipo `enfermagem`, `status: "rascunho"`, autor = enfermeiro da sessão | rascunho |
| `resumir_paciente` | `paciente_id` | Gera o resumo I-PASS com fontes e valida com `trecho_existe` | não |
| `preparar_passagem` | `para`, `paciente_ids` | Para cada paciente, gera a nota I-PASS (prontuário + trecho do áudio), grava o registro `passagem` em rascunho e cria a `Passagem` | rascunho |
| `entregar_passagem` | `passagem_id` | Coloca a passagem na caixa de quem assume | sim (só a entrega) |
| `listar_enfermeiros` | — | Para resolver "pro Marcos" em um id | não |

Não há mais os 4 agentes especialistas. Fica só o olhar de enfermagem: os critérios do `prompts/enfermagem.md` (observação sem resposta, prescrição que pode piorar o que a enfermagem viu, riscos somados, cuidado que o plano exige e não está registrado) entram no prompt do `resumir_paciente` e do `preparar_passagem`. É isso que faz o resumo cruzar a enfermagem com a prescrição, a nutrição e os exames, sem precisar de outro agente.

Cada tool é uma função pequena com `@tool` do `langchain_core.tools`, docstring de uma linha (o modelo lê a docstring para decidir quando chamar) e tipos simples. Exemplo:

```python
@tool
def registrar_evolucao(paciente_id: str, texto: str, config: RunnableConfig) -> dict:
    """Registra no prontuário uma evolução de enfermagem ditada, como rascunho."""
    enfermeiro = enfermeiros.buscar(config["configurable"]["enfermeiro_id"])
    registro = adicionar_registro(paciente_id, {
        "tipo": "enfermagem", "dia": paciente(paciente_id).dia_internacao,
        "hora": agora(), "autor": enfermeiro.nome, "texto": texto, "status": "rascunho",
    })
    return {"registro_id": registro.id}
```

### 5.3. Como o sistema percebe que é uma troca de plantão

Quem decide é o modelo, escolhendo a tool `preparar_passagem`. O prompt diz quando é passagem: o enfermeiro fala que está passando ou entregando o plantão, cita quem assume, ou percorre vários leitos em sequência. Três travas em código para não errar no palco:

1. `preparar_passagem` só aceita um `para` que existe em `listar_enfermeiros` e é diferente de quem está falando. Se não achar, a tool devolve erro e o agente pergunta "Para quem é a passagem?".
2. Os `paciente_ids` precisam estar na escala de quem fala. Leito fora da escala volta como erro.
3. A tela tem também um botão "Passar plantão", que manda `modo: "passagem"` no `POST /voz`. Com ele, o prompt já diz que é passagem. É o plano B se a detecção automática falhar no teste.

### 5.4. Prompt do assistente (`backend/prompts/assistente.md`, B)

Pontos que ele precisa ter, sem citar nenhum caso do gabarito:
- Você ajuda enfermeiros de enfermaria a registrar, consultar e passar o plantão. Responda em português, curto, para ser lido em pé.
- Antes de afirmar qualquer coisa sobre um paciente, leia o prontuário com a tool.
- Para registrar, reescreva o ditado em linguagem de enfermagem sem acrescentar nada que não foi dito.
- Nunca invente dado clínico. Se faltar informação, diga que falta.
- Quando a fala for uma passagem de plantão, use `preparar_passagem` e depois `entregar_passagem`.
- Se não souber de qual paciente se trata, pergunte.

## 6. Transcrição

- `transcrever(arquivo) -> str` em `llm.py`, com `audio.transcriptions.create(model=OPENAI_TRANSCRIBE_MODEL, language="pt")`. O modelo de transcrição entra no `config.py` como `openai_transcribe_model` (padrão `gpt-4o-transcribe`, com `whisper-1` de reserva).
- O navegador grava `audio/webm` com `MediaRecorder`. A OpenAI aceita webm; testar logo no começo (já era um risco anotado no `docs/04`).
- Passar no parâmetro `prompt` da transcrição os nomes dos pacientes e dos medicamentos do prontuário em uso, para melhorar a grafia de "clonazepam", "NPH" etc. Isso é contexto do próprio prontuário, não do gabarito.
- Limite de 2 minutos por áudio na tela (passagem de 2 pacientes cabe com folga).
- `POST /voz/texto` recebe o texto pronto e pula a transcrição. Serve para teste, para o pytest e para o caso de o microfone falhar no palco.

## 7. Passagem e entrega

### 7.1. Montagem (`passagem.py`, C)

Para cada paciente citado:
1. Pega os registros do prontuário (menos os `passagem` antigos) e o trecho da transcrição sobre ele.
2. Chama `gerar_json_async(prompt, NotaPassagemPaciente)`, que devolve a nota I-PASS em que cada ação e cada ponto do resumo trazem fontes.
3. Valida as fontes em código. Fonte com `registro_id` do prontuário passa pelo `trecho_existe`. Fonte com `registro_id: "AUDIO-<passagem_id>"` precisa estar contida na transcrição (mesma `normalizar`). Ponto sem fonte válida sai.
4. Grava a nota como registro `passagem` em rascunho no prontuário daquele paciente (substitui o rascunho anterior, igual à regra 3.4 de hoje).
5. Os pacientes da escala de quem sai que **não** foram citados no áudio entram na passagem com o aviso "não mencionado no áudio", só com o resumo do prontuário. Isso é o que mais se perde hoje (**hipótese**).

Gerar as notas dos pacientes em paralelo (`asyncio.gather`).

### 7.2. Entrega

Sem banco e sem login, a "entrega" é uma caixa de entrada em memória por enfermeiro:

- `entregar_passagem` muda a `Passagem` para `status: "entregue"` e ela aparece em `GET /enfermeiros/{para}/passagens`.
- O enfermeiro que assume troca o seletor para o nome dele e vê a passagem em "Meu plantão" (o front consulta a cada 5 s, ou ao trocar o seletor).
- Ele preenche `sintese_receptor` (o "S" do I-PASS, a síntese de quem recebe) e dá **ciente**: `POST /passagens/{id}/ciente`. Os registros `passagem` de cada paciente viram `assinado`, com "Ciente: Enf. Marcos" e a hora.

Fora do escopo, só no pitch: notificação push, WhatsApp ou e-mail, login, e integração com o prontuário do hospital por HL7 FHIR.

## 8. Contrato v2 (aprovado)

O que é **novo** (não quebra nada do v1):

```
Enfermeiro: {id, nome, turno: "dia" | "noite", leitos: [paciente_id]}

Passagem:   {id, de: enfermeiro_id, para: enfermeiro_id, criada_em,
             transcricao, pacientes: [PassagemPaciente],
             status: "rascunho" | "entregue" | "ciente", ciente_em: str | null}
  id:       gerado pelo código: "PS-1", "PS-2"...

PassagemPaciente: {paciente_id, registro_id, mencionado_no_audio: bool}
  registro_id: o registro "passagem" gravado no prontuário do paciente (PA-n)

AcaoVoz:    {tool, argumentos, resultado}        // o que o agente fez, para mostrar na tela

RespostaVoz:{transcricao, resposta, acoes: [AcaoVoz], fontes: [Fonte],
             registros: [Registro], passagem: Passagem | null}
```

O que **muda** no v1:

```
AcaoIPASS:  {texto, alerta_id: str | null, fontes: [Fonte]}   // antes: alerta_id obrigatório, sem fontes
NotaIPASS:  + pontos: [{texto, fontes: [Fonte]}]              // o resumo vira lista de pontos citados
Fonte:      registro_id também pode ser "AUDIO-PS-n"          // trecho conferido na transcrição
```

`Paciente`, `Registro`, `Achado` e `Alerta` ficam iguais. A evolução ditada usa o tipo `enfermagem` que já existe, e a passagem usa o tipo `passagem` que já existe.

## 9. Endpoints

```
POST /voz                           multipart: arquivo, enfermeiro_id, paciente_id?, modo?("passagem")
                                    -> RespostaVoz
POST /voz/texto                     body: {texto, enfermeiro_id, paciente_id?, modo?} -> RespostaVoz
GET  /enfermeiros                   -> [Enfermeiro]
GET  /enfermeiros/{id}/passagens    -> [Passagem]          (as entregues para ele)
GET  /passagens/{id}                -> Passagem
POST /passagens/{id}/ciente         body: {sintese_receptor} -> Passagem
POST /pacientes/{id}/registros/{registro_id}/assinar  -> Registro   (já previsto; vale também para "enfermagem" em rascunho)
```

Continuam: `/health`, `/pacientes`, `/pacientes/{id}/prontuario`, `/pacientes/{id}/registros`. Saem os endpoints `/agentes/{agente}` e `/sintese`. Com eles saem `Achado`, `Alerta`, `RespostaAgente`, `PedidoSintese` e `RespostaSintese` do contrato, e `NotaIPASS.acoes[].alerta_id` fica sempre `null` (pode ser removido de vez na v2).

## 10. Frontend

Uma tela, com o mesmo prontuário de hoje à direita e o assistente à esquerda.

| Componente | Props | O que faz |
|---|---|---|
| `SeletorEnfermeiro` | `{enfermeiros, atual, onTrocar}` | Simula o login. Trocar de Paula para Marcos é a "troca de plantão" na demo |
| `BotaoFalar` | `{enfermeiroId, pacienteId, modo, onResposta}` | Segura para gravar, solta para enviar. Mostra "Ouvindo", "Transcrevendo", "Pensando" conforme a requisição anda |
| `RespostaVoz` | `{resposta, onSelecionarFonte}` | Transcrição, resposta do agente, lista de ações ("Registrou EN-3") e fontes clicáveis |
| `MeuPlantao` | `{enfermeiroId, onAbrirPaciente}` | Caixa de passagens recebidas, com um card por paciente e o botão "Ciente" |
| `NotaPassagem` (já previsto) | `{registro, onAssinar, onSelecionarAlerta}` | Passa a mostrar os pontos com fontes |

Clicar numa fonte reaproveita o que o A já ia fazer: `fontesAtivas` acende o registro e a linha do tempo rola até ele. Fonte de áudio acende o trecho na transcrição.

## 11. Dados

- `data/enfermeiros.json` (A): Paula (noite, leitos 3 e 5) e Marcos (dia, leitos 3 e 5).
- `data/pacientes/*.json`: ficam como estão. O leito 3 já tem os casos que fazem a passagem valer a pena.
- `data/audio/` (Gabi): três áudios reais gravados pelo time, com voz de gente, em webm ou mp3:
  - `evolucao_leito3.webm`: a evolução da madrugada.
  - `pergunta_resumo.webm`: "como está o leito 3?".
  - `passagem_paula_marcos.webm`: a passagem falando do leito 3 e **não** falando do leito 5, para mostrar o "não mencionado no áudio".
- `data/cache/` (B e C): com `DEMO_CACHE=1`, a transcrição e a resposta do agente vêm do cache, que guarda respostas **reais** do modelo para esses três áudios, gravadas por um script que roda o fluxo de verdade.

## 12. Segurança e regras

1. **Sem fonte, sem frase.** Resumo e passagem só mostram pontos com fonte válida. A validação é em código, nunca no prompt.
2. **Humano no circuito.** O agente só cria rascunho. Evolução vira assinada quando o enfermeiro confere; passagem vira ciente quando quem assume lê.
3. **O ditado não é reescrito com coisa nova.** A evolução registrada guarda a transcrição original junto (no `texto`, depois de um separador, ou num campo extra se o time preferir mudar o contrato), para auditoria.
4. **Identidade pelo código.** Autor, quem sai e quem entra vêm da sessão; o modelo só sugere `para`, e o código confere.
5. **Limites do agente.** `recursion_limit` de 12 passos, `temperature` 0, timeout do `config.py`. Tool que falha devolve erro em texto para o agente, sem derrubar a requisição.
6. **Dados.** Os pacientes são fictícios. Em produção, áudio de paciente é dado sensível de saúde (LGPD, art. 11): precisa de consentimento, de retenção curta do áudio e de um provedor com contrato de tratamento de dados. Fica no pitch.
7. **O prompt não cita o gabarito**, igual a hoje.

## 13. O que aproveitar e o que sai

| Aproveita | Como |
|---|---|
| `app/prontuario.py` | As tools usam `registros`, `adicionar_registro`, `buscar_registro`, `trecho_existe` sem mudar nada |
| `app/llm.py`, `app/graph/` | `get_llm()` alimenta o `create_react_agent`; o grafo do `/chat` vira o do assistente |
| `prompts/enfermagem.md` | Os critérios de enfermagem viram a base do prompt do resumo e da passagem |
| Síntese antiga (`git show 22fc461:backend/sintese.py`) | A montagem da nota I-PASS e o "substitui o rascunho" viram a base do `passagem.py` |
| Frontend do prontuário (A) | Igual: linha do tempo, filtros, registros acesos pelas fontes |

| Sai ou fica opcional | Motivo |
|---|---|
| Agentes clínico, farmácia e nutrição (`prompts/clinico.md`, `farmacia.md`, `nutricao.md`) | Decisão do time: só a enfermagem fica |
| Agentes antigos (`312191e`), `/agentes`, `/sintese`, alertas | Não serão portados |
| Painel dos 4 agentes, `CardAgente`, `Alerta` e `useRevisao` | O centro agora é o assistente de voz |
| Fluxo "alerta resolvido em EV-4" | Substituído pelo fluxo da passagem |

## 14. Quem faz o quê

| Pessoa | Arquivos | Tarefas |
|---|---|---|
| **A** | `contrato.py`, `main.py`, `config.py`, `enfermeiros.py`, `data/enfermeiros.json`, `api.ts`, `tipos.ts`, `App.tsx`, `SeletorEnfermeiro.tsx`, README | Contrato v2, escala e enfermeiros, registrar os routers, seletor de enfermeiro, assinar evolução |
| **B** | `llm.py`, `assistente.py`, `ferramentas.py`, `prompts/assistente.md`, `graph/*`, `BotaoFalar.tsx`, `RespostaVoz.tsx` | `gerar_json_async`, `transcrever`, agente com tools, `POST /voz` e `/voz/texto`, gravação no navegador, apagar os prompts clinico, farmacia e nutricao |
| **C** | `passagem.py`, `transcricao.py`, `prompts/passagem.md`, `NotaPassagem.tsx`, `MeuPlantao.tsx` | Nota I-PASS por paciente com fontes, caixa de entrada, ciente |
| **Gabi** | `docs/*`, `data/audio/*` | Aprovar o contrato v2, validar com o mentor (seção 17), gravar os áudios, pitch novo |

Os testes ficam com o dono do módulo, como hoje. Prioridade dos testes: `trecho_existe` para fonte de áudio, `preparar_passagem` recusando enfermeiro ou leito inválido, e `/voz/texto` com o LLM trocado por um falso.

## 15. Ordem de implementação

1. **Contrato v2 + `/voz/texto` com o agente e duas tools** (`ler_prontuario`, `registrar_evolucao`). É o esqueleto que prova tool calling de ponta a ponta. Sem áudio ainda.
2. **Resumo com fontes validadas** (`resumir_paciente`) e a tela de resposta com fontes clicáveis.
3. **Passagem**: `preparar_passagem`, `entregar_passagem`, caixa de entrada e ciente. Primeiro pelo botão "Passar plantão", depois a detecção automática.
4. **Áudio**: `transcrever`, `POST /voz` e o `BotaoFalar`.
5. **Cache de demo** com os três áudios reais.

**Cortes, nesta ordem, se o checkpoint falhar:** (1) a detecção automática sai e fica só o botão "Passar plantão"; (2) o áudio sai e a demo roda com texto digitado no `/voz/texto`. A passagem com fontes fica sempre.

## 16. Riscos

| Risco | Plano |
|---|---|
| Transcrição erra nome de remédio | `prompt` da transcrição com o vocabulário do prontuário; a tela mostra a transcrição para o enfermeiro conferir |
| Agente não chama a tool certa | Botão "Passar plantão" força o modo; docstrings curtas e claras; testar com os três áudios antes do freeze |
| Latência (transcrição + 2 a 4 chamadas do agente + nota por paciente) | Notas em paralelo; mostrar os estados na tela; `DEMO_CACHE=1` no palco |
| Microfone ou rede do evento falham | `/voz/texto` e áudios de `data/audio/` com um botão "Usar áudio de exemplo" |
| Modelo inventa dado clínico | Validação das fontes em código; ponto sem fonte não aparece |
| Mudança de contrato no meio do hackathon | Fazer a v2 de uma vez, numa única conversa entre Gabi e A, antes de qualquer código novo |

## 17. Roteiro da demo

1. Seletor em **Enf. Paula (noite)**, leito 3 aberto. Ela fala a evolução da madrugada. Aparece "Registrou EN-3", e o EN-3 entra em rascunho na linha do tempo. Ela assina.
2. Paula pergunta "como está o leito 3?". O resumo aparece; clicar num ponto acende o registro de origem.
3. Paula grava a passagem para o Marcos falando só do leito 3. O sistema mostra "Passagem de plantão detectada: Paula → Marcos", gera as notas e entrega. O leito 5 aparece como "não mencionado no áudio".
4. Seletor em **Enf. Marcos (dia)**. Em "Meu plantão" está a passagem. Ele clica numa fonte do leito 3, escreve a síntese dele e dá ciente.

**O que o leito 3 deve mostrar na passagem** (só para testar; mesmo gabarito do `AGENTS.md`): jejum para endoscopia com insulina NPH mantida, creatinina subindo com diurese reduzida, desorientação noturna com clonazepam. Sem os agentes de farmácia e clínico, quem precisa achar os três é o prompt de enfermagem. Se o resumo não trouxer esses pontos, ajusta-se o critério do prompt, nunca o gabarito. O leito 5 continua como controle: passagem estável, sem pendência grave.

## 18. Perguntas para o mentor e para o time

1. (Mentor) A passagem de plantão da enfermagem é feita enfermeiro para enfermeiro, leito a leito? Quanto tempo leva? O I-PASS é usado na enfermagem ou o hospital usa SBAR?
2. (Mentor) Um enfermeiro registraria a evolução falando, em voz alta, perto do paciente? Ou faria isso no posto de enfermagem?
3. (Mentor) Quem assume confiaria numa passagem em que cada ponto cita o registro? O "não mencionado no áudio" ajuda ou atrapalha?

Já decidido pelo time: as tools são do **prontuário**; o contrato v2 está aprovado; fica só o agente de enfermagem.
