from typing import Literal

from pydantic import BaseModel

TipoRegistro = Literal["evolucao", "enfermagem", "prescricao", "exame", "nutricao", "passagem"]


class Fonte(BaseModel):
    registro_id: str
    trecho: str


class Ponto(BaseModel):
    texto: str
    fontes: list[Fonte]


class NotaIPASS(BaseModel):
    gravidade_geral: Literal["estavel", "atencao", "instavel"]
    resumo: str
    pontos: list[Ponto]
    acoes: list[Ponto]
    contingencias: str
    sintese_receptor: str = ""


class Paciente(BaseModel):
    id: str
    leito: int
    nome: str
    idade: int
    motivo_internacao: str
    dia_internacao: int


class NovoRegistro(BaseModel):
    tipo: TipoRegistro
    dia: int
    hora: str
    autor: str
    texto: str
    status: Literal["rascunho", "assinado"] | None = None
    nota: NotaIPASS | None = None


class Registro(NovoRegistro):
    id: str


class Prontuario(BaseModel):
    paciente: Paciente
    registros: list[Registro]


class Enfermeiro(BaseModel):
    id: str
    nome: str
    turno: Literal["dia", "noite"]
    leitos: list[str]


class PassagemPaciente(BaseModel):
    paciente_id: str
    registro_id: str
    mencionado_no_audio: bool


class Passagem(BaseModel):
    id: str
    de: str
    para: str
    criada_em: str
    transcricao: str
    pacientes: list[PassagemPaciente]
    status: Literal["rascunho", "entregue", "ciente"] = "rascunho"
    ciente_em: str | None = None


class AcaoVoz(BaseModel):
    tool: str
    argumentos: dict
    resultado: str


class RespostaVoz(BaseModel):
    transcricao: str
    resposta: str
    acoes: list[AcaoVoz]
    fontes: list[Fonte]
    registros: list[Registro]
    passagem: Passagem | None = None


class PedidoVozTexto(BaseModel):
    texto: str
    enfermeiro_id: str
    paciente_id: str | None = None
    modo: Literal["passagem"] | None = None


class PedidoCiente(BaseModel):
    sintese_receptor: str = ""


class PedidoAssinar(BaseModel):
    enfermeiro_id: str
