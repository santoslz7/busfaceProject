from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from ..core.database import get_db
from ..core.security import usuario_atual
from .. import models as m
from .mercadopago import MPErro, buscar_pagamento_aprovado
from .service import aprovar

router = APIRouter(tags=["pagamento"])

@router.post("/passagens/{passagem_id}/verificar-pagamento")
def verificar(passagem_id: int, u: m.Usuario = Depends(usuario_atual), db: Session = Depends(get_db)):
    p = db.get(m.Passagem, passagem_id)
    if not p or p.usuario_id != u.id:
        raise HTTPException(404, "Passagem não encontrada")
    if p.status in ("valida", "utilizada"):
        return {"status": p.status}
    if p.status != "pendente":
        raise HTTPException(409, "Passagem não está aguardando pagamento")
    pg = db.query(m.Pagamento).filter_by(passagem_id=p.id).first()
    if not pg:
        raise HTTPException(404, "Pagamento não encontrado")
    try:
        pay = buscar_pagamento_aprovado(f"bf-{pg.id}")
    except MPErro:
        raise HTTPException(502, "Não foi possível consultar o Mercado Pago")
    if not pay:
        return {"status": "pendente"}
    if not aprovar(db, p, pg, pay):
        raise HTTPException(409, "Pagamento divergente do valor da passagem")
    return {"status": "valida"}
