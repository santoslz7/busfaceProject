from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .core.database import Base, engine
from .core.config import CORS_ORIGINS
from . import models  # noqa: registra as tabelas
from .auth.router import router as auth_router
from .admin.router import router as admin_router
from .admin.consultas import router as consultas_router
from .viagens.router import router as viagens_router
from .biometria.router import router as biometria_router
from .embarque.router import router as embarque_router
from .rastreamento.router import router as rastreamento_router
from .pagamentos.router import router as pagamentos_router

Base.metadata.create_all(engine)
app = FastAPI(title="BusFace API")
app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS,
                   allow_methods=["*"], allow_headers=["*"])
for r in (auth_router, admin_router, consultas_router, viagens_router, biometria_router, embarque_router, rastreamento_router, pagamentos_router):
    app.include_router(r)
