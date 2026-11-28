from typing import Literal

from pydantic import BaseModel

TipoRegistro = Literal["evolucao", "enfermagem", "prescricao", "exame", "nutricao", "passagem"]
NomeAgente = Literal["clinico", "enfermagem", "farmacia", "nutricao"]
Gravidade = Literal["alta", "media", "baixa"]


class Fonte(BaseModel):
    registro_id: str
    trecho: str


class AcaoIPASS(BaseModel):
    texto: str
    alerta_id: str


class NotaIPASS(BaseModel):
    gravidade_geral: Literal["estavel", "atencao", "instavel"]
    resumo: str
    acoes: list[AcaoIPASS]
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


class Achado(BaseModel):
    id: str
    agente: NomeAgente
    titulo: str
    gravidade: Gravidade
    explicacao: str
    acao_sugerida: str
    fontes: list[Fonte]


class Alerta(BaseModel):
    id: str
    titulo: str
    gravidade: Gravidade
    agentes: list[NomeAgente]
    achado_ids: list[str]
    fontes: list[Fonte]
    status: Literal["ativo", "resolvido"] = "ativo"
    resolvido_em: str | None = None


class RespostaAgente(BaseModel):
    agente: NomeAgente
    achados: list[Achado]
    descartados: int = 0


class PedidoSintese(BaseModel):
    achados: list[Achado]
    alertas_anteriores: list[Alerta] = []


class RespostaSintese(BaseModel):
    alertas: list[Alerta]
    nota: NotaIPASS
    registro_nota: Registro


class Transcricao(BaseModel):
    texto: str


class Prontuario(BaseModel):
    paciente: Paciente
    registros: list[Registro]
