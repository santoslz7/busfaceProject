from datetime import datetime, timedelta
from fastapi import HTTPException
from sqlalchemy.orm import Session
from ..core import config
from .. import models as m
from .mercadopago import MPErro, criar_preferencia, buscar_pagamento_aprovado

def expira_em(p: m.Passagem) -> datetime:
    return p.criado_em + timedelta(minutes=config.RESERVA_MIN)  # UTC

def iniciar(db: Session, p: m.Passagem, v: m.Viagem) -> dict:
    """Cria o pagamento e a preferência no Mercado Pago para uma passagem pendente."""
    pid = p.id
    pg = m.Pagamento(passagem_id=pid, valor=v.preco)
    db.add(pg); db.flush()
    titulo = f"Passagem {v.rota.origem} - {v.rota.destino} (poltrona {p.assento})"
    try:
        pref = criar_preferencia(f"bf-{pg.id}", titulo, v.preco)
    except MPErro:
        db.rollback()  # descarta o pagamento e libera o assento reservado
        db.query(m.Passagem).filter_by(id=pid).delete()
        db.commit()
        raise HTTPException(502, "Falha ao iniciar o pagamento. Tente novamente.")
    pg.preference_id, pg.init_point = pref["preference_id"], pref["init_point"]
    db.commit()
    return {"passagem_id": pid, "status": "pendente", "valor": v.preco,
            "pagamento_url": pg.init_point, "expira_em": expira_em(p)}

def aprovar(db: Session, p: m.Passagem, pg: m.Pagamento, pay: dict) -> bool:
    """Confirma a passagem se o pagamento aprovado bate com o valor. False se divergente."""
    v = db.get(m.Viagem, p.viagem_id)
    if abs(float(pay.get("transaction_amount", 0)) - v.preco) > 0.01 or pay.get("currency_id", "BRL") != "BRL":
        return False
    pay_id = str(pay["id"])
    if db.query(m.Pagamento).filter(m.Pagamento.payment_id == pay_id, m.Pagamento.id != pg.id).first():
        return False  # esse pagamento já foi usado em outra passagem
    pg.payment_id, pg.status, p.status = pay_id, "aprovado", "valida"
    db.commit()
    return True

def liberar_expiradas(db: Session, viagem_id: int | None = None) -> None:
    """Reservas pendentes vencidas: confirma se foram pagas; senão libera o assento."""
    if config.PAGAMENTO_MODO != "mercadopago":
        return
    limite = datetime.utcnow() - timedelta(minutes=config.RESERVA_MIN)
    q = db.query(m.Passagem).filter(m.Passagem.status == "pendente", m.Passagem.criado_em < limite)
    if viagem_id:
        q = q.filter(m.Passagem.viagem_id == viagem_id)
    for p in q.all():
        pg = db.query(m.Pagamento).filter_by(passagem_id=p.id).first()
        if pg:
            try:
                pay = buscar_pagamento_aprovado(f"bf-{pg.id}")
            except MPErro:
                continue  # sem certeza se foi pago: mantém a reserva
            if pay and aprovar(db, p, pg, pay):
                continue
            pg.passagem_id, pg.status = None, "expirado"
            db.flush()
        db.delete(p)
    db.commit()
