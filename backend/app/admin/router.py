import secrets
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from ..core.database import get_db
from .. import models as m
from ..core.security import so_admin

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(so_admin)])

# ---------- Schemas (dados de entrada) ----------
class OnibusIn(BaseModel):
    placa: str
    modelo: str | None = None
    capacidade: int

class MotoristaIn(BaseModel):
    nome: str
    cnh: str
    telefone: str | None = None

class RotaIn(BaseModel):
    origem: str
    destino: str

class ViagemIn(BaseModel):
    rota_id: int
    onibus_id: int
    motorista_id: int | None = None
    partida: datetime
    preco: float

# ---------- Fábrica de CRUD: gera listar/criar/editar/excluir ----------
def crud(caminho: str, Model, Schema, antes_criar=None):
    @router.get(f"/{caminho}")
    def listar(db: Session = Depends(get_db)):
        return db.query(Model).all()

    @router.post(f"/{caminho}", status_code=201)
    def criar(d: Schema, db: Session = Depends(get_db)):
        obj = Model(**d.model_dump())
        if antes_criar:
            antes_criar(obj)
        db.add(obj); db.commit(); db.refresh(obj)
        return obj

    @router.put(f"/{caminho}/{{id}}")
    def editar(id: int, d: Schema, db: Session = Depends(get_db)):
        obj = db.get(Model, id)
        if not obj:
            raise HTTPException(404, "Não encontrado")
        for k, v in d.model_dump().items():
            setattr(obj, k, v)
        db.commit(); db.refresh(obj)
        return obj

    @router.delete(f"/{caminho}/{{id}}", status_code=204)
    def excluir(id: int, db: Session = Depends(get_db)):
        obj = db.get(Model, id)
        if not obj:
            raise HTTPException(404, "Não encontrado")
        db.delete(obj); db.commit()

def gera_token(onibus):  # token que o ESP32-CAM usa para se identificar
    onibus.device_token = secrets.token_hex(16)

crud("onibus", m.Onibus, OnibusIn, antes_criar=gera_token)
crud("motoristas", m.Motorista, MotoristaIn)
crud("rotas", m.Rota, RotaIn)
crud("viagens", m.Viagem, ViagemIn)
