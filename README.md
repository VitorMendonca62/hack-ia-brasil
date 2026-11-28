# Repasse — assistente de voz da enfermagem

Projeto do Hack IA Brasil, track Saúde. **Repasse** é o nome do produto na tela.

**O problema.** Na enfermaria, a enfermagem é quem percebe primeiro que algo está errado e quem administra cada dose. Mesmo assim, o que ela vê se perde em dois pontos. O registro fica para o fim do plantão, longe do leito. E a passagem de plantão é falada no corredor, depende da memória de quem sai e não fica registrada.

**A solução.** Um assistente de voz para o enfermeiro, ligado ao prontuário:

1. **Evolução por voz.** O enfermeiro dita à beira do leito, e o registro entra no prontuário como rascunho para ele conferir e assinar.
2. **Resumo sob demanda.** "Como está o leito 3?" devolve um resumo curto, em que cada ponto cita o trecho do prontuário de onde saiu.
3. **Passagem de plantão.** Quem sai grava a passagem falando dos pacientes. O sistema escreve uma nota I-PASS por paciente, juntando o áudio com o prontuário, e entrega para quem assume, que dá ciente. Os pacientes que não foram citados na fala aparecem marcados como "não mencionado no áudio".

## Central e bot: duas portas, uma fonte de verdade

O produto tem dois canais de entrada e um só lugar onde o dado mora.

```
  Beira do leito                         Posto de enfermagem
  (celular, WhatsApp)                    (computador, central web)
        │ áudio                                │ áudio ou texto
        └──────────────►  MESMO AGENTE  ◄──────┘
                    (identifica quem fala, lê o prontuário,
                     confere cada fonte, cria rascunho)
                                 │
                                 ▼
                    PRONTUÁRIO  (fonte única de verdade)
                    rascunho → assinado · passagem → entregue → ciente
                                 │
        ┌────────────────────────┴────────────────────────┐
        ▼                                                 ▼
  WhatsApp: resposta curta + aviso com link     Central: revisar, assinar, ver as
  ("A Paula te passou o plantão")               fontes, linha do tempo, Receber   
```

| | Bot (WhatsApp) | Central (web) |
|---|---|---|
| Para quê | Capturar e avisar no meio do plantão | Revisar, assinar, consultar |
| Guarda dado? | Não | Sim, é o prontuário |
| Assina? | Não | Sim, e dá ciente |

Os dois canais chamam os mesmos endpoints (`/voz` e `/voz/texto`), passam pelas mesmas regras e gravam no mesmo prontuário. A identidade de quem fala vem do cadastro da escala, nunca do que é dito.

No protótipo, o bot aparece na aba **Bot (celular)** da central: dois celulares lado a lado, o da Paula (noite) e o do Marcos (dia), com a central do prontuário no meio. O que um faz pelo celular aparece na hora no prontuário e no celular do outro. O visual é de um app de mensagens genérico; a integração com um número de WhatsApp de verdade fica para depois do hackathon.

## Regras que o sistema garante em código

- **Sem fonte, sem frase.** Todo ponto de resumo e de passagem traz `fontes: [{registro_id, trecho}]`. O código confere cada trecho: no texto do registro ou, quando a fonte é o áudio (`AUDIO-PS-n`), na transcrição. Ponto sem fonte válida não aparece.
- **Humano no circuito.** A IA só cria rascunhos. A evolução vale depois que o enfermeiro assina, e a passagem, depois que quem assume dá ciente.
- **Identidade pelo código.** O autor do registro, quem passa e quem recebe o plantão vêm da sessão, nunca do modelo.
- **Só dados fictícios.** Os pacientes e os enfermeiros são sintéticos.

## Como rodar

