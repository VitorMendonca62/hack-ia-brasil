# dono: A
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import agentes
import prontuario
import sintese
import transcricao

app = FastAPI(title="Hack IA Brasil - Saúde")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(prontuario.router)
app.include_router(agentes.router)
app.include_router(sintese.router)
app.include_router(transcricao.router)
