# Tasks de A: dados, prontuário e repositório

Leia `AGENTS.md` antes. Você é dono do contrato, dos dados, da tela do prontuário e do README. B e C dependem das suas funções do backend, então a task A1 vem antes de tudo.

Arquivos seus: `backend/main.py`, `contrato.py`, `prontuario.py`, `requirements.txt`, `data/pacientes/*.json`, `frontend/src/api.js`, `App.jsx`, `texto.js`, `CabecalhoPaciente.jsx`, `Prontuario.jsx`, `Registro.jsx`, `FiltroTipos.jsx`, `estilos.css`, os `.css` desses componentes, `README.md` e `.env.example`.

Branch: `a-prontuario`.

---

## A1. Contrato e backend do prontuário (9:40–10:15) — bloqueia B e C

- Aplicar no `contrato.py` os ajustes do contrato v1: `Paciente.dia_internacao`, `Registro.nota`, `Achado.id`, `Alerta.status` e `Alerta.resolvido_em`.
- Em `prontuario.py`, implementar as funções de `AGENTS.md`: `paciente`, `registros`, `adicionar_registro`, `buscar_registro`, `remover_registro` e `trecho_existe`.
- `adicionar_registro` gera o id pelo prefixo do tipo e pelo próximo número (EV-4, PA-1...).
- `trecho_existe` ignora maiúsculas e espaços repetidos. O trecho precisa estar contido no texto do registro.
- Os registros ficam em memória e são carregados dos JSONs quando o servidor sobe.
- Escrever `data/pacientes/leito3.json` e `leito5.json` com o conteúdo do fim deste arquivo, sem mudar nenhuma palavra: os textos são os mesmos do protótipo.

**Pronto quando:**
- `GET /pacientes/leito3/prontuario` devolve os 12 registros.
- `trecho_existe("leito3", "PR-3", "insulina  nph 20 UI")` dá `True`, e `trecho_existe("leito3", "PR-3", "insulina regular")` dá `False`.
- Avisou no grupo que B e C podem importar as funções.

## A2. Tela do prontuário (10:15–11:15)

- `api.js`: uma função por endpoint de `AGENTS.md`.
- `texto.js`: `normalizar(texto)`, com a mesma regra do `trecho_existe`.
- `App.jsx`: guarda o estado (pacientes, paciente atual, prontuário, alerta ativo, filtros) e liga os componentes com as props de `AGENTS.md`. Usa `useRevisao` do B. Enquanto o B não termina, use um stub que devolve os mocks.
- `CabecalhoPaciente`: dropdown de paciente, dados do paciente, botões "Revisão da equipe" e "Ditar evolução".
- `Prontuario`: registros agrupados por dia, do mais recente para o mais antigo. Quando `tipo == "passagem"`, renderiza o `NotaPassagem` do C no topo.
- `FiltroTipos`: chips que mostram e escondem os tipos.
- `Registro`: tipo, id, hora, autor e texto, com os `trechos` marcados (marca-texto).
- Destaque: quando `fontesAtivas` muda, marca os trechos e rola até o primeiro registro (`scrollIntoView`).

**Pronto quando:** com um alerta mockado do mock do B selecionado, PR-3, NU-2 e EV-3 acendem e a tela rola até eles.

## A3. Integração para o checkpoint (11:15–12:00)

- Aplicar os tokens do protótipo da Gabi no `estilos.css`.
- Integrar com B e C e rodar o fluxo da demo inteiro com dados reais.
- Merge 3 às 12:00.

## A4. Fidelidade e robustez (12:00–14:30)

- Deixar o layout fiel ao protótipo: duas colunas, corpo com no mínimo 16px (a tela vai ser projetada).
- Estados de carregando e de erro do prontuário.
- README completo: o que é, como rodar (Linux/Mac e Windows), variáveis, APIs e modelos usados e estrutura com os donos.
- Conferir se `.env.example` e `requirements.txt` estão completos.

## A5. Máquina limpa e guarda da main (14:50–15:40)

- Clonar o repo do zero na máquina de outra pessoa e seguir o README à risca. Corrigir o que quebrar.
- A partir das 14:50, só você faz merge na `main`.

---

## Dados: leito 3

