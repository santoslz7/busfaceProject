from fastapi import APIRouter, Depends, UploadFile, File, HTTPException
from sqlalchemy.orm import Session
from ..core.database import get_db
from ..core.security import usuario_atual
from ..core.crypto import cifrar_embedding
from ..core.face_client import extrair_embedding
from .. import models as m

router = APIRouter(prefix="/biometria", tags=["biometria"])
MAX_BYTES = 5 * 1024 * 1024

@router.post("/cadastro", status_code=201)
async def cadastrar_face(foto: UploadFile = File(...), u: m.Usuario = Depends(usuario_atual),
                         db: Session = Depends(get_db)):
    # Consentimento LGPD exigido antes de tratar biometria
    if not db.query(m.Consentimento).filter_by(usuario_id=u.id, aceito=True).first():
        raise HTTPException(403, "Consentimento para biometria facial não registrado")
    conteudo = await foto.read()  # a foto fica só em memória, nunca é salva
    if not conteudo or len(conteudo) > MAX_BYTES:
        raise HTTPException(400, "Imagem vazia ou maior que 5 MB")
    blob = cifrar_embedding(await extrair_embedding(conteudo))
    del conteudo
    emb = db.query(m.EmbeddingFacial).filter_by(usuario_id=u.id).first()
    if emb:
        emb.embedding_cifrado = blob  # recadastro substitui o anterior
    else:
        db.add(m.EmbeddingFacial(usuario_id=u.id, embedding_cifrado=blob))
    db.commit()
    return {"status": "cadastrada"}

@router.get("/status")
def status(u: m.Usuario = Depends(usuario_atual), db: Session = Depends(get_db)):
    return {"cadastrada": db.query(m.EmbeddingFacial).filter_by(usuario_id=u.id).first() is not None}

@router.delete("", status_code=204)  # direito de exclusão (LGPD)
def excluir(u: m.Usuario = Depends(usuario_atual), db: Session = Depends(get_db)):
    db.query(m.EmbeddingFacial).filter_by(usuario_id=u.id).delete()
    db.commit()
