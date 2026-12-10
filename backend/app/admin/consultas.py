"""Consultas e relatórios do painel admin (somente leitura) + bloqueio de assentos."""
from collections import defaultdict
from datetime import date, datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session
from ..core.database import get_db
from ..core.security import so_admin
from .. import models as m

router = APIRouter(prefix="/admin", tags=["admin-consultas"], dependencies=[Depends(so_admin)])
VENDIDAS = ["valida", "utilizada"]  # "cancelada" e "bloqueada" não contam como venda

def faixa(de: date | None, ate: date | None):
    ini = datetime.combine(de, datetime.min.time()) if de else None
    fim = datetime.combine(ate, datetime.min.time()) + timedelta(days=1) if ate else None
    return ini, fim

@router.get("/passageiros")
def passageiros(q: str | None = None, db: Session = Depends(get_db)):
    com_face = {uid for (uid,) in db.query(m.EmbeddingFacial.usuario_id)}
    query = db.query(m.Usuario).order_by(m.Usuario.id)
    if q:
        query = query.filter(m.Usuario.nome.ilike(f"%{q}%") | m.Usuario.cpf.ilike(f"%{q}%"))
    return [{"id": u.id, "nome": u.nome, "cpf": u.cpf, "telefone": u.telefone, "email": u.email,
             "biometria": u.id in com_face, "criado_em": u.criado_em} for u in query]

@router.get("/passagens")
def passagens(viagem_id: int | None = None, status: str | None = None, db: Session = Depends(get_db)):
    q = (db.query(m.Passagem, m.Usuario, m.Viagem, m.Rota)
         .join(m.Usuario, m.Usuario.id == m.Passagem.usuario_id)
         .join(m.Viagem, m.Viagem.id == m.Passagem.viagem_id)
         .join(m.Rota, m.Rota.id == m.Viagem.rota_id)
         .filter(m.Passagem.status != "bloqueada").order_by(m.Passagem.id.desc()))
    if viagem_id:
        q = q.filter(m.Passagem.viagem_id == viagem_id)
    if status:
        q = q.filter(m.Passagem.status == status)
    return [{"id": p.id, "viagem_id": v.id, "passageiro": u.nome, "cpf": u.cpf,
             "origem": r.origem, "destino": r.destino, "partida": v.partida,
             "assento": p.assento, "status": p.status, "valor": v.preco, "comprada_em": p.criado_em}
            for p, u, v, r in q.limit(500)]

@router.get("/embarques")
def embarques(viagem_id: int | None = None, db: Session = Depends(get_db)):
    q = (db.query(m.Embarque, m.Passagem, m.Usuario, m.Viagem, m.Rota)
         .join(m.Passagem, m.Passagem.id == m.Embarque.passagem_id)
         .join(m.Usuario, m.Usuario.id == m.Passagem.usuario_id)
         .join(m.Viagem, m.Viagem.id == m.Passagem.viagem_id)
         .join(m.Rota, m.Rota.id == m.Viagem.rota_id).order_by(m.Embarque.id.desc()))
    if viagem_id:
        q = q.filter(m.Viagem.id == viagem_id)
    return [{"id": e.id, "viagem_id": v.id, "passagem_id": p.id, "passageiro": u.nome,
             "assento": p.assento, "metodo": e.metodo, "data": e.data,
             "origem": r.origem, "destino": r.destino, "partida": v.partida}
            for e, p, u, v, r in q.limit(500)]

@router.get("/negadas")
def negadas(viagem_id: int | None = None, db: Session = Depends(get_db)):
    q = (db.query(m.TentativaNegada, m.Usuario, m.Viagem, m.Rota)
         .outerjoin(m.Usuario, m.Usuario.id == m.TentativaNegada.usuario_id)
         .outerjoin(m.Viagem, m.Viagem.id == m.TentativaNegada.viagem_id)
         .outerjoin(m.Rota, m.Rota.id == m.Viagem.rota_id).order_by(m.TentativaNegada.id.desc()))
    if viagem_id:
        q = q.filter(m.TentativaNegada.viagem_id == viagem_id)
    return [{"id": t.id, "viagem_id": t.viagem_id, "passageiro": u.nome if u else None,
             "motivo": t.motivo, "data": t.data,
             "origem": r.origem if r else None, "destino": r.destino if r else None}
            for t, u, v, r in q.limit(500)]

