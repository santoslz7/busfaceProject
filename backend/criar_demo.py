"""Cria/atualiza dados de demonstração. Pode rodar quantas vezes quiser.
Uso (na pasta backend): python criar_demo.py
"""
from datetime import datetime, timedelta
from app.core.database import Base, engine, SessionLocal
from app.core.security import hash_senha
from app import models as m

TOKEN = "demo-token-onibus-1"
Base.metadata.create_all(engine)
db = SessionLocal()

adm = db.query(m.Usuario).filter_by(email="admin@demo.com").first()
if not adm:
    adm = m.Usuario(nome="Admin Demo", cpf="00000000000", telefone="0", email="admin@demo.com",
                    senha_hash=hash_senha("admin123"), is_admin=True)
    db.add(adm)

onibus = db.query(m.Onibus).filter_by(placa="DEM0A01").first()
if not onibus:
    onibus = m.Onibus(placa="DEM0A01", modelo="Demo", capacidade=40, device_token=TOKEN)
    db.add(onibus)
rota = db.query(m.Rota).filter_by(origem="Salvador", destino="Feira de Santana").first()
if not rota:
    rota = m.Rota(origem="Salvador", destino="Feira de Santana"); db.add(rota)
mot = db.query(m.Motorista).filter_by(cnh="DEMO123").first()
if not mot:
    mot = m.Motorista(nome="Motorista Demo", cnh="DEMO123", telefone="0"); db.add(mot)
db.flush()

partida = datetime.now() + timedelta(minutes=30)   # dentro da janela de embarque (3 h)
v = db.query(m.Viagem).filter_by(onibus_id=onibus.id, status="agendada").first()
if v:
    v.partida = partida
else:
    v = m.Viagem(rota_id=rota.id, onibus_id=onibus.id, motorista_id=mot.id, partida=partida, preco=45.0)
    db.add(v)
db.commit()

print("Admin:        admin@demo.com / admin123")
print("Onibus id:   ", onibus.id, "| placa", onibus.placa)
print("Device token:", onibus.device_token)
print("Viagem id:   ", v.id, "| partida", v.partida.strftime("%d/%m %H:%M"))