Requisitos: Python 3.11+, [uv](https://docs.astral.sh/uv/) e Node.js 20+.

### Backend (porta 8000)

```bash
cd backend
cp .env.example .env        # coloque sua OPENAI_API_KEY
uv sync
uv run fastapi dev app/main.py
```

A documentação interativa fica em http://localhost:8000/docs.

### Frontend (porta 5173)

```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```

A tela fica em http://localhost:5173. A URL da API vem de `VITE_API_URL` (padrão `http://localhost:8000`).

### Deploy da demo

1. No [Railway](https://railway.com/dashboard), crie um serviço a partir deste repositório, na raiz. O `Dockerfile` sobe a API em um processo, na porta `PORT`.
2. Antes de publicar, monte um volume em `/app/data/pacientes`, mantenha uma réplica sem suspensão por inatividade e configure o health check em `/health`. O primeiro boot copia os prontuários fictícios para o volume sem sobrescrever os existentes. Os prontuários persistem entre deploys; a caixa de passagens continua em memória e é reiniciada.
3. Defina `CORS_ORIGINS` no Railway como `["https://hack-ia-brasil.vercel.app"]`, gere o domínio HTTPS da API e confira `/health`.
4. Na [Vercel](https://vercel.com/vitormendonca62s-projects/hack-ia-brasil/settings/environment-variables), defina `VITE_API_URL` para **Production** com a URL HTTPS da API, sem barra final, e faça um novo deploy do frontend. O Vite grava essa URL no build.

O deploy público é só para dados fictícios. Como não há autenticação nem limite de uso por pessoa, não configure chaves de provedores nessa instância pública. As rotas básicas do prontuário funcionam sem chaves.

### Configuração (`backend/.env`)

| Variável | Obrigatória | Padrão | O quê |
|---|---|---|---|
| `OPENAI_API_KEY` | sim | — | Chave da OpenAI, usada pelo agente (https://platform.openai.com/api-keys) |
| `OPENAI_MODEL` | sim | — | Modelo do agente (o time usa `gpt-6-luna`) |
| `ELEVENLABS_API_KEY` | para áudio | — | Chave da ElevenLabs, usada para transcrever o áudio (`POST /voz`) |
| `ELEVENLABS_TRANSCRIBE_MODEL` | não | `scribe_v1` | Modelo de transcrição |
| `OPENAI_TEMPERATURE` | não | `0` | |
| `OPENAI_TIMEOUT_SECONDS` | não | `30` | |
| `OPENAI_MAX_RETRIES` | não | `2` | |
| `DEMO_CACHE` | não | vazio | Reservado para o cache de demo; hoje não tem efeito |

O `.env` nunca é versionado: as chaves ficam só na sua máquina. Sem a chave da OpenAI, a API sobe normalmente e as rotas que chamam o modelo respondem 503. Sem a chave da ElevenLabs, só o áudio deixa de funcionar: o texto (`/voz/texto` e o campo de texto da tela) continua igual.

### Voltar ao estado inicial antes da demo

Os registros novos (evoluções ditadas e notas de passagem, inclusive as assinaturas) são **gravados no JSON do paciente** em `data/pacientes/`, então sobrevivem a um reinício do backend. As passagens em si (a caixa "Receber" de quem assume) ficam em memória e somem no reinício. Para voltar ao prontuário original antes de ensaiar ou apresentar:

```bash
git checkout data/pacientes/   # e reinicie o backend
```

Cuidado para não commitar `data/pacientes/` depois de um ensaio.

## A tela

A central **Repasse** (http://localhost:5173) tem um menu lateral e um seletor de enfermeiro, que simula o login: trocar de Paula para Marcos é a troca de plantão.

| Aba | O quê |
|---|---|
| Início | Os pacientes do plantão e os rascunhos para conferir e assinar |
| Paciente | Assistente à esquerda, prontuário à direita; clicar numa fonte acende o registro |
| Agente | Conversa por voz ou texto sobre os pacientes do plantão |
| Passar plantão | Grava a passagem (`modo: "passagem"`) |
| Receber | As passagens entregues para quem assume, com a nota I-PASS de cada leito e o ciente |
| Escala | Quem está em cada turno e quais leitos |
| Bot (celular) | Os celulares da Paula e do Marcos, com a central no meio |

O microfone só funciona em `localhost` ou `https`: abra pelo `localhost`, não pelo IP da rede. Se o microfone falhar, o campo de texto faz o mesmo caminho.

## Testando sem a tela

Com o backend rodando, dá para fazer o roteiro inteiro pelo `/docs` ou com `curl`. O `/voz/texto` faz o mesmo que o `/voz`, só que recebe texto em vez de áudio.

```bash
# 1. Evolução ditada pela Paula (vira EN-3 em rascunho)
curl -X POST localhost:8000/voz/texto -H 'Content-Type: application/json' \
  -d '{"texto": "leito 3, três da manhã, paciente desorientado, tentou sair do leito, grades elevadas", "enfermeiro_id": "paula", "paciente_id": "leito3"}'

# 2. Resumo com fontes
curl -X POST localhost:8000/voz/texto -H 'Content-Type: application/json' \
  -d '{"texto": "como está o leito 3?", "enfermeiro_id": "paula"}'

# 3. Passagem de plantão da Paula para o Marcos, falando só do leito 3
curl -X POST localhost:8000/voz/texto -H 'Content-Type: application/json' \
  -d '{"texto": "passando o plantão pro Marcos. Leito 3, seu José, passou a noite desorientado", "enfermeiro_id": "paula", "modo": "passagem"}'

# Áudios gravados pelo time (rodar na raiz do repositório; precisa da ELEVENLABS_API_KEY)
curl -X POST localhost:8000/voz -F arquivo=@data/audio/evolucao_leito3.webm -F enfermeiro_id=paula

# 4. Caixa do Marcos e ciente
curl localhost:8000/enfermeiros/marcos/passagens
curl -X POST localhost:8000/passagens/PS-1/ciente -H 'Content-Type: application/json' \
  -d '{"sintese_receptor": "Ciente, vou confirmar com o médico antes das 7h."}'
```

## Roteiro da demo

Comece com `git checkout data/pacientes/` e o backend reiniciado.

1. **Paula (noite), leito 3.** Ela dita a evolução da madrugada: aparece "Registrou EN-3", e o EN-3 entra em rascunho na linha do tempo. Ela assina.
2. **"Como está o leito 3?"** O resumo aparece. Clicar num ponto acende o registro de origem.
3. **Passar plantão para o Marcos, falando só do leito 3.** O leito 5 entra como "não mencionado no áudio".
4. **Marcos (dia), aba Receber.** A passagem está lá. Ele confere as fontes, escreve a síntese dele e dá ciente.

Os mesmos quatro passos funcionam pela aba **Bot (celular)**, que mostra a Paula e o Marcos ao mesmo tempo.

O leito 3 tem três riscos que só aparecem cruzando prescrição, enfermagem, nutrição e exames. O leito 5 é o controle: um paciente estável, que não deve gerar pendência grave.

## Endpoints

| Método | Rota | O quê |
|---|---|---|
| GET | `/health` | Health check |
| GET | `/pacientes` | Lista de pacientes |
| GET | `/pacientes/{id}/prontuario` | `{paciente, registros}` |
| POST | `/pacientes/{id}/registros` | Cria um registro (id gerado: EV, EN, PR, EX, NU, PA) |
| POST | `/pacientes/{id}/registros/{registro_id}/assinar` | `{enfermeiro_id}` → assina rascunho de `enfermagem` ou `passagem` (404 se não existir, 409 se não puder) |
| POST | `/voz` | multipart: `arquivo`, `enfermeiro_id`, `paciente_id?`, `modo?` ("passagem") → transcreve e responde |
| POST | `/voz/texto` | `{texto, enfermeiro_id, paciente_id?, modo?}` → mesmo fluxo, sem transcrição |
| GET | `/enfermeiros` | Escala: enfermeiros, turnos e leitos |
| GET | `/enfermeiros/{id}/passagens` | Passagens entregues para o enfermeiro |
| GET | `/passagens/{id}` | Uma passagem |
| POST | `/passagens/{id}/ciente` | `{sintese_receptor}` → assina as notas da passagem |
| POST | `/chat` | Teste da OpenAI, fora da demo |

As respostas de `/voz` e `/voz/texto` trazem `{transcricao, resposta, acoes, fontes, registros, passagem}`. O campo `acoes` lista as tools que o agente chamou de verdade. Os erros do provedor de LLM viram 502, 503 ou 504, sempre com `{"detail": ...}` e sem detalhes internos.

## Arquitetura

```
backend/app/
├── main.py         app FastAPI, CORS e routers
├── config.py       configurações (lê o .env)
├── contrato.py     modelos do contrato v2 (Registro, Ponto, NotaIPASS, Passagem, RespostaVoz...)
├── prontuario.py   prontuário (carrega e grava data/pacientes/*.json), fontes_validas e assinar
├── enfermeiros.py  escala de enfermeiros (data/enfermeiros.json)
├── llm.py          único lugar que fala com os modelos: get_llm e gerar_json_async (OpenAI), transcrever (ElevenLabs)
├── voz.py          POST /voz e /voz/texto
├── assistente.py   agente LangGraph (create_react_agent) que decide quais tools chamar
├── ferramentas.py  tools do prontuário: listar, ler, registrar evolução, resumir, passagem
├── passagem.py     nota I-PASS por paciente, entrega, caixa de entrada e ciente
└── prompts.py      carrega backend/prompts/*.md
backend/prompts/    assistente.md, resumo.md, passagem.md, enfermagem.md (critérios)
data/               pacientes/*.json, enfermeiros.json (fictícios), audio/ (falas gravadas pelo time)
frontend/src/       React + TypeScript: App.tsx (central Repasse), BotaoFalar, RespostaVoz, Prontuario,
                    MeuPlantao, NotaPassagem; Mensagens, Celular e Central (aba Bot); api.ts e tipos.ts espelham o contrato
```

Sem banco: os pacientes e a escala vêm de `data/`. Os registros novos são gravados de volta no JSON do paciente; as passagens ficam em memória.

## Checagens

```bash
cd backend && uv run pytest && uv run ruff check . && uv run ruff format --check .
cd frontend && npm run lint && npm run build
```

Os testes do backend usam um modelo falso e não precisam de chave nem de internet.

## O que fica fora do protótipo

- Login de verdade e integração com o prontuário do hospital (HL7 FHIR, MV, Tasy).
- O bot num número de WhatsApp de verdade: no protótipo ele é a aba Bot (celular).
- Notificação real e aviso à coordenação quando a passagem não recebe ciente.
- Leitura da folha de anotações em papel por foto: a voz resolve o mesmo problema sem depender de letra à mão.
- LGPD do áudio em produção: dado de saúde é sensível. É preciso consentimento, retenção curta do áudio e um provedor com contrato de tratamento de dados.

## Time

Projeto feito em ~6 horas durante o Hack IA Brasil. O processo de desenvolvimento (plano → implementação → revisão) está em `specs/`, e as regras do time estão no `AGENTS.md`.
