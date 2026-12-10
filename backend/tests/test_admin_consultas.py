from datetime import datetime, timedelta
from fastapi.testclient import TestClient
from app.main import app
from app.core.database import SessionLocal
from app.core.security import hash_senha
from app import models as m

c = TestClient(app); db = SessionLocal()

def usuario(nome, email, cpf, admin=False):
    u = m.Usuario(nome=nome, cpf=cpf, telefone="1", email=email, senha_hash=hash_senha("1"), is_admin=admin)
    db.add(u); db.commit()
    tok = c.post("/auth/login", json={"email": email, "senha": "1"}).json()["access_token"]
    return u, {"Authorization": f"Bearer {tok}"}

def test_consultas_relatorios_e_bloqueio():
    adm, ha = usuario("Admin", "cadm@x.com", "c0", admin=True)
    u1, h1 = usuario("Ana", "c1@x.com", "c1"); u2, _ = usuario("Bia", "c2@x.com", "c2")
    o = m.Onibus(placa="CON1A11", capacidade=10, device_token="tok-consultas"); r = m.Rota(origem="Sal", destino="Fsa")
    db.add_all([o, r]); db.flush()
    v = m.Viagem(rota_id=r.id, onibus_id=o.id, partida=datetime.now() + timedelta(hours=1), preco=50)
    db.add(v); db.flush()
    p1 = m.Passagem(viagem_id=v.id, usuario_id=u1.id, assento=1, status="utilizada")
    p2 = m.Passagem(viagem_id=v.id, usuario_id=u2.id, assento=2)
    db.add_all([p1, p2]); db.flush()
    db.add(m.Embarque(passagem_id=p1.id, metodo="facial"))
    db.add_all([m.TentativaNegada(viagem_id=v.id, usuario_id=u2.id, motivo="sem_passagem"),
                m.TentativaNegada(viagem_id=v.id, motivo="nao_reconhecido")])
    db.commit()

    # só admin
    for rota in ("/admin/passageiros", "/admin/passagens", "/admin/embarques", "/admin/negadas",
                 "/admin/relatorios/vendas", "/admin/relatorios/ocupacao"):
        assert c.get(rota, headers=h1).status_code == 403

    ps = c.get("/admin/passageiros", headers=ha, params={"q": "Ana"}).json()
    assert len(ps) == 1 and ps[0]["nome"] == "Ana" and "senha_hash" not in ps[0]

    assert len(c.get("/admin/passagens", headers=ha, params={"viagem_id": v.id}).json()) == 2
    assert len(c.get("/admin/passagens", headers=ha, params={"viagem_id": v.id, "status": "valida"}).json()) == 1
    emb = c.get("/admin/embarques", headers=ha, params={"viagem_id": v.id}).json()
    assert len(emb) == 1 and emb[0]["passageiro"] == "Ana" and emb[0]["metodo"] == "facial"
    neg = c.get("/admin/negadas", headers=ha, params={"viagem_id": v.id}).json()
    assert sorted(n["motivo"] for n in neg) == ["nao_reconhecido", "sem_passagem"]
    assert any(n["passageiro"] is None for n in neg)

    hoje = datetime.now().date().isoformat()
    vd = c.get("/admin/relatorios/vendas", headers=ha, params={"de": hoje, "ate": hoje}).json()
    assert vd["total_passagens"] >= 2 and vd["receita"] >= 100
    assert any(x["origem"] == "Sal" and x["passagens"] == 2 for x in vd["por_rota"])

    def linha():
        rel = c.get("/admin/relatorios/ocupacao", headers=ha).json()
        return next(x for x in rel["viagens"] if x["viagem_id"] == v.id)
    l = linha()
    assert (l["capacidade"], l["vendidas"], l["embarcados"], l["ocupacao_pct"]) == (10, 2, 1, 20.0)

    # bloqueio de assento
    assert c.post(f"/admin/viagens/{v.id}/assentos/3/bloquear", headers=ha).status_code == 201
    assert c.post(f"/admin/viagens/{v.id}/assentos/3/bloquear", headers=ha).status_code == 409   # já bloqueado
    assert c.post(f"/admin/viagens/{v.id}/assentos/1/bloquear", headers=ha).status_code == 409   # vendido
    assert c.post(f"/admin/viagens/{v.id}/assentos/99/bloquear", headers=ha).status_code == 400
    mapa = c.get(f"/viagens/{v.id}/assentos").json()
    assert next(a for a in mapa if a["numero"] == 3)["ocupado"] is True
    l = linha(); assert l["vendidas"] == 2 and l["bloqueados"] == 1        # bloqueio não é venda
    assert len(c.get("/admin/passagens", headers=ha, params={"viagem_id": v.id}).json()) == 2
    assert c.get("/passagens/minhas", headers=ha).json() == []              # não aparece p/ o admin
    assert c.delete(f"/admin/viagens/{v.id}/assentos/3/bloquear", headers=ha).status_code == 204
    assert c.delete(f"/admin/viagens/{v.id}/assentos/3/bloquear", headers=ha).status_code == 404
    assert next(a for a in c.get(f"/viagens/{v.id}/assentos").json() if a["numero"] == 3)["ocupado"] is False
