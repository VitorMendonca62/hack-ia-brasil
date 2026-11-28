# Contexto do projeto (leia antes de qualquer tarefa)

Hackathon Hack IA Brasil, track Saúde. 4 pessoas, ~6h de desenvolvimento, entrega às 16h00. Os jurados vão clonar e rodar o código, então tudo precisa funcionar a partir do README.

Cada pessoa tem um arquivo de tasks em `docs/tasks/`. Leia este arquivo e depois o seu.

## O produto

Na troca de plantão da enfermaria, quem assume recebe o prontuário picado por disciplina e por dia. Riscos que só aparecem cruzando prescrição, enfermagem, nutrição e exames passam despercebidos.

Uma equipe de 4 agentes de IA (clínico, enfermagem, farmácia, nutrição) lê o prontuário inteiro de um paciente internado. Um sintetizador junta os achados em alertas e escreve uma nota de passagem I-PASS, que entra no prontuário como rascunho para o médico assinar. Todo achado cita o trecho literal do registro de onde saiu.

## Regras que valem para todo mundo

1. **Sem fonte, sem achado.** Todo achado traz `fontes: [{registro_id, trecho}]`. O backend confere se cada `trecho` existe no registro (`trecho_existe`). Fonte inválida é removida, e o achado que fica sem nenhuma fonte é descartado.
2. **Nada de fingir.** Os prompts dos agentes não podem mencionar os riscos plantados (insulina, jejum, creatinina, clonazepam etc.). O gabarito abaixo serve só para testar. O cache de demo guarda respostas reais do modelo, nunca respostas escritas à mão.
3. **Só edite os arquivos que são seus** (tabela abaixo). Se precisar mudar algo de outra pessoa, peça para ela.
4. **O contrato está congelado.** Mudanças só com o OK da Gabi e do A, avisando no grupo.
5. **Nenhuma dependência nova** sem avisar no grupo.
6. **Nunca commite o `.env`.** A chave fica só na sua máquina.

## Estilo de código

Enxuto e com cara de escrito por gente: nomes em português, sem comentários explicando o óbvio, sem docstrings longas, sem abstrações que ninguém pediu. Funções pequenas. Em caso de dúvida, a solução mais simples que funciona na demo.

## Stack

- Backend: Python 3.11+, FastAPI, LangGraph + langchain-openai, pydantic-settings. Porta 8000. Código em `backend/app/`, testes em `backend/tests/` (pytest), lint com ruff.
- Dependências do backend com `uv`: ficam em `backend/pyproject.toml` e `backend/uv.lock` (não existe `requirements.txt`). Para adicionar: `uv add <pacote>`, avisando no grupo.
- Frontend: React + Vite em TypeScript. Porta 5173. Sem biblioteca de UI. Lint com oxlint, build com `tsc -b && vite build`. URL da API em `VITE_API_URL`.
- Modelo: OpenAI, com a chave em `OPENAI_API_KEY` e o nome do modelo em `OPENAI_MODEL` no `backend/.env`.
- Sem banco: os pacientes vêm de `data/pacientes/*.json` e os registros novos ficam em memória.

## Quem é dono de quê

