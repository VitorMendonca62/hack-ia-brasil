from typing import Annotated, TypedDict

from langgraph.graph.message import add_messages


class State(TypedDict):
    """Estado compartilhado entre os nós do grafo."""

    messages: Annotated[list, add_messages]
