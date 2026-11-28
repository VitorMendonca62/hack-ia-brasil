# Contexto do projeto (leia antes de qualquer tarefa)

Hackathon Hack IA Brasil, track Saúde. 4 pessoas, ~6h de desenvolvimento, entrega às 16h00. Os jurados vão clonar e rodar o código, então tudo precisa funcionar a partir do README.

O desenho técnico completo está em `docs/05-relatorio-tecnico-voz-enfermagem.md`. As tasks de todo mundo estão em `specs/tasks.txt`. Leia este arquivo e depois a sua task. Os `docs/01-04` e `docs/tasks/` descrevem o produto antigo e não valem mais.

## O produto

Um assistente de voz para o **enfermeiro** de enfermaria. Ele escuta o áudio do enfermeiro e age chamando tools do prontuário:

1. **Evolução por voz.** O enfermeiro dita a evolução à beira do leito, e ela entra no prontuário como registro `enfermagem` em rascunho, para ele conferir e assinar.
2. **Resumo.** O enfermeiro pergunta como está um paciente e recebe um resumo curto, em que cada ponto cita o trecho do prontuário de onde saiu.
3. **Passagem de plantão.** Quem sai grava a passagem falando dos pacientes. O sistema percebe que é uma troca, junta o áudio com o prontuário de cada paciente, escreve uma nota I-PASS por paciente e entrega tudo para o enfermeiro que assume, que dá ciente.

Há um agente só, com o olhar de enfermagem. Não existem mais os agentes clínico, de farmácia e de nutrição.

## Regras que valem para todo mundo

1. **Sem fonte, sem frase.** Todo ponto de resumo e de passagem traz `fontes: [{registro_id, trecho}]`. O código confere cada `trecho`: no registro com `trecho_existe`, ou na transcrição quando a fonte é o áudio (`registro_id: "AUDIO-PS-n"`). Fonte inválida é removida, e o ponto que fica sem nenhuma fonte é descartado.
2. **Humano no circuito.** O agente só cria rascunhos. A evolução vira assinada quando o enfermeiro confere; a passagem vira ciente quando quem assume lê.
3. **Identidade pelo código.** O autor do registro, quem sai e quem entra vêm da sessão (`enfermeiro_id`). O modelo só sugere para quem é a passagem, e o código confere.
4. **Nada de fingir.** Os prompts não podem mencionar os riscos plantados (insulina, jejum, creatinina, clonazepam etc.). O gabarito abaixo serve só para testar. O cache de demo guarda respostas reais do modelo, nunca respostas escritas à mão. A tela só mostra as ações que o agente fez de verdade.
5. **Só edite os arquivos que são seus** (tabela abaixo). Se precisar mudar algo de outra pessoa, peça para ela.
6. **O contrato está congelado** (v2). Mudanças só com o OK da Gabi e do A, avisando no grupo.
7. **Nenhuma dependência nova** sem avisar no grupo. `langgraph-prebuilt`, `openai` e `python-multipart` já estão no `uv.lock`.
8. **Nunca commite o `.env`.** A chave fica só na sua máquina.

## Estilo de código

Enxuto e com cara de escrito por gente: nomes em português, sem comentários explicando o óbvio, sem docstrings longas, sem abstrações que ninguém pediu. Funções pequenas. Em caso de dúvida, a solução mais simples que funciona na demo. A exceção são as tools do agente: cada uma tem uma docstring de uma linha, porque é ela que o modelo lê para decidir quando chamar.

## Stack

