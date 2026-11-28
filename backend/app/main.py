from importlib import import_module
from typing import Annotated

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app import enfermeiros, prontuario
from app.config import settings
from app.graph import get_graph
from app.llm import LLMIndisponivel
from app.schemas import ChatRequest, ChatResponse

app = FastAPI(title=settings.app_name)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(prontuario.router)
app.include_router(enfermeiros.router)

for modulo in ("voz", "passagem"):
    try:
        app.include_router(import_module(f"app.{modulo}").router)
    except ModuleNotFoundError as exc:
        if exc.name != f"app.{modulo}":
            raise


@app.exception_handler(LLMIndisponivel)
async def llm_indisponivel(_: Request, exc: LLMIndisponivel) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest, graph: Annotated[object, Depends(get_graph)]) -> ChatResponse:
    result = await graph.ainvoke({"messages": [("user", req.message)]})
    return ChatResponse(reply=result["messages"][-1].content)
