from datetime import datetime, timedelta
import bcrypt, jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from .database import get_db
from ..models import Usuario

from .config import JWT_SECRET as SECRET
ALGO = "HS256"
bearer = HTTPBearer()

def hash_senha(s: str) -> str:
    return bcrypt.hashpw(s.encode(), bcrypt.gensalt()).decode()

def verifica_senha(s: str, h: str) -> bool:
    return bcrypt.checkpw(s.encode(), h.encode())

def cria_token(uid: int) -> str:
    exp = datetime.utcnow() + timedelta(hours=12)
    return jwt.encode({"sub": str(uid), "exp": exp}, SECRET, ALGO)

def usuario_atual(cred: HTTPAuthorizationCredentials = Depends(bearer),
                  db: Session = Depends(get_db)) -> Usuario:
    try:
        uid = int(jwt.decode(cred.credentials, SECRET, [ALGO])["sub"])
    except Exception:
        raise HTTPException(401, "Token inválido")
    u = db.get(Usuario, uid)
    if not u:
        raise HTTPException(401, "Usuário não encontrado")
    return u

def so_admin(u: Usuario = Depends(usuario_atual)) -> Usuario:
    if not u.is_admin:
        raise HTTPException(403, "Acesso restrito a administradores")
    return u
