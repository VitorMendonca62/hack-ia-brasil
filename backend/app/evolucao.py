import logging
import re
from datetime import datetime

from pydantic import BaseModel

from app import llm
from app.contrato import Fonte, Paciente, Registro
from app.enfermeiros import enfermeiro
from app.prompts import carregar_prompt
from app.prontuario import adicionar_registro, fontes_validas, paciente, registros

log = logging.getLogger(__name__)

SISTEMAS = [
    ("neurologico", "Neurológico"),
    ("respiratorio", "Respiratório"),
    ("circulatorio", "Circulatório"),
    ("nutricional_digestivo", "Nutricional e digestivo"),
    ("locomotor_pele", "Locomotor e pele"),
    ("geniturinario_eliminacoes", "Geniturinário e eliminações"),
    ("dispositivos", "Dispositivos"),
    ("cuidados_prestados", "Cuidados prestados"),
    ("intercorrencias", "Intercorrências"),
    ("problemas_24h", "Problemas para as próximas 24h"),
]
GENERICOS = [
    r"normotens\w*",
    r"normoc[aá]rdic\w*",
    r"sinais vitais est[aá]veis",
    r"ssvv est[aá]veis",
]
DE_VALOR = ["bem", "mal", "muito", "pouco"]
AUDIO = "AUDIO-DITADO"


class FonteModelo(BaseModel):
    registro_id: str
    trecho: str


class SecaoModelo(BaseModel):
    texto: str
    fontes: list[FonteModelo]


class EvolucaoModelo(BaseModel):
    neurologico: SecaoModelo
    respiratorio: SecaoModelo
    circulatorio: SecaoModelo
    nutricional_digestivo: SecaoModelo
    locomotor_pele: SecaoModelo
    geniturinario_eliminacoes: SecaoModelo
    dispositivos: SecaoModelo
    cuidados_prestados: SecaoModelo
    intercorrencias: SecaoModelo
    problemas_24h: SecaoModelo


def contexto(p: Paciente) -> list[Registro]:
    return [r for r in registros(p.id) if r.tipo != "passagem" and r.dia >= p.dia_internacao - 1]


def montar_prompt(p: Paciente, ditado: str) -> str:
    linhas = [
        f"[{r.id} | {r.tipo} | Dia {r.dia} {r.hora} | {r.autor}] {r.texto}" for r in contexto(p)
    ]
    return "\n\n".join(
        [
            carregar_prompt("evolucao"),
            "## Critérios de enfermagem\n\n" + carregar_prompt("enfermagem"),
            f"## Paciente\n\nLeito {p.leito}, {p.nome}, {p.idade} anos. "
            f"Internado por: {p.motivo_internacao} Hoje é o dia {p.dia_internacao} de internação.",
            "## Registros de ontem e de hoje\n\n" + "\n".join(linhas),
            "## Ditado do enfermeiro (DITADO)\n\n" + ditado,
        ]
    )


def secao_valida(paciente_id: str, secao: dict, ditado: str) -> str:
    texto = secao["texto"].strip()
    if not texto:
        return ""
    fontes = []
    for f in secao["fontes"]:
        registro_id = f["registro_id"].strip()
        if registro_id.lower().startswith(("ditado", "audio")):
            registro_id = AUDIO
        fontes.append(Fonte(registro_id=registro_id, trecho=f["trecho"]))
    return texto if fontes_validas(paciente_id, fontes, ditado) else ""


def faltas(secoes: dict[str, str], texto: str) -> list[str]:
    rotulos = dict(SISTEMAS)
    lista = [
        f"Sem registro do {rotulos[campo].lower()}"
        for campo, _ in SISTEMAS[:6]
        if not secoes[campo]
    ]
    vitais = secoes["circulatorio"] + secoes["respiratorio"]
    if vitais and not re.search(r"\d", vitais):
        lista.append("Sinais vitais sem valor (o Cofen pede valores exatos)")
    gerado = texto.split("\n\nDitado:")[0].lower()
    for padrao in GENERICOS:
        achado = re.search(padrao, gerado)
        if achado:
            lista.append(f"Troque '{achado.group()}' pelo valor medido")
    for termo in DE_VALOR:
        if re.search(rf"\b{termo}\b", gerado):
            lista.append(f"Evite '{termo}': descreva o que foi observado")
    if not secoes["dispositivos"]:
        lista.append("Sem registro de dispositivos (ou 'sem dispositivos')")
    return list(dict.fromkeys(lista))


async def rascunhar(
    paciente_id: str, enfermeiro_id: str, ditado: str
) -> tuple[Registro, list[str]]:
    p = paciente(paciente_id)
    autor = enfermeiro(enfermeiro_id).nome
    if not ditado.strip():
        raise ValueError("Não há ditado para a evolução")
    bruto = await llm.gerar_json_async(montar_prompt(p, ditado), EvolucaoModelo)
    secoes = {campo: secao_valida(paciente_id, bruto[campo], ditado) for campo, _ in SISTEMAS}
    linhas = [f"{rotulo}: {secoes[campo]}" for campo, rotulo in SISTEMAS if secoes[campo]]
    texto = f"Dia {p.dia_internacao} de internação.\n" + "\n".join(linhas) + f"\n\nDitado: {ditado}"
    registro = adicionar_registro(
        paciente_id,
        {
            "tipo": "enfermagem",
            "dia": p.dia_internacao,
            "hora": datetime.now().strftime("%H:%M"),
            "autor": autor,
            "texto": texto,
            "status": "rascunho",
        },
    )
    lista = faltas(secoes, texto)
    descartadas = sum(
        1 for campo, _ in SISTEMAS if bruto[campo]["texto"].strip() and not secoes[campo]
    )
    log.info(
        "evolucao %s: %d seções, %d descartadas, %d faltas",
        paciente_id,
        len(linhas),
        descartadas,
        len(lista),
    )
    return registro, lista
