from datetime import datetime, date, timedelta
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from ..core.database import get_db
from .. import models as m
from ..core.security import usuario_atual
from ..core import config
from ..pagamentos import service as pagamentos

router = APIRouter(tags=["passageiro"])
EXIGE_FACE = True  # regra: sem cadastro facial, não compra

def ocupados(db: Session, viagem_id: int) -> set[int]:
    pagamentos.liberar_expiradas(db, viagem_id)  # libera reservas vencidas (modo mercadopago)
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
    mp = config.PAGAMENTO_MODO == "mercadopago"
    if mp:
        if not config.MP_ACCESS_TOKEN:
            raise HTTPException(503, "Pagamento não configurado")
        pagamentos.liberar_expiradas(db, v.id)
    p = m.Passagem(viagem_id=v.id, usuario_id=u.id, assento=d.assento,
                   status="pendente" if mp else "valida")  # sem pagamento real: válida na hora
    db.add(p)
    try:
        db.commit()
    except IntegrityError:  # outro passageiro comprou o mesmo assento
        db.rollback()
        raise HTTPException(409, "Assento já ocupado")
    if mp:
        return pagamentos.iniciar(db, p, v)
    return {"passagem_id": p.id, "valor_pago": v.preco, "status": p.status}

@router.get("/passagens/minhas")
def minhas(u: m.Usuario = Depends(usuario_atual), db: Session = Depends(get_db)):
    ps = db.query(m.Passagem).filter_by(usuario_id=u.id).filter(m.Passagem.status != "bloqueada").order_by(m.Passagem.id.desc()).all()
    out = []
    for p in ps:
        v = db.get(m.Viagem, p.viagem_id)
        emb = db.query(m.Embarque).filter_by(passagem_id=p.id).first()
        pg = db.query(m.Pagamento).filter_by(passagem_id=p.id).first() if p.status == "pendente" else None
        out.append({"id": p.id, "origem": v.rota.origem, "destino": v.rota.destino,
                    "pagamento_url": pg.init_point if pg else None,
                    "expira_em": pagamentos.expira_em(p) if pg else None,
                    "partida": v.partida, "assento": p.assento, "status": p.status,
                    "embarcou_em": emb.data if emb else None,
                    "historico": v.partida < datetime.now()})
    return out
