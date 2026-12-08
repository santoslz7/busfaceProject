# Uso: python criar_admin.py email@x.com  (promove um usuário já cadastrado a admin)
import sys
from app.core.database import SessionLocal
from app.models import Usuario
db = SessionLocal()
u = db.query(Usuario).filter_by(email=sys.argv[1]).first()
if not u: sys.exit("Usuário não encontrado")
u.is_admin = True; db.commit(); print("OK, admin:", u.nome)
