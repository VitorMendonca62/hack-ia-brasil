import logging
import re
from datetime import datetime

from pydantic import BaseModel

from app import llm
from app.contrato import Fonte, Paciente, Registro
from app.enfermeiros import enfermeiro
from app.prompts import carregar_prompt
from app.prontuario import (
    adicionar_registro,
    buscar_registro,
    fontes_validas,
    normalizar,
    paciente,
    registros,
)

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
TEMPERATURA = r"((?:3\d|4[0-4])(?:[.,]\d)?)(?!\d)"
VITAIS = [
    (r"\bpa\b|press[aã]o( arterial)?", r"(\d+)\s*(?:x|/|por)\s*(\d+)", "Pressão arterial"),
    (r"\bfc\b|frequ[eê]ncia card[ií]aca", r"(\d+)", "Frequência cardíaca"),
    (r"\bfr\b|frequ[eê]ncia respirat[oó]ria", r"(\d+)", "Frequência respiratória"),
    (r"\b(spo2|sato2|satur\w*)", r"(\d+)", "Saturação"),
    (r"\b(temperatura|tax|afebril|febril|febre)\b", TEMPERATURA, "Temperatura"),
]
NUMERO = re.compile(r"(?<![a-z0-9])\d+(?:[.,]\d+)?")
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
    return [
        r
        for r in registros(p.id)
        if r.tipo != "passagem" and p.dia_internacao - 1 <= r.dia <= p.dia_internacao
    ]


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


def numeros(texto: str) -> set[str]:
    return {n.replace(",", ".") for n in NUMERO.findall(normalizar(texto))}


def medidas(texto: str) -> set[tuple[str, str]]:
    texto = normalizar(texto)
    achados = set()
    for termo, valor, nome in VITAIS:
        for termo_achado in re.finditer(termo, texto):
            resto = texto[termo_achado.end() :]
            valor_achado = re.match(rf"[^\d.,;\n]{{0,12}}?{valor}", resto)
            if valor_achado:
                achados.add((nome, "/".join(valor_achado.groups()).replace(",", ".")))
    return achados


def secao_valida(p: Paciente, secao: dict, ditado: str) -> str:
    texto = secao["texto"].strip()
    if not texto:
        return ""
    janela = {r.id for r in contexto(p)}
    fontes = []
    for f in secao["fontes"]:
        registro_id = f["registro_id"].strip()
        if registro_id.lower().startswith(("ditado", "audio")):
            registro_id = AUDIO
        if registro_id == AUDIO or registro_id in janela:
            fontes.append(Fonte(registro_id=registro_id, trecho=f["trecho"]))
    validas = fontes_validas(p.id, fontes, ditado)
    origem = " ".join(
        ditado if f.registro_id == AUDIO else buscar_registro(p.id, f.registro_id).texto
        for f in validas
    )
    if not validas or not numeros(texto) <= numeros(origem):
        return ""
    if not medidas(texto) <= medidas(origem):
        return ""
    return texto


def vitais_sem_valor(texto: str) -> list[str]:
    medidos = {nome for nome, _ in medidas(texto)}
    return [
        f"{nome} sem valor (o Cofen pede valores exatos)"
        for termo, _, nome in VITAIS
        if re.search(termo, texto) and nome not in medidos
    ]


def faltas(secoes: dict[str, str], texto: str) -> list[str]:
    rotulos = dict(SISTEMAS)
    lista = [f"Sem registro: {rotulos[campo]}" for campo, _ in SISTEMAS[:6] if not secoes[campo]]
    for campo in ("circulatorio", "respiratorio"):
        if secoes[campo] and not re.search(r"\d", secoes[campo]):
            lista.append("Sinais vitais sem valor (o Cofen pede valores exatos)")
    gerado = texto.split("\n\nDitado:")[0].lower()
    lista += vitais_sem_valor(gerado)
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
    secoes = {campo: secao_valida(p, bruto[campo], ditado) for campo, _ in SISTEMAS}
    linhas = [f"{rotulo}: {secoes[campo]}" for campo, rotulo in SISTEMAS if secoes[campo]]
    cabecalho = f"Dia {p.dia_internacao} de internação."
    texto = "\n".join([cabecalho, *linhas]) + f"\n\nDitado: {ditado}"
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
