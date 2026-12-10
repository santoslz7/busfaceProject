from datetime import datetime, date, timedelta
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from ..core.database import get_db
from .. import models as m
from ..core.security import usuario_atual

router = APIRouter(tags=["passageiro"])
EXIGE_FACE = True  # regra: sem cadastro facial, não compra

def ocupados(db: Session, viagem_id: int) -> set[int]:
    q = db.query(m.Passagem.assento).filter(m.Passagem.viagem_id == viagem_id,
                                            m.Passagem.status != "cancelada")
    return {a for (a,) in q}

def resumo(db: Session, v: m.Viagem) -> dict:
    livres = v.onibus.capacidade - len(ocupados(db, v.id))
    return {"id": v.id, "origem": v.rota.origem, "destino": v.rota.destino,
            "partida": v.partida, "preco": v.preco, "onibus": v.onibus.placa,
            "assentos_livres": livres}

@router.get("/viagens")
def buscar(origem: str, destino: str, data: date, db: Session = Depends(get_db)):
    ini = datetime.combine(data, datetime.min.time())
    viagens = (db.query(m.Viagem).join(m.Rota)
               .filter(m.Rota.origem.ilike(f"%{origem}%"), m.Rota.destino.ilike(f"%{destino}%"),
                       m.Viagem.partida >= ini, m.Viagem.partida < ini + timedelta(days=1),
                       m.Viagem.status == "agendada")
               .order_by(m.Viagem.partida).all())
    return [resumo(db, v) for v in viagens]

@router.get("/viagens/{viagem_id}/assentos")
def mapa_assentos(viagem_id: int, db: Session = Depends(get_db)):
    v = db.get(m.Viagem, viagem_id)
    if not v:
        raise HTTPException(404, "Viagem não encontrada")
    occ = ocupados(db, viagem_id)
    return [{"numero": n, "ocupado": n in occ} for n in range(1, v.onibus.capacidade + 1)]

class CompraIn(BaseModel):
    viagem_id: int
    assento: int

@router.post("/passagens", status_code=201)
def comprar(d: CompraIn, u: m.Usuario = Depends(usuario_atual), db: Session = Depends(get_db)):
    if EXIGE_FACE and not db.query(m.EmbeddingFacial).filter_by(usuario_id=u.id).first():
        raise HTTPException(403, "Cadastre sua biometria facial antes de comprar")
    v = db.get(m.Viagem, d.viagem_id)
    if not v or v.status != "agendada" or v.partida < datetime.now():
        raise HTTPException(404, "Viagem indisponível")
    if not 1 <= d.assento <= v.onibus.capacidade:
        raise HTTPException(400, "Assento inválido")
    p = m.Passagem(viagem_id=v.id, usuario_id=u.id, assento=d.assento)  # pagamento simulado
    db.add(p)
    try:
        db.commit()
    except IntegrityError:  # outro passageiro comprou o mesmo assento
        db.rollback()
        raise HTTPException(409, "Assento já ocupado")
    return {"passagem_id": p.id, "valor_pago": v.preco, "status": p.status}

@router.get("/passagens/minhas")
def minhas(u: m.Usuario = Depends(usuario_atual), db: Session = Depends(get_db)):
    ps = db.query(m.Passagem).filter_by(usuario_id=u.id).filter(m.Passagem.status != "bloqueada").order_by(m.Passagem.id.desc()).all()
    out = []
    for p in ps:
        v = db.get(m.Viagem, p.viagem_id)
        emb = db.query(m.Embarque).filter_by(passagem_id=p.id).first()
        out.append({"id": p.id, "origem": v.rota.origem, "destino": v.rota.destino,
                    "partida": v.partida, "assento": p.assento, "status": p.status,
                    "embarcou_em": emb.data if emb else None,
                    "historico": v.partida < datetime.now()})
    return out