| Arquivo | Dono |
|---|---|
| backend/app/main.py, config.py, contrato.py, prontuario.py, schemas.py, backend/pyproject.toml, uv.lock | A |
| backend/app/llm.py, agentes.py, prompts.py, graph/*, backend/prompts/*.md | B |
| backend/app/sintese.py, transcricao.py | C |
| backend/tests/* | o dono do módulo testado |
| data/pacientes/*.json | A (texto revisado pela Gabi) |
| data/mocks/*, data/cache/*_agente_*.json | B |
| data/cache/*_sintese.json | C |
| data/audio/* | Gabi |
| frontend/src/api.ts, tipos.ts, App.tsx, main.tsx, texto.ts, CabecalhoPaciente.tsx, Prontuario.tsx, Registro.tsx, FiltroTipos.tsx, estilos.css | A |
| frontend/src/revisao.ts, PainelEquipe.tsx, CardAgente.tsx, Alerta.tsx | B |
| frontend/src/NotaPassagem.tsx, Ditar.tsx | C |
| frontend/src/<Componente>.css | o dono do componente |
| README.md, backend/.env.example, frontend/.env.example | A |
| docs/* | Gabi |
| .agents/skills/*, .github/copilot-instructions.md, specs/* | quem usa (cada um cuida da sua pasta em `specs/`) |

`estilos.css` guarda só os tokens (cores, tipografia, espaçamento) que vêm do protótipo da Gabi. O estilo de cada componente fica no `.css` do próprio componente.

## Contrato v1 (congelado)

```
Paciente:   {id, leito, nome, idade, motivo_internacao, dia_internacao}

Registro:   {id, tipo, dia, hora, autor, texto,
             status: null | "rascunho" | "assinado",
             nota: NotaIPASS | null}          // nota só existe quando tipo == "passagem"
  tipo:     "evolucao" | "enfermagem" | "prescricao" | "exame" | "nutricao" | "passagem"
  id:       prefixo do tipo + número: EV, EN, PR, EX, NU, PA (ex.: PR-3)

Fonte:      {registro_id, trecho}

Achado:     {id, agente, titulo, gravidade, explicacao, acao_sugerida, fontes: [Fonte]}
  agente:   "clinico" | "enfermagem" | "farmacia" | "nutricao"
  gravidade:"alta" | "media" | "baixa"
  id:       gerado pelo código, nunca pelo modelo: "farmacia-1", "farmacia-2"...

Alerta:     {id, titulo, gravidade, agentes: [agente], achado_ids: [str], fontes: [Fonte],
             status: "ativo" | "resolvido", resolvido_em: registro_id | null}
  id:       gerado pelo código: "AL-1", "AL-2"...
  fontes:   união das fontes dos achados, feita em código (o modelo não escreve fontes aqui)

NotaIPASS:  {gravidade_geral: "estavel" | "atencao" | "instavel",
             resumo, acoes: [{texto, alerta_id}], contingencias, sintese_receptor}
  sintese_receptor: sempre "" (quem recebe o plantão preenche)
```

Os modelos Pydantic ficam em `backend/app/contrato.py` (já com os ajustes `Paciente.dia_internacao`, `Registro.nota`, `Achado.id`, `Alerta.status` e `Alerta.resolvido_em`). No frontend, os mesmos tipos ficam em `frontend/src/tipos.ts` (A), espelhando o `contrato.py`.

## Endpoints

```
GET  /health                                      -> {status: "ok"}
POST /chat                                        body: {message} -> {reply}   (teste da OpenAI, fora da demo)
GET  /pacientes                                   -> [Paciente]
GET  /pacientes/{id}/prontuario                   -> {paciente, registros: [Registro]}
POST /pacientes/{id}/registros                    body: Registro sem id -> Registro (id gerado)
POST /pacientes/{id}/agentes/{agente}             -> {agente, achados: [Achado], descartados: int}
POST /pacientes/{id}/sintese                      body: {achados: [Achado], alertas_anteriores?: [Alerta]}
                                                  -> {alertas: [Alerta], nota: NotaIPASS, registro_nota: Registro}
POST /pacientes/{id}/registros/{registro_id}/assinar  -> Registro
POST /transcricao                                 multipart "arquivo" -> {texto}
POST /transcricao/exemplo                         -> {texto}   (usa o áudio de data/audio/)
```

A síntese grava a nota no prontuário como registro `passagem` com `status: "rascunho"`. Se já existir um rascunho, ele é substituído. Notas assinadas nunca são apagadas.

## Funções compartilhadas do backend (A expõe em app/prontuario.py)

```
paciente(paciente_id) -> Paciente
registros(paciente_id) -> [Registro]
adicionar_registro(paciente_id, dados) -> Registro
buscar_registro(paciente_id, registro_id) -> Registro | None
remover_registro(paciente_id, registro_id) -> None
trecho_existe(paciente_id, registro_id, trecho) -> bool   // ignora maiúsculas e espaços repetidos
```

B e C importam essas funções (`from app.prontuario import ...`) e não acessam os JSONs direto. Cada módulo novo expõe um `APIRouter`, que o A registra no `app/main.py`.

`app/llm.py` (B) hoje expõe `get_llm()` (o `ChatOpenAI`, único lugar que cria o cliente), `traduzir_erro(exc)` e a exceção `LLMIndisponivel` (vira 502/503/504 no `main.py`). Falta o B criar `gerar_json_async(prompt, schema)` em cima do `get_llm()`, que agentes e síntese usam.

## Componentes do frontend (props fixas)

```
App (A)                  guarda: pacientes, pacienteId, prontuario, alertaAtivo, filtros
CabecalhoPaciente (A)    {pacientes, paciente, onTrocar, onRevisar, revisando, onDitar}
Prontuario (A)           {registros, fontesAtivas, filtros, onFiltrar, onAssinar, onSelecionarAlerta}
Registro (A)             {registro, trechos}          // trechos = lista de strings para marcar
FiltroTipos (A)          {filtros, onFiltrar}
NotaPassagem (C)         {registro, onAssinar, onSelecionarAlerta}   // Prontuario usa quando tipo == "passagem"
PainelEquipe (B)         {estados, alertas, alertaAtivoId, onSelecionarAlerta, onTentarDeNovo}
CardAgente (B)           {agente, estado}             // estado: {status: "nao_revisado"|"lendo"|"concluido"|"erro", total}
Alerta (B)               {alerta, ativo, onClick}
Ditar (C)                {pacienteId, onNovoRegistro}

revisao.ts (B)           useRevisao(pacienteId) -> {estados, alertas, nota, revisando, rodar, tentarDeNovo}
                         rodar(): 4 chamadas de agente em paralelo, depois a síntese
texto.ts (A)             normalizar(texto) — a mesma regra do trecho_existe do backend
```

Os componentes recebem as props tipadas com os tipos de `tipos.ts`. Depois de uma revisão ou de uma nova evolução, o App busca o prontuário de novo.

## Situação atual

- Pronto: contrato, prontuário em memória com `/pacientes`, `/prontuario` e `/registros`, dados dos leitos 3 e 5, prompts dos 4 agentes, `/chat` com a OpenAI e testes do backend.
- Falta portar para `backend/app/`: os agentes (`git show 312191e:backend/agentes.py`) e a síntese com o assinar (`git show 22fc461:backend/sintese.py`). Os dois se perderam no merge do PR #5 e usavam o `gerar_json_async` antigo.
- Falta: `gerar_json_async`, transcrição, o frontend do produto (hoje é só a tela de teste do `/chat`), o cache em `data/cache/` e o áudio em `data/audio/`.

## Gabarito do leito 3 (só para testar; hipótese clínica, a Gabi valida com o mentor)

| Alerta esperado | Gravidade | Quem deve achar | Registros de origem |
|---|---|---|---|
| Insulina NPH mantida com o paciente em jejum para endoscopia | alta | farmácia + nutrição | PR-3, NU-2, EV-3 |
| Creatinina 1,0 → 1,9 em 48h com metformina e cetoprofeno mantidos | alta | clínico + farmácia (+ enfermagem) | EX-1, EX-2, EN-2, PR-3 |
| Desorientação noturna com clonazepam: risco de queda | média | enfermagem + farmácia | EN-1, PR-2 |

Leito 5 é o controle: o esperado é nenhum alerta, ou no máximo um de gravidade baixa.

## Demo (o que precisa funcionar no palco)

1. Abre o leito 3 e clica em "Revisão da equipe".
2. Os 4 cards terminam, cada um no seu tempo. Aparecem os alertas, e a nota em rascunho entra no topo do prontuário.
3. Clica no alerta da insulina: PR-3, NU-2 e EV-3 acendem, e a linha do tempo rola até eles.
4. Assina a nota.
5. Opcional (task E): dita a evolução, ela entra como EV-4, a revisão roda de novo e o alerta da insulina aparece como "Resolvido em EV-4".

## Cronograma (horário do relógio)

| Hora | O quê |
|---|---|
| 9:20–9:40 | Esqueleto no repo + contrato v1 congelado. Merge 1 |
| 9:40–12:00 | Bloco 1, em paralelo |
| 10:30 | Mentoria (Gabi valida os casos clínicos) |
| 10:45 | Merge 2: `llm.py` real, dados reais, endpoints reais |
| **12:00** | **Checkpoint: demo de ponta a ponta sem transcrição. Merge 3** |
| 12:00–14:30 | Bloco 2: transcrição (E), cache, fidelidade ao protótipo, robustez |
| 14:30 | Merge 4 |
| 14:50 | **Feature freeze.** A partir daqui, só correções |
| 14:50–15:40 | README final, teste em máquina limpa, ensaio, vídeo de backup |
| 15:40–16:00 | Submissão |

O almoço não está no cronograma. Quando souberem o horário, encaixem e puxem os blocos.

**Se o checkpoint das 12:00 falhar, cortes nesta ordem:** (1) a transcrição sai; (2) os alertas passam a mostrar os achados brutos de cada agente, sem juntar; (3) o filtro por tipo sai. A nota I-PASS fica sempre.

## Planejar antes de codar (SDD, opcional)

Para uma task não trivial, dá para planejar antes de implementar com as skills em `.agents/skills/`:

1. Escreva o pedido em `specs/<id>/tasks.txt`, com uma pasta por pessoa: `sdd-001` A, `sdd-002` B, `sdd-003` C, `sdd-004` D.
2. Rode `code-planner`. Ele gera `specs/<id>/tasks.md`; se tiver dúvida, sai com `status: blocked` e as perguntas em aberto.
3. Rode `code-implementer` e depois `code-reviewer`, que responde `APROVADO` ou `AJUSTES NECESSARIOS`.
4. `open-pull-request` só roda quando alguém pedir.

`hackia-architecture` responde onde criar arquivos e quem é dono de quê. Este arquivo vale mais que as skills e que `docs/01-04`: se algo divergir, siga este arquivo e corrija o resto.

## Git

- Uma branch por pessoa: `a-prontuario`, `b-agentes`, `c-sintese`, `d-docs`.
- `git pull origin main` na sua branch antes de cada merge.
- Merge na `main` só nos horários combinados. Depois das 14:50, só o A faz merge.
- Commits pequenos e frequentes, com mensagem curta em português.
