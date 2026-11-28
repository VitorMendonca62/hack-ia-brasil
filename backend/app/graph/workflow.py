from functools import lru_cache

import openai
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import SystemMessage
from langgraph.graph import END, START, StateGraph

from app.graph.state import State
from app.llm import get_llm, traduzir_erro
from app.prompts import SYSTEM_PROMPT


def build_graph(llm: BaseChatModel):
    async def responder(state: State) -> dict:
        mensagens = [SystemMessage(content=SYSTEM_PROMPT), *state["messages"]]
        try:
            resposta = await llm.ainvoke(mensagens)
        except openai.APIError as exc:
            raise traduzir_erro(exc) from exc
        return {"messages": [resposta]}

    builder = StateGraph(State)
    builder.add_node("responder", responder)
    builder.add_edge(START, "responder")
    builder.add_edge("responder", END)
    return builder.compile()


@lru_cache
def get_graph():
    return build_graph(get_llm())
