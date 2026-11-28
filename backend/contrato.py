# dono: A
from typing import Literal

from pydantic import BaseModel

TipoRegistro = Literal["evolucao", "enfermagem", "prescricao", "exame", "nutricao", "passagem"]
NomeAgente = Literal["clinico", "enfermagem", "farmacia", "nutricao"]
Gravidade = Literal["alta", "media", "baixa"]


class Registro(BaseModel):
    id: str
    tipo: TipoRegistro
    dia: int
    hora: str
    autor: str
    texto: str
    status: Literal["rascunho", "assinado"] | None = None


class NovoRegistro(BaseModel):
    tipo: TipoRegistro
    dia: int
    hora: str
    autor: str
    texto: str
    status: Literal["rascunho", "assinado"] | None = None


class Paciente(BaseModel):
    id: str
    leito: int
    nome: str
    idade: int
    motivo_internacao: str


class Prontuario(BaseModel):
    paciente: Paciente
    registros: list[Registro]


class Fonte(BaseModel):
    registro_id: str
    trecho: str


class Achado(BaseModel):
    agente: NomeAgente
    titulo: str
    gravidade: Gravidade
    explicacao: str
    acao_sugerida: str
    fontes: list[Fonte]


class RespostaAgente(BaseModel):
    agente: NomeAgente
    achados: list[Achado]


class Alerta(BaseModel):
    id: str
    titulo: str
    gravidade: Gravidade
    agentes: list[str]
    achado_ids: list[str]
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


class PedidoSintese(BaseModel):
    achados: list[Achado]


class RespostaSintese(BaseModel):
    alertas: list[Alerta]
    nota: NotaIPASS


class Transcricao(BaseModel):
    texto: str
