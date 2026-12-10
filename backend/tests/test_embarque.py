from datetime import datetime, timedelta
import numpy as np
from fastapi import HTTPException
from fastapi.testclient import TestClient
from app.main import app
from app.core.database import SessionLocal
from app.core.crypto import cifrar_embedding
from app.core.security import hash_senha
from app import models as m

c = TestClient(app); db = SessionLocal()
rng = np.random.default_rng(1)
V = {n: rng.standard_normal(512).astype("float32") for n in "ABCD"}   # 4 "rostos" distintos
atual = {"v": None}

def usuario(nome, email, cpf, rosto=None, admin=False):
    u = m.Usuario(nome=nome, cpf=cpf, telefone="1", email=email, senha_hash=hash_senha("1"), is_admin=admin)
    db.add(u); db.flush()
    if rosto is not None:
        db.add(m.EmbeddingFacial(usuario_id=u.id, embedding_cifrado=cifrar_embedding(V[rosto])))
    db.commit(); return u

def ruido(v): return v + 0.05 * rng.standard_normal(512).astype("float32")

def cenario():
    o = m.Onibus(placa="EMB1A11", capacidade=40, device_token="tok-embarque"); r = m.Rota(origem="S", destino="F")
    db.add_all([o, r]); db.flush()
    v = m.Viagem(rota_id=r.id, onibus_id=o.id, partida=datetime.now() + timedelta(minutes=30), preco=10)
    db.add(v); db.commit(); return v

def valida(monkeypatch, vetor):
    async def falso(_):
        if vetor == "sem_rosto": raise HTTPException(422, "nenhum_rosto")
        if vetor == "fora": raise HTTPException(503, "fora")
        return ruido(V[vetor])
    monkeypatch.setattr("app.embarque.router.extrair_embedding", falso)
    return c.post("/embarque/validar", headers={"X-Device-Token": "tok-embarque"},
                  files={"imagem": ("f.jpg", b"x", "image/jpeg")}).json()

def test_fluxo_completo(monkeypatch):
    v = cenario()
    a = usuario("Ana", "ea@x.com", "e1", "A"); b = usuario("Bia", "eb@x.com", "e2", "B")
    d = usuario("Dan", "ed@x.com", "e4", "D")
    pa = m.Passagem(viagem_id=v.id, usuario_id=a.id, assento=1)
    pd = m.Passagem(viagem_id=v.id, usuario_id=d.id, assento=2)
    db.add_all([pa, pd]); db.commit()

    r = valida(monkeypatch, "A")                     # reconhecida + passagem válida
    assert r["liberar"] and r["nome"] == "Ana" and r["assento"] == 1
    db.expire_all(); assert db.get(m.Passagem, pa.id).status == "utilizada"
    assert db.query(m.Embarque).filter_by(passagem_id=pa.id).count() == 1

    assert valida(monkeypatch, "A")["motivo"] == "ja_utilizada"       # reuso
    r = valida(monkeypatch, "B")                                       # cadastrada, sem passagem
    assert (r["liberar"], r["motivo"], r["nome"]) == (False, "sem_passagem", "Bia")
    assert valida(monkeypatch, "C")["motivo"] == "nao_reconhecido"     # rosto desconhecido
    assert valida(monkeypatch, "sem_rosto")["motivo"] == "nao_reconhecido"
    assert valida(monkeypatch, "fora")["motivo"] == "servico_indisponivel"

    negadas = [t.motivo for t in db.query(m.TentativaNegada).filter_by(viagem_id=v.id)]
    assert sorted(negadas) == ["ja_utilizada", "nao_reconhecido", "nao_reconhecido", "sem_passagem"]

    # embarque manual (admin)
    usuario("Adm", "eadm@x.com", "e9", admin=True)
    h = {"Authorization": "Bearer " + c.post("/auth/login", json={"email": "eadm@x.com", "senha": "1"}).json()["access_token"]}
    assert c.post("/embarque/manual", headers=h, json={"passagem_id": pd.id}).status_code == 201
    assert c.post("/embarque/manual", headers=h, json={"passagem_id": pd.id}).status_code == 409
    assert db.query(m.Embarque).filter_by(passagem_id=pd.id).first().metodo == "manual"

def test_token_invalido_e_sem_viagem():
    r = c.post("/embarque/validar", headers={"X-Device-Token": "errado"}, files={"imagem": ("f.jpg", b"x", "image/jpeg")})
    assert r.status_code == 401
    db.add(m.Onibus(placa="SEM1V11", capacidade=10, device_token="tok-sem-viagem")); db.commit()
    r = c.post("/embarque/validar", headers={"X-Device-Token": "tok-sem-viagem"}, files={"imagem": ("f.jpg", b"x", "image/jpeg")})
    assert r.json()["motivo"] == "sem_viagem"
