import asyncio

from langchain_core.language_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage

from app.contrato import Passagem, PassagemPaciente

SESSAO = {"configurable": {"enfermeiro_id": "paula", "transcricao": "texto ditado"}}


class LLMComTools(FakeMessagesListChatModel):
    recebidas: list = []

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, *args, **kwargs):
        self.recebidas.append(messages)
        return super()._generate(messages, *args, **kwargs)


def chamada(nome, n=1, **args):
    return AIMessage(content="", tool_calls=[{"name": nome, "args": args, "id": f"c{n}"}])


def agente_falso(*respostas):
    from app.assistente import montar

    llm = LLMComTools(responses=list(respostas))
    llm.recebidas = []
    return montar(llm), llm


def rodar_tool(ferramenta, config=SESSAO, **args):
    pedido = {"type": "tool_call", "name": ferramenta.name, "args": args, "id": "t1"}
    return asyncio.run(ferramenta.ainvoke(pedido, config))


class PassagemFalsa:
    def __init__(self, erro=None):
        self.erro = erro
        self.chamadas = []

    async def preparar(self, de, para, paciente_ids, transcricao):
        self.chamadas.append(("preparar", de, para, paciente_ids))
        if self.erro:
            raise ValueError(self.erro)
        pacientes = [
            PassagemPaciente(paciente_id=p, registro_id="PA-1", mencionado_no_audio=True)
            for p in paciente_ids
        ]
        self.ps = Passagem(
            id="PS-1",
            de=de,
            para=para,
            criada_em="03:00",
            transcricao=transcricao,
            pacientes=pacientes,
        )
        return self.ps

    def entregar(self, passagem_id):
        self.chamadas.append(("entregar", passagem_id))
        return self.ps.model_copy(update={"status": "entregue"})
