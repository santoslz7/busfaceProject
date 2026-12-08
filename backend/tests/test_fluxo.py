from datetime import datetime, timedelta
from fastapi.testclient import TestClient
from app.main import app
from app.core.database import SessionLocal
from app import models as m

c = TestClient(app); db = SessionLocal()

def user(email, cpf, face=True, admin=False):
    c.post("/auth/cadastro", json=dict(nome="U", cpf=cpf, telefone="1", email=email, senha="1", consentimento_biometria=True))
    u = db.query(m.Usuario).filter_by(email=email).first()
    u.is_admin = admin
    if face and not db.query(m.EmbeddingFacial).filter_by(usuario_id=u.id).first():
        db.add(m.EmbeddingFacial(usuario_id=u.id, embedding_cifrado=b"x"))
    db.commit()
    tok = c.post("/auth/login", json={"email": email, "senha": "1"}).json()["access_token"]
    return {"Authorization": f"Bearer {tok}"}

def test_cadastro_exige_consentimento():
    d = dict(nome="U", cpf="9", telefone="1", email="z@x.com", senha="1", consentimento_biometria=False)
    assert c.post("/auth/cadastro", json=d).status_code == 400

def test_admin_protegido_e_crud():
    comum, adm = user("a@x.com", "1"), user("b@x.com", "2", admin=True)
    assert c.get("/admin/onibus", headers=comum).status_code == 403
    r = c.post("/admin/onibus", headers=adm, json=dict(placa="AAA1A11", capacidade=40))
    assert r.status_code == 201 and r.json()["device_token"]

def test_busca_e_compra():
    adm = user("adm2@x.com", "20", admin=True)
    a, b = user("p1@x.com", "31"), user("p2@x.com", "32")
    semface = user("p3@x.com", "33", face=False)
    o = c.post("/admin/onibus", headers=adm, json=dict(placa="BBB2B22", capacidade=3)).json()
    r = c.post("/admin/rotas", headers=adm, json=dict(origem="Salvador", destino="Feira")).json()
    amanha = datetime.now() + timedelta(days=1)
    v = c.post("/admin/viagens", headers=adm, json=dict(rota_id=r["id"], onibus_id=o["id"], partida=amanha.isoformat(), preco=40)).json()
    busca = c.get("/viagens", params=dict(origem="salv", destino="feira", data=amanha.date())).json()
    assert busca[0]["assentos_livres"] == 3
    assert c.post("/passagens", headers=semface, json=dict(viagem_id=v["id"], assento=1)).status_code == 403
    assert c.post("/passagens", headers=a, json=dict(viagem_id=v["id"], assento=1)).status_code == 201
    assert c.post("/passagens", headers=b, json=dict(viagem_id=v["id"], assento=1)).status_code == 409
    assert c.post("/passagens", headers=b, json=dict(viagem_id=v["id"], assento=9)).status_code == 400
    assert c.get("/passagens/minhas", headers=a).json()[0]["status"] == "valida"
