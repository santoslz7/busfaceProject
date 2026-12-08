from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session
from ..core.database import get_db
from .. import models
from ..core.security import hash_senha, verifica_senha, cria_token, usuario_atual

router = APIRouter(prefix="/auth", tags=["auth"])

class CadastroIn(BaseModel):
    nome: str
    cpf: str
    telefone: str
    email: EmailStr
    senha: str
    consentimento_biometria: bool

class LoginIn(BaseModel):
    email: EmailStr
    senha: str

@router.post("/cadastro", status_code=201)
def cadastro(d: CadastroIn, db: Session = Depends(get_db)):
    if not d.consentimento_biometria:
        raise HTTPException(400, "Consentimento para biometria facial é obrigatório")
    if db.query(models.Usuario).filter((models.Usuario.email == d.email) |
                                       (models.Usuario.cpf == d.cpf)).first():
        raise HTTPException(409, "E-mail ou CPF já cadastrado")
    u = models.Usuario(nome=d.nome, cpf=d.cpf, telefone=d.telefone,
                       email=d.email, senha_hash=hash_senha(d.senha))
    db.add(u); db.flush()
    db.add(models.Consentimento(usuario_id=u.id, aceito=True))
    db.commit()
    return {"id": u.id}

@router.post("/login")
def login(d: LoginIn, db: Session = Depends(get_db)):
    u = db.query(models.Usuario).filter_by(email=d.email).first()
    if not u or not verifica_senha(d.senha, u.senha_hash):
        raise HTTPException(401, "Credenciais inválidas")
    return {"access_token": cria_token(u.id), "token_type": "bearer"}

@router.get("/me")
def me(u: models.Usuario = Depends(usuario_atual)):
    return {"id": u.id, "nome": u.nome, "email": u.email, "admin": u.is_admin}
