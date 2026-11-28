# 03 — Modelos de Domínio

> Espelha o `backend/contrato.py`, que é a fonte de verdade. Mudou algum modelo? Siga o §6 do `AGENTS.md`.

## 1. Tipos enumerados
```python
TipoRegistro = Literal["evolucao", "enfermagem", "prescricao", "exame", "nutricao", "passagem"]
NomeAgente   = Literal["clinico", "enfermagem", "farmacia", "nutricao"]
Gravidade    = Literal["alta", "media", "baixa"]
```

## 2. Prontuário
```python
class Paciente(BaseModel):
    id: str                 # "leito3"
    leito: int
    nome: str               # fictício
    idade: int
    motivo_internacao: str

class Registro(BaseModel):
    id: str                 # "leito3-r2" — único; é o que as fontes citam
    tipo: TipoRegistro
    dia: int                # dia de internação (1, 2, ...)
    hora: str               # "09:00"
    autor: str
    texto: str              # onde o trecho é procurado
    status: Literal["rascunho", "assinado"] | None = None

class NovoRegistro(BaseModel):   # corpo de POST /pacientes/{id}/registros
    tipo, dia, hora, autor, texto, status  # (sem id; gerado como f"{paciente_id}-r{n}")

class Prontuario(BaseModel):
    paciente: Paciente
    registros: list[Registro]
```

## 3. Agentes
```python
class Fonte(BaseModel):
    registro_id: str
    trecho: str             # cópia de um pedaço de Registro.texto

class Achado(BaseModel):
    agente: NomeAgente
    titulo: str
    gravidade: Gravidade
    explicacao: str
    acao_sugerida: str
    fontes: list[Fonte]     # obrigatório; vazio = descartado (docs/02 §1)

class RespostaAgente(BaseModel):
    agente: NomeAgente
    achados: list[Achado]
```

## 4. Síntese
```python
class Alerta(BaseModel):
    id: str                 # "a1"
    titulo: str
    gravidade: Gravidade
    agentes: list[str]      # 2+ = cruzamento entre disciplinas
    achado_ids: list[str]   # ex.: "clinico-0" = 1º achado do agente clínico
    fontes: list[Fonte]

class Acao(BaseModel):
    texto: str
    alerta_id: str

class NotaIPASS(BaseModel):
    gravidade_geral: str
    resumo: str
    acoes: list[Acao]
    contingencias: str
    sintese_receptor: str = ""

class PedidoSintese(BaseModel):    # corpo de POST /pacientes/{id}/sintese
    achados: list[Achado]

class RespostaSintese(BaseModel):
    alertas: list[Alerta]
    nota: NotaIPASS
```

## 5. Transcrição
```python
class Transcricao(BaseModel):
    texto: str
```

## 6. Observações
- `achado_ids` segue o formato `"<agente>-<índice>"`, que é a posição do achado na lista do agente. Quem gera e quem consome (B e C) precisam manter esse formato.
- `NotaIPASS.gravidade_geral` é `str` livre (o mock usa `"observacao"`). Restringir com `Literal` seria uma mudança de contrato.
