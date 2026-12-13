from datetime import datetime, timedelta
from fastapi.testclient import TestClient
from app.main import app
from app.core.database import SessionLocal
from app.core.security import hash_senha
from app import models as m

c = TestClient(app); db = SessionLocal()
HD = lambda t: {"X-Device-Token": t}

def login(nome, email, cpf, admin=False):
    db.add(m.Usuario(nome=nome, cpf=cpf, telefone="1", email=email, senha_hash=hash_senha("1"), is_admin=admin)); db.commit()
    return {"Authorization": "Bearer " + c.post("/auth/login", json={"email": email, "senha": "1"}).json()["access_token"]}

def onibus(token, placa, com_viagem=True):
    o = m.Onibus(placa=placa, capacidade=10, device_token=token); db.add(o); db.flush()
    v = None
    if com_viagem:
        r = m.Rota(origem="A", destino="B"); db.add(r); db.flush()
        v = m.Viagem(rota_id=r.id, onibus_id=o.id, partida=datetime.now() + timedelta(minutes=10), preco=1)
        db.add(v)
    db.commit(); return o, v

adm = login("Adm", "radm@x.com", "r0", admin=True)
pas = login("Pas", "rpas@x.com", "r1")

def test_gps():
    o, v = onibus("tok-gps", "GPS1A11"); onibus("tok-gps-sem", "GPS2B22", com_viagem=False)
    assert c.post("/gps", headers=HD("errado"), json={"latitude": 1, "longitude": 1}).status_code == 401
    assert c.post("/gps", headers=HD("tok-gps"), json={"latitude": 91, "longitude": 1}).status_code == 422
    assert c.post("/gps", headers=HD("tok-gps"), json={"latitude": -12.90, "longitude": -38.50, "velocidade": 40}).json()["viagem_id"] == v.id
    c.post("/gps", headers=HD("tok-gps"), json={"latitude": -12.91, "longitude": -38.51})
    r = c.get(f"/viagens/{v.id}/posicao", headers=pas).json()
    assert (r["latitude"], r["onibus"]) == (-12.91, "GPS1A11")
    assert c.get(f"/viagens/{v.id}/posicao").status_code in (401, 403)         # exige login
    assert c.get("/viagens/999999/posicao", headers=pas).status_code == 404
    assert c.post("/gps", headers=HD("tok-gps-sem"), json={"latitude": 1, "longitude": 1}).json()["viagem_id"] is None
    frota = c.get("/admin/posicoes", headers=adm).json()
    assert next(x for x in frota if x["onibus"] == "GPS1A11")["latitude"] == -12.91
    assert c.get("/admin/posicoes", headers=pas).status_code == 403

def test_paradas():
    o, v = onibus("tok-par", "PAR1A11"); onibus("tok-par-sem", "PAR2B22", com_viagem=False)
    assert c.post("/paradas", headers=HD("tok-par"), json={"latitude": 1, "longitude": 2}).status_code == 201
    assert c.post("/paradas", headers=HD("tok-par"), json={"latitude": 3, "longitude": 4, "obrigatoria": False, "descricao": "Banheiro"}).status_code == 201
    ps = c.get(f"/viagens/{v.id}/paradas", headers=pas).json()
    assert [(p["obrigatoria"], p["descricao"]) for p in ps] == [(True, None), (False, "Banheiro")]
    assert c.post("/paradas", headers=HD("tok-par-sem"), json={"latitude": 1, "longitude": 2}).status_code == 409

def test_panico():
    o, v = onibus("tok-pan", "PAN1A11"); onibus("tok-pan-sem", "PAN2B22", com_viagem=False)
    c.post("/gps", headers=HD("tok-pan"), json={"latitude": -12.5, "longitude": -38.5})
    a1 = c.post("/panico", headers=HD("tok-pan")).json()                       # sem corpo: usa o último GPS
    assert (a1["latitude"], a1["longitude"], a1["viagem_id"]) == (-12.5, -38.5, v.id)
    a2 = c.post("/panico", headers=HD("tok-pan"), json={"latitude": -10.0, "longitude": -40.0}).json()
    assert a2["latitude"] == -10.0
    assert c.post("/panico", headers=HD("tok-pan"), json={"latitude": -10.0}).status_code == 422
    assert c.post("/panico", headers=HD("tok-pan-sem")).status_code == 201     # sem viagem e sem GPS: ainda registra
    assert c.post("/panico", headers=HD("errado")).status_code == 401

    abertos = [a for a in c.get("/admin/alertas", headers=adm, params={"status": "aberto"}).json() if a["onibus"] == "PAN1A11"]
    assert len(abertos) == 2
    assert c.get("/admin/alertas", headers=pas).status_code == 403
    assert c.patch(f"/admin/alertas/{a1['alerta_id']}/resolver", headers=adm).json()["status"] == "resolvido"
    assert c.patch(f"/admin/alertas/{a1['alerta_id']}/resolver", headers=adm).status_code == 409
    abertos = [a for a in c.get("/admin/alertas", headers=adm, params={"status": "aberto"}).json() if a["onibus"] == "PAN1A11"]
    assert len(abertos) == 1