- Backend: Python 3.11+, FastAPI, LangGraph (`create_react_agent`) + langchain-openai, pydantic-settings. Porta 8000. Código em `backend/app/`, testes em `backend/tests/` (pytest), lint com ruff.
- Dependências do backend com `uv`: ficam em `backend/pyproject.toml` e `backend/uv.lock` (não existe `requirements.txt`). Para adicionar: `uv add <pacote>`, avisando no grupo.
- Frontend: React + Vite em TypeScript. Porta 5173. Sem biblioteca de UI. Gravação com `MediaRecorder` (`audio/webm`). Lint com oxlint, build com `tsc -b && vite build`. URL da API em `VITE_API_URL`.
- Modelo: OpenAI, com a chave em `OPENAI_API_KEY`, o modelo do agente em `OPENAI_MODEL` e o de transcrição em `OPENAI_TRANSCRIBE_MODEL` (padrão `gpt-4o-transcribe`), no `backend/.env`. `DEMO_CACHE=ler` repete do `data/cache/` as respostas reais do modelo; `DEMO_CACHE=gravar` chama o modelo e grava.
- Sem banco e sem login: pacientes vêm de `data/pacientes/*.json`, enfermeiros e escala de `data/enfermeiros.json`, e registros novos e passagens ficam em memória.

## Quem é dono de quê

