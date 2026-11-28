# Hack IA Brasil - Saúde

Quatro agentes de IA (clínico, enfermagem, farmácia e nutrição) leem o prontuário de um paciente internado. Um sintetizador junta os achados em alertas e escreve um rascunho da nota de passagem de plantão no formato I-PASS. Cada achado cita o trecho literal do registro de onde saiu.

## Como rodar

Precisa de Python 3.11+ e Node 20+. Use dois terminais, ambos abertos na raiz do repositório.

### Terminal 1: backend (http://localhost:8000)

Linux/Mac:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
cp .env.example .env
cd backend
uvicorn main:app --reload
```

Windows (PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
copy .env.example .env
cd backend
uvicorn main:app --reload
```

A documentação interativa fica em http://localhost:8000/docs.

### Terminal 2: frontend (http://localhost:5173)

Os comandos são os mesmos no Linux, no Mac e no Windows:

```bash
cd frontend
npm install
npm run dev
```

## Variáveis de ambiente

Ficam no arquivo `.env`, na raiz do repositório. Use o `.env.example` como modelo.

| Variável | Para que serve |
|---|---|
| `GEMINI_API_KEY` | chave da API do Gemini (https://aistudio.google.com/apikey) |
| `GEMINI_MODEL` | nome do modelo Gemini usado pelos agentes |

## APIs e modelos usados

- Google Gemini, chamado pelo SDK `google-genai` (em `backend/llm.py`).

## Estrutura

```
backend/
  main.py           A  app, CORS e routers
  contrato.py       A  modelos Pydantic do contrato
  prontuario.py     A  pacientes, registros e trecho_existe
  llm.py            B  chamada ao Gemini
  agentes.py        B  agentes por especialidade
  prompts/          B  um prompt por agente
  sintese.py        C  alertas e nota I-PASS
  transcricao.py    C  áudio para texto
data/
  pacientes/        A  prontuários de exemplo
  mocks/            B  achados de exemplo
  cache/
  audio/
frontend/src/
  api.js            A  uma função por endpoint
  App.jsx           A  layout
  Prontuario.jsx    A  registros por dia
  estilos.css       A
  PainelEquipe.jsx  B
  Alerta.jsx        B
  NotaPassagem.jsx  C
  Ditar.jsx         C
docs/                  submissão e pitch
```

## Endpoints

| Método | Rota | Resposta |
|---|---|---|
| GET | `/pacientes` | lista de pacientes |
| GET | `/pacientes/{id}/prontuario` | `{paciente, registros}` |
| POST | `/pacientes/{id}/registros` | registro criado (fica só em memória) |
| POST | `/pacientes/{id}/agentes/{agente}` | `{agente, achados}` |
| POST | `/pacientes/{id}/sintese` | `{alertas, nota}` |
| POST | `/transcricao` | `{texto}` (upload no campo `audio`) |
