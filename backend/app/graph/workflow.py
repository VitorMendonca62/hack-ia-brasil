"""Grafo LangGraph de exemplo.

Um único nó que ecoa a última mensagem. Substitua `responder` por nós que
chamem o LLM escolhido pelo time.
"""

from langchain_core.messages import AIMessage
from langgraph.graph import END, START, StateGraph

from app.graph.state import State


def responder(state: State) -> dict:
    ultima = state["messages"][-1]
    return {"messages": [AIMessage(content=f"Recebido: {ultima.content}")]}


def build_graph():
    builder = StateGraph(State)
    builder.add_node("responder", responder)
    builder.add_edge(START, "responder")
    builder.add_edge("responder", END)
    return builder.compile()


graph = build_graph()
