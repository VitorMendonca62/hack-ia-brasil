# Tasks de B: os 4 agentes e o painel da equipe

Leia `AGENTS.md` antes. Você é dono do wrapper da OpenAI, dos 4 agentes e do painel da equipe no front. C depende do seu `llm.py`, então a task B1 vem primeiro.

Arquivos seus: `backend/llm.py`, `agentes.py`, `prompts/*.md`, `data/mocks/*`, `data/cache/*_agente_*.json`, `frontend/src/revisao.js`, `PainelEquipe.jsx`, `CardAgente.jsx`, `Alerta.jsx` e os `.css` desses componentes.

Branch: `b-agentes`.

---

## B1. Wrapper da OpenAI (9:40–10:15) — bloqueia C

- `llm.py` com `gerar_json(prompt, schema)` e `gerar_json_async(prompt, schema)`, usando o SDK `openai`.
- Saída estruturada com a Responses API: `responses.parse(model, input, text_format=<modelo Pydantic>)`. A versão assíncrona usa `AsyncOpenAI`.
- O `schema` precisa ser um `BaseModel` com todos os campos obrigatórios (a saída estrita não aceita defaults). Para listas, embrulhe num modelo.
- Lê `OPENAI_API_KEY` e `OPENAI_MODEL` do `.env`.
- Em caso de erro, lança uma exceção com uma mensagem clara. Quem chama decide o que fazer.

**Pronto quando:** um teste rápido com um schema simples devolve um dict válido, e você avisou o C no grupo.

## B2. Os 4 agentes no backend (10:15–11:15)

**Endpoint** `POST /pacientes/{id}/agentes/{agente}`:
1. Busca os registros com `registros(paciente_id)`, ignorando os de tipo `passagem`.
2. Formata cada registro numa linha: `[PR-3 | prescricao | Dia 3 11:30 | Dr. Ricardo Lima] texto`.
3. Monta o prompt: o arquivo do agente em `prompts/` + as regras comuns + os registros.
4. Chama `gerar_json_async` com o schema de uma lista de achados, sem `id` (o modelo não gera id).
5. Para cada fonte, confere com `trecho_existe`. Remove as fontes inválidas e descarta o achado que ficar sem nenhuma.
6. Gera os ids no código (`farmacia-1`, `farmacia-2`...).
7. Devolve `{agente, achados, descartados}`.
8. 404 se o agente não for um dos 4.

**Regras comuns a todos os prompts:**
- Use só o que está nos registros. Não invente dados.
- Cada achado precisa de pelo menos uma fonte, com o `trecho` copiado letra por letra do texto do registro: um pedaço curto e contínuo, sem reticências e sem paráfrase.
- Foque em riscos que só aparecem cruzando registros de tipos ou de dias diferentes.
- Se não houver risco, devolva a lista vazia. Lista vazia é uma resposta boa.
- No máximo 3 achados por agente.
- Escreva em português, com um título curto e uma ação sugerida objetiva.

**Critério de cada agente** (um arquivo em `prompts/`):
- **Clínico:** tendências de exames ao longo dos dias e problemas que aparecem nos exames ou na enfermagem mas não estão na evolução médica.
- **Enfermagem:** sinais registrados pela enfermagem (comportamento, diurese, quedas, sinais vitais, aceitação da dieta) que não aparecem na evolução nem na prescrição.
- **Farmácia:** cada item da prescrição vigente contra a função renal, o jejum ou a dieta, a idade, as interações e os medicamentos de risco em idosos.
- **Nutrição:** a dieta prescrita contra os exames e procedimentos programados (jejum), a glicemia e os medicamentos que dependem de alimentação.

**Proibido:** citar no prompt qualquer um dos riscos do gabarito (insulina, jejum, creatinina, clonazepam, endoscopia...). Os critérios precisam ser gerais. É isso que separa "a IA encontrou" de "a gente escreveu a resposta".

**Pronto quando:**
- No leito 3, rodando 3 vezes seguidas: a farmácia e a nutrição encontram o risco da insulina com jejum, e a farmácia encontra o da creatinina, com fontes válidas.
- No leito 5, no máximo um achado de gravidade baixa somando os 4 agentes.
- Se algum caso falhar, ajuste o critério geral do agente, nunca o gabarito.

## B3. Orquestração e painel no front (11:15–12:00)

- `revisao.js`: `useRevisao(pacienteId)` devolve `{estados, alertas, nota, revisando, rodar, tentarDeNovo}`.
  - `rodar()` põe os 4 cards em `lendo`, dispara as 4 chamadas em paralelo (`Promise.allSettled`) e atualiza cada card quando o seu agente responde (`concluido` com o total, ou `erro`).
  - Quando os 4 terminam, junta os achados e chama `POST /sintese`, enviando `alertas_anteriores` (os alertas da revisão anterior, se houver).
  - Se um agente falhar, a síntese roda com os que funcionaram, e o card mostra "Não foi possível revisar. Tentar de novo."
- `PainelEquipe`: os 4 `CardAgente` e, abaixo, a lista de `Alerta`, com os ativos ordenados por gravidade e os resolvidos no fim.
- `CardAgente`: os estados não revisado, lendo, concluído e erro, cada um com o ícone e a cor do agente, iguais ao protótipo.
- `Alerta`: título, gravidade (cor + ícone + texto), selos dos agentes e "Ver no prontuário". No status `resolvido`, aparece riscado com "Resolvido em EV-4".

**Pronto quando:** no checkpoint, os cards terminam em momentos diferentes e clicar num alerta acende as fontes (via `onSelecionarAlerta`, que o App do A liga ao prontuário).

## B4. Cache de demo e robustez (12:00–14:30)

- Toda resposta bem-sucedida de agente é salva em `data/cache/{paciente}_agente_{agente}.json`.
- Com `DEMO_CACHE=1` no `.env`, o endpoint lê do cache em vez de chamar o modelo, esperando de 1 a 3s para os cards continuarem terminando em tempos diferentes.
- Commitar o cache do leito 3 e do leito 5 gerado por uma rodada real boa. Esse é o plano B se a internet ou a API falharem no palco.
- Medir quanto tempo leva uma revisão completa e contar no grupo.
- Fidelidade visual do painel ao protótipo.