| Arquivo | Dono |
|---|---|
| backend/app/main.py, config.py, contrato.py, prontuario.py, enfermeiros.py, schemas.py, backend/pyproject.toml, uv.lock | A |
| backend/app/llm.py, voz.py, assistente.py, ferramentas.py, graph/*, prompts.py, backend/prompts/assistente.md, enfermagem.md | B |
| backend/app/passagem.py, transcricao.py, backend/prompts/passagem.md | C |
| backend/tests/* | o dono do módulo testado |
| data/pacientes/*.json, data/enfermeiros.json | A (texto revisado pela Gabi) |
| data/cache/voz_*.json | B |
| data/cache/passagem_*.json | C |
| data/audio/* | Gabi |
| frontend/src/api.ts, tipos.ts, App.tsx, main.tsx, texto.ts, SeletorEnfermeiro.tsx, Prontuario.tsx, Registro.tsx, FiltroTipos.tsx, estilos.css | A |
| frontend/src/BotaoFalar.tsx, RespostaVoz.tsx | B |
| frontend/src/NotaPassagem.tsx, MeuPlantao.tsx | C |
| frontend/src/<Componente>.css | o dono do componente |
| README.md, backend/.env.example, frontend/.env.example | A |
| docs/* | Gabi |
| .agents/skills/*, .github/copilot-instructions.md, specs/* | quem usa (cada um cuida da sua pasta em `specs/`) |

`estilos.css` guarda só os tokens (cores, tipografia, espaçamento) que vêm do protótipo da Gabi. O estilo de cada componente fica no `.css` do próprio componente.

## Contrato v2 (congelado)

```
Paciente:   {id, leito, nome, idade, motivo_internacao, dia_internacao}

Registro:   {id, tipo, dia, hora, autor, texto,
             status: null | "rascunho" | "assinado",
             nota: NotaIPASS | null}          // nota só existe quando tipo == "passagem"
  tipo:     "evolucao" | "enfermagem" | "prescricao" | "exame" | "nutricao" | "passagem"
  id:       prefixo do tipo + número: EV, EN, PR, EX, NU, PA (ex.: PR-3)

Fonte:      {registro_id, trecho}
  registro_id: id de um registro, ou "AUDIO-PS-n" quando o trecho vem da transcrição da passagem PS-n

Ponto:      {texto, fontes: [Fonte]}

NotaIPASS:  {gravidade_geral: "estavel" | "atencao" | "instavel",
             resumo, pontos: [Ponto], acoes: [Ponto], contingencias, sintese_receptor}
  sintese_receptor: "" até quem recebe o plantão preencher no ciente

Enfermeiro: {id, nome, turno: "dia" | "noite", leitos: [paciente_id]}

Passagem:   {id, de: enfermeiro_id, para: enfermeiro_id, criada_em, transcricao,
             pacientes: [PassagemPaciente],
             status: "rascunho" | "entregue" | "ciente", ciente_em: str | null}
  id:       gerado pelo código: "PS-1", "PS-2"...

PassagemPaciente: {paciente_id, registro_id, mencionado_no_audio: bool}
  registro_id: o registro "passagem" (PA-n) gravado no prontuário do paciente

AcaoVoz:    {tool, argumentos, resultado}     // o que o agente fez, para mostrar na tela

RespostaVoz:{transcricao, resposta, acoes: [AcaoVoz], fontes: [Fonte],
             registros: [Registro], passagem: Passagem | null}
```

Os modelos Pydantic ficam em `backend/app/contrato.py`. Saem da v1: `Achado`, `Alerta`, `RespostaAgente`, `PedidoSintese`, `RespostaSintese` e o `alerta_id` das ações. No frontend, os mesmos tipos ficam em `frontend/src/tipos.ts` (A), espelhando o `contrato.py`.

## Endpoints

```
GET  /health                                      -> {status: "ok"}
POST /chat                                        body: {message} -> {reply}   (teste da OpenAI, fora da demo)
GET  /pacientes                                   -> [Paciente]
GET  /pacientes/{id}/prontuario                   -> {paciente, registros: [Registro]}
POST /pacientes/{id}/registros                    body: Registro sem id -> Registro (id gerado)
POST /pacientes/{id}/registros/{registro_id}/assinar  body: {enfermeiro_id} -> Registro
                                                  (só "enfermagem" e "passagem" em rascunho; 404 se não existir, 409 se não puder)
POST /voz                                         multipart: arquivo, enfermeiro_id, paciente_id?, modo?("passagem")
                                                  -> RespostaVoz
POST /voz/texto                                   body: {texto, enfermeiro_id, paciente_id?, modo?} -> RespostaVoz
GET  /enfermeiros                                 -> [Enfermeiro]
GET  /enfermeiros/{id}/passagens                  -> [Passagem]   (as entregues para ele)
GET  /passagens/{id}                              -> Passagem
POST /passagens/{id}/ciente                       body: {sintese_receptor} -> Passagem
```

`/voz/texto` pula a transcrição: serve para teste, para o pytest e de plano B no palco.

A passagem grava, no prontuário de cada paciente, um registro `passagem` com `status: "rascunho"`. Se já existir um rascunho, ele é substituído. No ciente, esses registros viram `assinado`. Notas assinadas nunca são apagadas.

## O agente (B)

`assistente.py` monta um `create_react_agent(get_llm(), FERRAMENTAS, prompt=...)` com `recursion_limit` 12. O `enfermeiro_id` e o `paciente_id` da tela chegam às tools pelo `config["configurable"]`, nunca pelo modelo.

| Tool | Argumentos | O que faz | Escreve? |
|---|---|---|---|
| `listar_pacientes` | — | Leitos do enfermeiro da sessão | não |
| `ler_prontuario` | `paciente_id`, `tipos?`, `desde_dia?` | Registros do paciente | não |
| `registrar_evolucao` | `paciente_id`, `texto` | Registro `enfermagem` em rascunho, autor = enfermeiro da sessão | rascunho |
| `resumir_paciente` | `paciente_id` | Resumo com fontes validadas | não |
| `listar_enfermeiros` | — | Resolve "pro Marcos" em um id | não |
| `preparar_passagem` | `para`, `paciente_ids` | Chama `passagem.preparar` (C) | rascunho |
| `entregar_passagem` | `passagem_id` | Chama `passagem.entregar` (C) | só a entrega |

A troca de plantão é percebida quando o agente escolhe `preparar_passagem`. A tool recusa `para` inexistente ou igual a quem fala, e leito fora da escala; o agente então pergunta. Com `modo: "passagem"` (botão "Passar plantão"), o prompt já diz que é passagem.

Os critérios de `backend/prompts/enfermagem.md` (observação sem resposta, prescrição que pode piorar o que a enfermagem viu, riscos somados, cuidado que o plano exige e não está registrado) entram no prompt do resumo e da passagem.

## Funções compartilhadas do backend

```
app/prontuario.py (A)
  paciente(paciente_id) -> Paciente
  registros(paciente_id) -> [Registro]
  adicionar_registro(paciente_id, dados) -> Registro
  buscar_registro(paciente_id, registro_id) -> Registro | None
  remover_registro(paciente_id, registro_id) -> None
  trecho_existe(paciente_id, registro_id, trecho) -> bool   // ignora maiúsculas e espaços repetidos
  normalizar(texto) -> str
  fontes_validas(paciente_id, fontes, transcricao="") -> [Fonte]   // registro via trecho_existe, "AUDIO-" via transcrição
  substituir_rascunho_passagem(paciente_id, registro) -> Registro   // remove o rascunho "passagem" anterior; assinados ficam
  assinar(paciente_id, registro_id, enfermeiro_id) -> Registro      // autor vira "Assinado por <nome> às HH:MM"

app/enfermeiros.py (A)
  enfermeiros() -> [Enfermeiro]
  enfermeiro(enfermeiro_id) -> Enfermeiro

app/llm.py (B)
  get_llm() -> ChatOpenAI          // único lugar que cria o cliente
  gerar_json_async(prompt, schema) -> dict
  transcrever(arquivo, vocabulario) -> str
  traduzir_erro(exc), LLMIndisponivel   // vira 502/503/504 no main.py

app/passagem.py (C)
  preparar(de, para, paciente_ids, transcricao) -> Passagem
  entregar(passagem_id) -> Passagem
  passagens_para(enfermeiro_id) -> [Passagem]
  ciente(passagem_id, sintese_receptor) -> Passagem
```

Ninguém acessa os JSONs direto, só por essas funções, e ninguém valida fonte fora do `fontes_validas`. Cada módulo novo expõe um `APIRouter`, que o A registra no `app/main.py`.

## Componentes do frontend (props fixas)

```
App (A)                  guarda: enfermeiros, enfermeiroId, pacientes, pacienteId, prontuario,
                                 respostaVoz, fontesAtivas, filtros
SeletorEnfermeiro (A)    {enfermeiros, atual, onTrocar}          // simula o login; trocar é a troca de plantão
Prontuario (A)           {registros, fontesAtivas, filtros, onFiltrar, onAssinar}
Registro (A)             {registro, trechos}                     // trechos = lista de strings para marcar
FiltroTipos (A)          {filtros, onFiltrar}
BotaoFalar (B)           {enfermeiroId, pacienteId, modo, onResposta}
RespostaVoz (B)          {resposta, onSelecionarFonte}
NotaPassagem (C)         {registro, onAssinar, onSelecionarFonte} // Prontuario usa quando tipo == "passagem"
MeuPlantao (C)           {enfermeiroId, onAbrirPaciente, onSelecionarFonte}

texto.ts (A)             normalizar(texto) — a mesma regra do trecho_existe do backend
```

Os componentes recebem as props tipadas com os tipos de `tipos.ts`. Depois de uma resposta de voz ou de um ciente, o App busca o prontuário de novo.

## Situação atual

- Pronto: contrato v1 em `contrato.py`, prontuário em memória com `/pacientes`, `/prontuario` e `/registros`, dados dos leitos 3 e 5, prompt de enfermagem, `/chat` com a OpenAI e testes do backend.
- Falta: contrato v2 e `enfermeiros.py` (A), `gerar_json_async`, `transcrever`, o agente com as tools e `/voz` (B), `passagem.py` e a montagem da nota com fontes (C), o frontend do produto (hoje é só a tela de teste do `/chat`), o cache em `data/cache/` e os áudios em `data/audio/`.
- Sai: os prompts `clinico.md`, `farmacia.md` e `nutricao.md` (B apaga). Os agentes antigos (`312191e`) e a síntese antiga (`22fc461`) não serão portados; da síntese, só a montagem da nota I-PASS e o "substitui o rascunho" servem de base para o `passagem.py`.

## Gabarito do leito 3 (só para testar; hipótese clínica, a Gabi valida com o mentor)

O resumo e a passagem do leito 3 devem trazer:

| Ponto esperado | Gravidade | Registros de origem |
|---|---|---|
| Insulina NPH mantida com o paciente em jejum para endoscopia | alta | PR-3, NU-2, EV-3 |
| Creatinina 1,0 → 1,9 em 48h, com diurese reduzida, metformina e cetoprofeno mantidos | alta | EX-1, EX-2, EN-2, PR-3 |
| Desorientação noturna com clonazepam: risco de queda | média | EN-1, PR-2 |

Sem os agentes de farmácia e clínico, quem precisa achar os três é o prompt de enfermagem. Se um ponto falhar, ajuste o critério do prompt, nunca o gabarito.

Leito 5 é o controle: passagem estável, sem pendência grave.

## Demo (o que precisa funcionar no palco)

1. Seletor em **Enf. Paula (noite)**, leito 3 aberto. Ela dita a evolução da madrugada; aparece "Registrou EN-3" e o EN-3 entra em rascunho na linha do tempo. Ela assina.
2. Paula pergunta "como está o leito 3?". O resumo aparece; clicar num ponto acende o registro de origem e a linha do tempo rola até ele.
3. Paula grava a passagem para o Marcos falando só do leito 3. A tela mostra "Passagem de plantão detectada: Paula → Marcos". O leito 5 entra como "não mencionado no áudio".
4. Seletor em **Enf. Marcos (dia)**. Em "Meu plantão" está a passagem. Ele clica numa fonte, escreve a síntese dele e dá ciente.

Áudios em `data/audio/` (Gabi): `evolucao_leito3`, `pergunta_resumo` e `passagem_paula_marcos`, gravados com voz de gente. A tela tem "Usar áudio de exemplo" para o caso de o microfone falhar.

## Cronograma (horário do relógio)

| Hora | O quê |
|---|---|
| 9:20–9:40 | Contrato v2 congelado no `contrato.py` e no `tipos.ts`. Merge 1 |
| 9:40–12:00 | Bloco 1, em paralelo: agente com `ler_prontuario` e `registrar_evolucao` via `/voz/texto` (B), passagem e caixa de entrada (C), enfermeiros, seletor e prontuário (A), áudios e protótipo (Gabi) |
| 10:30 | Mentoria (Gabi valida o fluxo da enfermagem e os casos clínicos) |
| 10:45 | Merge 2: `llm.py` real, agente com tools, endpoints reais |
| **12:00** | **Checkpoint: demo de ponta a ponta com texto digitado (`/voz/texto`). Merge 3** |
| 12:00–14:30 | Bloco 2: áudio (`/voz`, `BotaoFalar`), detecção automática da passagem, cache, fidelidade ao protótipo, robustez |
| 14:30 | Merge 4 |
| 14:50 | **Feature freeze.** A partir daqui, só correções |
| 14:50–15:40 | README final, teste em máquina limpa, ensaio, vídeo de backup |
| 15:40–16:00 | Submissão |

O almoço não está no cronograma. Quando souberem o horário, encaixem e puxem os blocos.

**Se o checkpoint das 12:00 falhar, cortes nesta ordem:** (1) a detecção automática sai e fica só o botão "Passar plantão"; (2) o áudio sai e a demo roda com texto digitado no `/voz/texto`; (3) o filtro por tipo sai. A passagem com fontes fica sempre.

## Planejar antes de codar (SDD, opcional)

Para uma task não trivial, dá para planejar antes de implementar com as skills em `.agents/skills/`:

1. Escreva o pedido em `specs/<id>/tasks.txt`, com uma pasta por pessoa: `sdd-001` A, `sdd-002` B, `sdd-003` C, `sdd-004` D.
2. Rode `code-planner`. Ele gera `specs/<id>/tasks.md`; se tiver dúvida, sai com `status: blocked` e as perguntas em aberto.
3. Rode `code-implementer` e depois `code-reviewer`, que responde `APROVADO` ou `AJUSTES NECESSARIOS`.
4. `open-pull-request` só roda quando alguém pedir.

`hackia-architecture` responde onde criar arquivos e quem é dono de quê. Este arquivo vale mais que as skills e que `docs/01-05`: se algo divergir, siga este arquivo e corrija o resto.

## Git

- Uma branch por pessoa: `a-prontuario`, `b-agentes`, `c-sintese`, `d-docs`.
- `git pull origin main` na sua branch antes de cada merge.
- Merge na `main` só nos horários combinados. Depois das 14:50, só o A faz merge.
- Commits pequenos e frequentes, com mensagem curta em português.
