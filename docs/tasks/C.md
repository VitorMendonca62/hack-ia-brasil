# Tasks de C: sintetizador, nota de passagem e transcrição

Leia `AGENTS.md` antes. Você é dono da síntese (achados → alertas + nota I-PASS), da nota dentro do prontuário e, depois do checkpoint, da transcrição (task E).

Arquivos seus: `backend/sintese.py`, `transcricao.py`, `data/cache/*_sintese.json`, `frontend/src/NotaPassagem.jsx`, `Ditar.jsx` e os `.css` desses componentes.

Branch: `c-sintese`.

Dependências: as funções de `prontuario.py` (A, por volta das 10:15) e o `gerar_json_async` do `llm.py` (B, por volta das 10:15). Até lá, trabalhe com `data/mocks/achados.json` e com uma resposta fixa no lugar do modelo.

---

## C1. Síntese no backend (9:40–10:45)

**Endpoint** `POST /pacientes/{id}/sintese`, com body `{achados, alertas_anteriores?}`:

1. **Agrupar (modelo):** o modelo recebe os achados (com id, agente, título e explicação) e devolve grupos: `[{titulo, gravidade, achado_ids}]`. Cada achado entra em no máximo um grupo. Achados que tratam do mesmo problema, vindos de agentes diferentes, viram um grupo só.
2. **Montar os alertas (código):** para cada grupo, `agentes` e `fontes` são a união dos achados do grupo, calculada em código. O modelo nunca escreve fontes aqui. Descarte `achado_ids` que não existem. Gere `AL-1`, `AL-2`... ordenados por gravidade.
3. **Nota I-PASS (modelo):** recebe o resumo do paciente, os registros e os alertas, e devolve `{gravidade_geral, resumo, acoes: [{texto, alerta_id}], contingencias}`.
   - Cada ação aponta para um alerta existente. Descarte as que não apontarem.
   - Nenhuma ação pode trazer um problema que não está nos alertas.
   - `sintese_receptor` é sempre `""`, definido no código.
4. **Resolvidos (só se vier `alertas_anteriores`, faz parte da task E):** o modelo recebe os alertas anteriores e as evoluções novas e diz quais foram resolvidos, e por qual registro. Esses voltam com `status: "resolvido"` e `resolvido_em`. Se isso não ficar estável até as 14:00, deixe de lado: o alerta simplesmente some.
5. **Gravar no prontuário:** remove o rascunho anterior (`remover_registro`), se houver, e cria um registro `tipo: "passagem"`, `status: "rascunho"`, `autor: "Equipe de IA"`, `texto: resumo`, `nota: <NotaIPASS>`, no dia de internação atual. Notas assinadas nunca são removidas.
6. Devolve `{alertas, nota, registro_nota}`.

**Endpoint** `POST /pacientes/{id}/registros/{registro_id}/assinar`: muda o status para `"assinado"` e o autor para "Assinado por Dr. Ricardo Lima" com a hora atual. Só vale para registros do tipo `passagem`.

**Definições do I-PASS para o prompt:** Illness severity (gravidade geral), Patient summary (resumo), Action list (ações), Situation awareness and contingency (contingências: "se acontecer X, faça Y"), Synthesis by receiver (preenchido por quem recebe, nunca pela IA).

**Pronto quando:** com os achados reais do B no leito 3, saem 3 alertas, um deles com farmácia e nutrição juntas, e a nota aparece no `GET /prontuario` com a ação "Rever a NPH..." apontando para o alerta certo.

## C2. Nota de passagem no front (10:45–11:30)

- `NotaPassagem`: renderiza a `nota` do registro com as seções do I-PASS, o selo "Rascunho da equipe de IA, aguardando assinatura" e o botão "Assinar".
- Depois de assinar, o selo vira "Assinado por Dr. Ricardo Lima, HH:MM" e o botão some.
- Clicar numa ação chama `onSelecionarAlerta(alerta_id)`.
- O campo "Síntese de quem recebe" é editável, mas só no estado local (não salva).

**Pronto quando:** a nota aparece no topo do prontuário do leito 3, igual ao protótipo, e assinar persiste depois de recarregar a página.

## C3. Integração para o checkpoint (11:30–12:00)

Rodar o fluxo da demo com A e B. Merge 3 às 12:00.

## C4. Transcrição, a task E (12:00–14:00, com corte às 14:00)

1. **Teste primeiro:** confira se o Gemini aceita o áudio gravado pelo navegador (`audio/webm`). Não temos certeza de que aceita. Se não aceitar, o caminho principal da demo passa a ser o áudio de exemplo.
2. `transcricao.py`: `POST /transcricao` recebe o arquivo, manda para o Gemini com o pedido "transcreva literalmente, em português" e devolve `{texto}`. `POST /transcricao/exemplo` faz o mesmo com o arquivo de `data/audio/` (a Gabi grava e entrega até 12:30, num formato que o Gemini aceite, como mp3).
3. `Ditar`: o painel de gravação (MediaRecorder) com o tempo correndo e "Parar e enviar", mais o botão "Usar áudio de exemplo". Mostra "Transcrevendo…", cria o registro com `POST /registros` (`tipo: "evolucao"`, dia de internação atual, `autor: "Dr. Ricardo Lima (ditado)"`) e chama `onNovoRegistro`. O App, então, busca o prontuário de novo e roda a revisão.
4. Fazer o "Resolvido em EV-4" funcionar (passo 4 da C1).

**Pronto quando:** com o áudio de exemplo, entra a EV-4 "Suspendo a insulina NPH na manhã da EDA. Glicemia capilar de 4/4h.", a revisão roda de novo e o alerta da insulina volta como resolvido (ou some, se o passo 4 tiver sido cortado).

**Corte:** se às 14:00 não estiver estável, o botão sai da tela e a transcrição vai para o pitch como próximo passo. Nada de fingir na demo.

## C5. Cache e robustez (14:00–14:50)

- Salve a resposta da síntese em `data/cache/{paciente}_sintese.json` e, com `DEMO_CACHE=1`, leia do cache.
- Commitar o cache do leito 3 e do leito 5, de uma rodada real.