@router.get("/relatorios/vendas")
def vendas(de: date | None = None, ate: date | None = None, db: Session = Depends(get_db)):
    ini, fim = faixa(de, ate)
    q = (db.query(m.Passagem, m.Viagem, m.Rota)
         .join(m.Viagem, m.Viagem.id == m.Passagem.viagem_id)
         .join(m.Rota, m.Rota.id == m.Viagem.rota_id)
         .filter(m.Passagem.status.in_(VENDIDAS)))
    if ini: q = q.filter(m.Passagem.criado_em >= ini)
    if fim: q = q.filter(m.Passagem.criado_em < fim)
    por_rota, por_dia = defaultdict(lambda: [0, 0.0]), defaultdict(lambda: [0, 0.0])
    total, receita = 0, 0.0
    for p, v, r in q:
        total += 1; receita += v.preco
        for chave, dic in (((r.origem, r.destino), por_rota), (p.criado_em.date().isoformat(), por_dia)):
            dic[chave][0] += 1; dic[chave][1] += v.preco
    return {"total_passagens": total, "receita": round(receita, 2),
            "por_rota": [{"origem": o, "destino": d, "passagens": n, "receita": round(x, 2)}
                         for (o, d), (n, x) in sorted(por_rota.items())],
            "por_dia": [{"data": k, "passagens": n, "receita": round(x, 2)}
                        for k, (n, x) in sorted(por_dia.items())]}

@router.get("/relatorios/ocupacao")
def ocupacao(de: date | None = None, ate: date | None = None, db: Session = Depends(get_db)):
    ini, fim = faixa(de, ate)
    vq = (db.query(m.Viagem, m.Rota, m.Onibus)
          .join(m.Rota, m.Rota.id == m.Viagem.rota_id)
          .join(m.Onibus, m.Onibus.id == m.Viagem.onibus_id).order_by(m.Viagem.partida.desc()))
    if ini: vq = vq.filter(m.Viagem.partida >= ini)
    if fim: vq = vq.filter(m.Viagem.partida < fim)
    vendidas = dict(db.query(m.Passagem.viagem_id, func.count()).filter(
        m.Passagem.status.in_(VENDIDAS)).group_by(m.Passagem.viagem_id).all())
    bloqueados = dict(db.query(m.Passagem.viagem_id, func.count()).filter(
        m.Passagem.status == "bloqueada").group_by(m.Passagem.viagem_id).all())
    embarcados = dict(db.query(m.Passagem.viagem_id, func.count(m.Embarque.id)).join(
        m.Embarque, m.Embarque.passagem_id == m.Passagem.id).group_by(m.Passagem.viagem_id).all())
    out = []
    for v, r, o in vq:
        vend = vendidas.get(v.id, 0)
        out.append({"viagem_id": v.id, "origem": r.origem, "destino": r.destino, "partida": v.partida,
                    "onibus": o.placa, "capacidade": o.capacidade, "vendidas": vend,
                    "bloqueados": bloqueados.get(v.id, 0), "embarcados": embarcados.get(v.id, 0),
                    "ocupacao_pct": round(100 * vend / o.capacidade, 1) if o.capacidade else 0})
    media = round(sum(x["ocupacao_pct"] for x in out) / len(out), 1) if out else 0
    return {"media_ocupacao_pct": media, "viagens": out}

# ---- Gerenciar assentos: o admin bloqueia/libera poltronas de uma viagem ----
def _viagem_e_assento(db: Session, viagem_id: int, numero: int):
    v = db.get(m.Viagem, viagem_id)
    if not v:
        raise HTTPException(404, "Viagem não encontrada")
    if not 1 <= numero <= v.onibus.capacidade:
        raise HTTPException(400, "Assento inválido")
    return v

@router.post("/viagens/{viagem_id}/assentos/{numero}/bloquear", status_code=201)
def bloquear(viagem_id: int, numero: int, adm: m.Usuario = Depends(so_admin), db: Session = Depends(get_db)):
    _viagem_e_assento(db, viagem_id, numero)
    if db.query(m.Passagem).filter_by(viagem_id=viagem_id, assento=numero).filter(
            m.Passagem.status != "cancelada").first():
        raise HTTPException(409, "Assento já ocupado")
    db.query(m.Passagem).filter_by(viagem_id=viagem_id, assento=numero, status="cancelada").delete()
    db.add(m.Passagem(viagem_id=viagem_id, usuario_id=adm.id, assento=numero, status="bloqueada"))
    db.commit()
    return {"status": "bloqueado", "assento": numero}

@router.delete("/viagens/{viagem_id}/assentos/{numero}/bloquear", status_code=204)
def liberar(viagem_id: int, numero: int, db: Session = Depends(get_db)):
    _viagem_e_assento(db, viagem_id, numero)
    n = db.query(m.Passagem).filter_by(viagem_id=viagem_id, assento=numero, status="bloqueada").delete()
    if not n:
        raise HTTPException(404, "Assento não está bloqueado")
    db.commit()
