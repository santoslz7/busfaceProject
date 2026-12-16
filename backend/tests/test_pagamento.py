from datetime import datetime, timedelta
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.core import config
from app.core.database import SessionLocal
from app.core.security import hash_senha
from app import models as m

c = TestClient(app); db = SessionLocal()

class Resp:
    def __init__(self, status, dados): self.status_code, self._d = status, dados
    def json(self): return self._d

@pytest.fixture
def mp(monkeypatch):
    est = {"refs": [], "corpos": [], "pagos": {}, "falha": False}
    monkeypatch.setattr(config, "PAGAMENTO_MODO", "mercadopago")
    monkeypatch.setattr(config, "MP_ACCESS_TOKEN", "TOKEN-DE-TESTE")
    def post(url, json=None, headers=None, timeout=None):          # simula POST /checkout/preferences
        if est["falha"]: return Resp(400, {"message": "erro"})
        est["corpos"].append(json); est["refs"].append(json["external_reference"])
        n = len(est["refs"])
        return Resp(201, {"id": f"pref-{n}", "init_point": f"https://mp.test/pay/{n}",
                          "sandbox_init_point": f"https://sb.mp.test/pay/{n}"})
    def get(url, params=None, headers=None, timeout=None):         # simula GET /v1/payments/search
        return Resp(200, {"results": est["pagos"].get(params["external_reference"], [])})
    monkeypatch.setattr("app.pagamentos.mercadopago.httpx.post", post)
    monkeypatch.setattr("app.pagamentos.mercadopago.httpx.get", get)
    return est

def usuario(email, cpf):
    u = m.Usuario(nome=email, cpf=cpf, telefone="1", email=email, senha_hash=hash_senha("1"))
    db.add(u); db.flush()
    db.add(m.EmbeddingFacial(usuario_id=u.id, embedding_cifrado=b"x")); db.commit()
    tok = c.post("/auth/login", json={"email": email, "senha": "1"}).json()["access_token"]
    return {"Authorization": f"Bearer {tok}"}

def viagem(placa, preco=40.0):
    o = m.Onibus(placa=placa, capacidade=5, device_token="tok-" + placa); r = m.Rota(origem="Sal", destino="Fsa")
    db.add_all([o, r]); db.flush()
    v = m.Viagem(rota_id=r.id, onibus_id=o.id, partida=datetime.now() + timedelta(days=1), preco=preco)
    db.add(v); db.commit(); return v

def pago(valor, pid=111): return [{"id": pid, "status": "approved", "transaction_amount": valor, "currency_id": "BRL"}]
def comprar(h, v, assento): return c.post("/passagens", headers=h, json={"viagem_id": v.id, "assento": assento})
def ocupado(v, n): return next(x for x in c.get(f"/viagens/{v.id}/assentos").json() if x["numero"] == n)["ocupado"]

def test_compra_e_confirmacao(mp):
    v = viagem("PAG1A11"); a, b = usuario("pa@x.com", "p1"), usuario("pb@x.com", "p2")
    r = comprar(a, v, 1); assert r.status_code == 201
    d = r.json()
    assert d["status"] == "pendente" and d["valor"] == 40.0 and d["pagamento_url"] == "https://mp.test/pay/1"
    corpo = mp["corpos"][0]
    assert corpo["items"][0]["unit_price"] == 40.0 and corpo["external_reference"].startswith("bf-")
    assert corpo["back_urls"]["success"] == config.FRONTEND_URL + "/pagamento/retorno"
    assert corpo["expires"] is True and corpo["expiration_date_to"] > corpo["expiration_date_from"]
    assert corpo["expiration_date_to"].endswith(".000+00:00")
    assert comprar(b, v, 1).status_code == 409                       # assento reservado
    assert ocupado(v, 1)
    minha = c.get("/passagens/minhas", headers=a).json()[0]
    assert minha["status"] == "pendente" and minha["pagamento_url"] == "https://mp.test/pay/1"

    ver = f"/passagens/{d['passagem_id']}/verificar-pagamento"
    assert c.post(ver, headers=a).json() == {"status": "pendente"}   # ainda não pagou
    assert c.post(ver, headers=b).status_code == 404                 # não é a passagem dele
    mp["pagos"][mp["refs"][0]] = pago(1.0)
    assert c.post(ver, headers=a).status_code == 409                 # valor divergente
    mp["pagos"][mp["refs"][0]] = pago(40.0)
    assert c.post(ver, headers=a).json() == {"status": "valida"}
    assert c.post(ver, headers=a).json() == {"status": "valida"}     # idempotente
    db.expire_all()
    assert db.get(m.Passagem, d["passagem_id"]).status == "valida"

def test_reserva_expira(mp):
    v = viagem("PAG2B22"); a, b = usuario("pc@x.com", "p3"), usuario("pd@x.com", "p4")
    def envelhecer(pid):
        p = db.get(m.Passagem, pid); p.criado_em = datetime.utcnow() - timedelta(minutes=config.RESERVA_MIN + 5); db.commit()

    pid = comprar(a, v, 2).json()["passagem_id"]; envelhecer(pid)
    assert ocupado(v, 2) is False                                    # venceu sem pagar: libera
    db.expire_all(); assert db.get(m.Passagem, pid) is None
    assert comprar(b, v, 2).status_code == 201                       # outro passageiro consegue

    pid3 = comprar(a, v, 3).json()["passagem_id"]; ref = mp["refs"][-1]
    envelhecer(pid3); mp["pagos"][ref] = pago(40.0, 222)                  # venceu, mas foi pago
    assert ocupado(v, 3) is True
    db.expire_all(); assert db.get(m.Passagem, pid3).status == "valida"

def test_falha_no_mercado_pago(mp):
    v = viagem("PAG3C33"); a = usuario("pe@x.com", "p5")
    mp["falha"] = True
    assert comprar(a, v, 1).status_code == 502
    mp["falha"] = False
    assert comprar(a, v, 1).status_code == 201                       # reserva foi desfeita