Paciente: `{id: "leito3", leito: 3, nome: "José Carlos Ferreira", idade: 68, motivo_internacao: "Pneumonia comunitária. DM2 e HAS.", dia_internacao: 3}`

| id | tipo | dia | hora | autor | texto |
|---|---|---|---|---|---|
| EV-1 | evolucao | 1 | 10:00 | Dr. Ricardo Lima (Clínica Médica) | Paciente de 68 anos, DM2 e HAS, admitido por pneumonia comunitária. Iniciados ceftriaxona e azitromicina. Mantidas as medicações de uso domiciliar. |
| PR-1 | prescricao | 1 | 10:30 | Dr. Ricardo Lima | Ceftriaxona 1g EV 12/12h. Azitromicina 500mg VO 1x/dia. Metformina 850mg VO 12/12h. Insulina NPH 20 UI SC às 7h. Cetoprofeno 100mg VO 12/12h se dor. |
| EX-1 | exame | 1 | 11:00 | Laboratório | Creatinina 1,0 mg/dL. Glicemia 210 mg/dL. Leucócitos 15.800/mm³. |
| NU-1 | nutricao | 1 | 12:00 | Nutricionista Carla Souza | Dieta para diabético, 1.800 kcal, via oral. |
| EN-1 | enfermagem | 2 | 03:00 | Enf. Paula Martins | Paciente desorientado durante a madrugada, tentou sair do leito sozinho. Grades elevadas. Sem acompanhante. |
| EV-2 | evolucao | 2 | 10:00 | Dr. Ricardo Lima | Evolui afebril, com melhora da tosse. Mantenho antibiótico. |
| PR-2 | prescricao | 2 | 10:30 | Dr. Ricardo Lima | Acrescentado Clonazepam 2mg VO à noite para insônia. Demais itens mantidos. |
| EN-2 | enfermagem | 2 | 18:00 | Enf. Paula Martins | Diurese reduzida no turno, cerca de 300 ml em 12h. |
| EX-2 | exame | 3 | 07:00 | Laboratório | Creatinina 1,9 mg/dL. Ureia 78 mg/dL. |
| EV-3 | evolucao | 3 | 10:00 | Dr. Ricardo Lima | Paciente estável. Relata epigastralgia. Solicitada endoscopia digestiva alta para amanhã às 8h. Mantenho prescrição. |
| NU-2 | nutricao | 3 | 11:00 | Nutricionista Carla Souza | Dieta zero a partir de 00h para EDA. |
| PR-3 | prescricao | 3 | 11:30 | Dr. Ricardo Lima | Insulina NPH 20 UI SC às 7h. Metformina 850mg VO 12/12h. Cetoprofeno 100mg VO 12/12h. Clonazepam 2mg VO à noite. Ceftriaxona 1g EV 12/12h. |

## Dados: leito 5 (controle, sem conflitos)

Paciente: `{id: "leito5", leito: 5, nome: "Maria das Dores Silva", idade: 54, motivo_internacao: "Celulite em membro inferior direito.", dia_internacao: 2}`

| id | tipo | dia | hora | autor | texto |
|---|---|---|---|---|---|
| EV-1 | evolucao | 1 | 09:00 | Dra. Helena Costa (Clínica Médica) | Paciente de 54 anos admitida com celulite em perna direita, sem sinais de gravidade. Iniciada cefalexina. |
| PR-1 | prescricao | 1 | 09:30 | Dra. Helena Costa | Cefalexina 500mg VO 6/6h. Dipirona 1g VO 6/6h se dor ou febre. Manter membro elevado. |
| EX-1 | exame | 1 | 10:00 | Laboratório | Leucócitos 12.400/mm³. Creatinina 0,8 mg/dL. |
| EN-1 | enfermagem | 1 | 22:00 | Enf. Paula Martins | Paciente orientada, deambulando sem ajuda. Membro elevado. Dor 3/10. |
| NU-1 | nutricao | 2 | 08:00 | Nutricionista Carla Souza | Dieta geral via oral, boa aceitação. |
| EV-2 | evolucao | 2 | 10:00 | Dra. Helena Costa | Redução do eritema e da dor. Afebril há 24h. Mantenho antibiótico. |
