# Tasks de D (Gabi): escopo, design, validação, negócio e pitch

Leia `AGENTS.md` antes. Você é dona do escopo (decide os cortes), do protótipo, da validação clínica, de tudo que está em `docs/` e da submissão. Também cuida do relógio: avisa os merges e conduz o checkpoint.

Arquivos seus: `docs/*` e `data/audio/*`.

Branch: `d-docs`.

**Regra para tudo que você escrever:** cada decisão aponta para uma fonte nomeada (mentor, artigo, guia do evento), e o que é hipótese fica marcado separado do que está confirmado.

---

## D1. Congelar o contrato (9:20–9:40)

- Fazer o commit do esqueleto + `AGENTS.md` + `CLAUDE.md` + `docs/tasks/`, para todo mundo dar pull.
- Ler o contrato v1 com o time e confirmar os ajustes (o A aplica no `contrato.py`).
- A partir daqui, qualquer mudança no contrato passa por você e pelo A.

## D2. Protótipo navegável (9:40–10:20)

- Rodar o prompt do Claude Design (o da versão navegável, com o modo handoff).
- Até 10:20 (no máximo 10:30), mandar no grupo o link do protótipo e os tokens CSS para o A.
- Se o protótipo atrasar, ninguém fica esperando: o A segue sem estilo e aplica os tokens depois.

## D3. Validação na mentoria (10:30)

Levar 3 perguntas para o mentor da Medway e registrar em `docs/validacao.md`, com o nome do mentor e cada resposta marcada como confirmado ou hipótese:
1. Os 3 casos (insulina com jejum, creatinina subindo com metformina e cetoprofeno, clonazepam com desorientação) acontecem na enfermaria? O texto do prontuário está plausível?
2. Quem faz a passagem de plantão, quanto tempo leva, e o que costuma se perder?
3. Você assinaria um rascunho em que cada ponto cita o trecho do prontuário de onde saiu? O que faria você desconfiar?

Se o mentor mudar algum caso, avise o A (dados) e o B (gabarito) antes das 11:00.

## D4. Submissão e negócio (11:00–12:00)

Preencher `docs/submissao.md`:
- **Problema:** na troca de plantão da enfermaria, quem assume recebe o prontuário picado por disciplina e por dia, e os riscos que só aparecem cruzando prescrição, enfermagem, nutrição e exames passam despercebidos.
- **Quem sente:** o médico plantonista de enfermaria clínica (hipótese até a mentoria).
- **Como resolve hoje e por que não basta:** passagem verbal ou no papel, às vezes com I-PASS ou SBAR; depende da memória de quem sai e ninguém cruza as visões das disciplinas.
- **Demo, o que não fazemos, como a IA entra e quem faz o quê:** de `AGENTS.md`.
- **APIs e modelos usados:** OpenAI (SDK `openai`), Claude Design e as ferramentas de IA que cada um usou para codar. Pergunte a cada pessoa.
- **Números para o pitch:** I-PASS (NEJM, 2014): erros médicos −23% e eventos adversos evitáveis −30%. Joint Commission: falhas de comunicação em cerca de 2/3 dos eventos adversos graves (fonte secundária: citar como "segundo a Joint Commission").
- **Diferencial:** a IA Auditora da Telepatía revisa uma nota por vez; nós cruzamos várias disciplinas e vários dias do mesmo prontuário, e cada alerta mostra a fonte.
- **Negócio:** quem paga é o hospital, via integração com os sistemas de prontuário. A internação ainda não é produto da Telepatía, o que para ela é uma oportunidade de expansão.

## D5. Conduzir o checkpoint (12:00)

- Cronometrar a demo de ponta a ponta.
- Se falhar, aplicar os cortes na ordem de `AGENTS.md`. Você decide.

## D6. Pitch e áudio (12:00–14:30)

- Até 12:30: gravar e entregar ao C o áudio de exemplo em mp3, com o texto exato: "Suspendo a insulina NPH na manhã da EDA. Glicemia capilar de 4/4h." Salvar em `data/audio/exemplo.mp3`.
- `docs/pitch.md`: o roteiro de 3 minutos (dor → demo → diferencial → números → negócio) e o roteiro da demo de 60s e de 90s (o de 90s inclui a transcrição).
- Confirmar com a organização se a demo é de 60s ou de 90s.

## D7. Ensaio e backup (14:50–15:40)

- 3 ensaios cronometrados com quem vai operar a tela.
- Gravar o vídeo de backup da demo rodando de verdade.
- Ler o README como se fosse jurado e reportar ao A o que não estiver claro.

## D8. Submissão (15:40–16:00)

Enviar o link do repo e o documento, com as APIs e os modelos declarados. Conferir que o último commit da `main` roda.
