"""GPS, paradas e botão de pânico. ESP32 usa X-Device-Token; o site usa JWT."""
from datetime import datetime
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session
from ..core.database import get_db
from ..core.security import usuario_atual, so_admin
from ..embarque.router import viagem_ativa
from .. import models as m

router = APIRouter(tags=["rastreamento"])

def onibus_do_device(x_device_token: str = Header(...), db: Session = Depends(get_db)) -> m.Onibus:
    o = db.query(m.Onibus).filter_by(device_token=x_device_token).first()
    if not o:
        raise HTTPException(401, "Dispositivo não autorizado")
    return o

class GpsIn(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    velocidade: float | None = Field(None, ge=0)

class ParadaIn(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    obrigatoria: bool = True
    descricao: str | None = Field(None, max_length=200)

class PanicoIn(BaseModel):
    latitude: float | None = Field(None, ge=-90, le=90)
    longitude: float | None = Field(None, ge=-180, le=180)

def ultima_posicao(db: Session, onibus_id: int):
    return db.query(m.Posicao).filter_by(onibus_id=onibus_id).order_by(m.Posicao.id.desc()).first()

# ---------------- ESP32 -> backend ----------------
@router.post("/gps", status_code=201)
def enviar_gps(d: GpsIn, o: m.Onibus = Depends(onibus_do_device), db: Session = Depends(get_db)):
    v = viagem_ativa(db, o.id)
    db.add(m.Posicao(onibus_id=o.id, viagem_id=v.id if v else None,
                     latitude=d.latitude, longitude=d.longitude, velocidade=d.velocidade))
    db.commit()
    return {"ok": True, "viagem_id": v.id if v else None}

@router.post("/paradas", status_code=201)
def registrar_parada(d: ParadaIn, o: m.Onibus = Depends(onibus_do_device), db: Session = Depends(get_db)):
    v = viagem_ativa(db, o.id)
    if not v:
        raise HTTPException(409, "Sem viagem ativa para este ônibus")
    p = m.Parada(viagem_id=v.id, onibus_id=o.id, latitude=d.latitude, longitude=d.longitude,
                 obrigatoria=d.obrigatoria, descricao=d.descricao)
    db.add(p); db.commit()
    return {"id": p.id, "viagem_id": v.id}

@router.post("/panico", status_code=201)
def panico(d: PanicoIn | None = None, o: m.Onibus = Depends(onibus_do_device), db: Session = Depends(get_db)):
    lat = lon = None
    if d and (d.latitude is None) != (d.longitude is None):
        raise HTTPException(422, "Envie latitude e longitude juntas")
    if d and d.latitude is not None:
        lat, lon = d.latitude, d.longitude
    else:  # sem coordenadas no pedido: usa o último GPS conhecido
        ult = ultima_posicao(db, o.id)
        if ult:
            lat, lon = ult.latitude, ult.longitude
    v = viagem_ativa(db, o.id)
    a = m.AlertaPanico(onibus_id=o.id, viagem_id=v.id if v else None, latitude=lat, longitude=lon)
    db.add(a); db.commit()  # o alerta é SEMPRE registrado, mesmo sem viagem ou sem posição
    return {"alerta_id": a.id, "latitude": lat, "longitude": lon, "viagem_id": a.viagem_id}

# ---------------- site (usuário logado) ----------------
@router.get("/viagens/{viagem_id}/posicao")
def posicao_da_viagem(viagem_id: int, _=Depends(usuario_atual), db: Session = Depends(get_db)):
    if not db.get(m.Viagem, viagem_id):
        raise HTTPException(404, "Viagem não encontrada")
    p = db.query(m.Posicao).filter_by(viagem_id=viagem_id).order_by(m.Posicao.id.desc()).first()
    if not p:
        raise HTTPException(404, "Sem posição registrada para esta viagem")
    return {"viagem_id": viagem_id, "onibus": db.get(m.Onibus, p.onibus_id).placa,
            "latitude": p.latitude, "longitude": p.longitude,
            "velocidade": p.velocidade, "atualizada_em": p.data}

@router.get("/viagens/{viagem_id}/paradas")
def paradas_da_viagem(viagem_id: int, _=Depends(usuario_atual), db: Session = Depends(get_db)):
    if not db.get(m.Viagem, viagem_id):
        raise HTTPException(404, "Viagem não encontrada")
    ps = db.query(m.Parada).filter_by(viagem_id=viagem_id).order_by(m.Parada.id).all()
    return [{"id": p.id, "latitude": p.latitude, "longitude": p.longitude,
             "obrigatoria": p.obrigatoria, "descricao": p.descricao, "data": p.data} for p in ps]

# ---------------- admin ----------------
@router.get("/admin/posicoes")  # última posição de cada ônibus (mapa da frota)
def frota(_=Depends(so_admin), db: Session = Depends(get_db)):
    ultimas = db.query(func.max(m.Posicao.id)).group_by(m.Posicao.onibus_id)
    rows = (db.query(m.Posicao, m.Onibus).join(m.Onibus, m.Onibus.id == m.Posicao.onibus_id)
            .filter(m.Posicao.id.in_(ultimas)).order_by(m.Onibus.placa))
    return [{"onibus_id": o.id, "onibus": o.placa, "viagem_id": p.viagem_id,
             "latitude": p.latitude, "longitude": p.longitude,
             "velocidade": p.velocidade, "atualizada_em": p.data} for p, o in rows]

@router.get("/admin/alertas")
def alertas(status: str | None = None, _=Depends(so_admin), db: Session = Depends(get_db)):
    q = (db.query(m.AlertaPanico, m.Onibus).join(m.Onibus, m.Onibus.id == m.AlertaPanico.onibus_id)
         .order_by(m.AlertaPanico.id.desc()))
    if status:
        q = q.filter(m.AlertaPanico.status == status)
    return [{"id": a.id, "onibus": o.placa, "viagem_id": a.viagem_id, "latitude": a.latitude,
             "longitude": a.longitude, "status": a.status, "data": a.data,
             "resolvido_em": a.resolvido_em} for a, o in q.limit(500)]

@router.patch("/admin/alertas/{alerta_id}/resolver")
def resolver(alerta_id: int, _=Depends(so_admin), db: Session = Depends(get_db)):
    a = db.get(m.AlertaPanico, alerta_id)
    if not a:
        raise HTTPException(404, "Alerta não encontrado")
    if a.status == "resolvido":
        raise HTTPException(409, "Alerta já resolvido")
    a.status, a.resolvido_em = "resolvido", datetime.utcnow()
    db.commit()
    return {"id": a.id, "status": a.status}
