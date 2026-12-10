from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, Header, UploadFile, File, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from ..core.database import get_db
from ..core.security import so_admin
from ..core.crypto import decifrar_embedding
from ..core.face_client import extrair_embedding
from ..core.matching import melhor_match
from ..core.config import FACE_THRESHOLD
from .. import models as m

router = APIRouter(prefix="/embarque", tags=["embarque"])
JANELA = timedelta(hours=3)  # o embarque vale 3 h antes/depois do horário de partida

def viagem_ativa(db: Session, onibus_id: int):
    agora = datetime.now()
    vs = db.query(m.Viagem).filter(
        m.Viagem.onibus_id == onibus_id,
        m.Viagem.status.in_(["agendada", "em_andamento"]),
        m.Viagem.partida.between(agora - JANELA, agora + JANELA)).all()
    return min(vs, key=lambda v: abs(v.partida - agora)) if vs else None

def negar(db: Session, viagem_id: int, motivo: str, usuario_id=None, nome=None):
    db.add(m.TentativaNegada(viagem_id=viagem_id, usuario_id=usuario_id, motivo=motivo))
    db.commit()
    return {"liberar": False, "motivo": motivo, "nome": nome}

def embeddings(db: Session, query) -> dict:
    return {e.usuario_id: decifrar_embedding(e.embedding_cifrado) for e in query.all()}

@router.post("/validar")
async def validar(imagem: UploadFile = File(...), x_device_token: str = Header(...),
                  db: Session = Depends(get_db)):
    onibus = db.query(m.Onibus).filter_by(device_token=x_device_token).first()
    if not onibus:
        raise HTTPException(401, "Dispositivo não autorizado")
    v = viagem_ativa(db, onibus.id)
    if not v:
        return {"liberar": False, "motivo": "sem_viagem", "nome": None}

    try:
        vetor = await extrair_embedding(await imagem.read())
    except HTTPException as e:
        if e.status_code == 422:  # sem rosto, vários rostos ou baixa qualidade
            return negar(db, v.id, "nao_reconhecido")
        return {"liberar": False, "motivo": "servico_indisponivel", "nome": None}  # -> validação manual

    # 1) compara só com quem tem passagem nesta viagem
    com_passagem = (db.query(m.EmbeddingFacial).join(
        m.Passagem, m.Passagem.usuario_id == m.EmbeddingFacial.usuario_id)
        .filter(m.Passagem.viagem_id == v.id, m.Passagem.status.in_(["valida", "utilizada"])))
    uid, _ = melhor_match(vetor, embeddings(db, com_passagem), FACE_THRESHOLD)

    if uid is None:
        # 2) sem match: é cadastrado sem passagem ou rosto desconhecido?
        uid, _ = melhor_match(vetor, embeddings(db, db.query(m.EmbeddingFacial)), FACE_THRESHOLD)
        if uid is None:
            return negar(db, v.id, "nao_reconhecido")
        u = db.get(m.Usuario, uid)
        return negar(db, v.id, "sem_passagem", uid, u.nome)

    u = db.get(m.Usuario, uid)
    p = db.query(m.Passagem).filter_by(viagem_id=v.id, usuario_id=uid, status="valida").first()
    if not p:
        return negar(db, v.id, "ja_utilizada", uid, u.nome)
    # marca como utilizada só se ainda estiver válida (evita embarque duplo simultâneo)
    if db.query(m.Passagem).filter_by(id=p.id, status="valida").update({"status": "utilizada"}) == 0:
        db.rollback()
        return negar(db, v.id, "ja_utilizada", uid, u.nome)
    db.add(m.Embarque(passagem_id=p.id, metodo="facial"))
    db.commit()
    return {"liberar": True, "motivo": "ok", "nome": u.nome, "assento": p.assento}

class ManualIn(BaseModel):
    passagem_id: int

@router.post("/manual", status_code=201)  # procedimento alternativo (câmera/rede com falha, sem rosto)
def manual(d: ManualIn, _=Depends(so_admin), db: Session = Depends(get_db)):
    p = db.get(m.Passagem, d.passagem_id)
    if not p:
        raise HTTPException(404, "Passagem não encontrada")
    if db.query(m.Passagem).filter_by(id=p.id, status="valida").update({"status": "utilizada"}) == 0:
        db.rollback()
        raise HTTPException(409, "Passagem já utilizada ou cancelada")
    db.add(m.Embarque(passagem_id=p.id, metodo="manual"))
    db.commit()
    return {"status": "embarque_manual_registrado", "assento": p.assento}
