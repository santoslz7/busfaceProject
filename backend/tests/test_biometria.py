from datetime import datetime, timedelta
import numpy as np
from fastapi.testclient import TestClient
from app.main import app
from app.core.database import SessionLocal
from app.core.crypto import decifrar_embedding
from app import models as m

c = TestClient(app); db = SessionLocal()
VETOR = list(np.random.rand(512).astype("float32"))

def test_cadastro_facial_libera_compra(monkeypatch):
    async def falso(_): return VETOR            # simula o face_service
    monkeypatch.setattr("app.biometria.router.extrair_embedding", falso)

    c.post("/auth/cadastro", json=dict(nome="B", cpf="777", telefone="1", email="bio@x.com", senha="1", consentimento_biometria=True))
    h = {"Authorization": "Bearer " + c.post("/auth/login", json={"email": "bio@x.com", "senha": "1"}).json()["access_token"]}
    assert c.get("/biometria/status", headers=h).json() == {"cadastrada": False}

    r = c.post("/biometria/cadastro", headers=h, files={"foto": ("f.jpg", b"fake-bytes", "image/jpeg")})
    assert r.status_code == 201
    assert c.get("/biometria/status", headers=h).json() == {"cadastrada": True}

    # o que está no banco é cifrado e decifra para o vetor original
    uid = db.query(m.Usuario).filter_by(email="bio@x.com").first().id
    blob = db.query(m.EmbeddingFacial).filter_by(usuario_id=uid).first().embedding_cifrado
    assert blob != np.asarray(VETOR, dtype="float32").tobytes()
    assert np.allclose(decifrar_embedding(blob), VETOR)

    # recadastro substitui (continua 1 registro)
    c.post("/biometria/cadastro", headers=h, files={"foto": ("f.jpg", b"x", "image/jpeg")})
    assert db.query(m.EmbeddingFacial).filter_by(usuario_id=uid).count() == 1

    # exclusão LGPD
    assert c.delete("/biometria", headers=h).status_code == 204
    assert c.get("/biometria/status", headers=h).json() == {"cadastrada": False}

def test_rosto_invalido_repassa_erro(monkeypatch):
    from fastapi import HTTPException
    async def sem_rosto(_): raise HTTPException(422, "nenhum_rosto")
    monkeypatch.setattr("app.biometria.router.extrair_embedding", sem_rosto)
    c.post("/auth/cadastro", json=dict(nome="C", cpf="778", telefone="1", email="bio2@x.com", senha="1", consentimento_biometria=True))
    h = {"Authorization": "Bearer " + c.post("/auth/login", json={"email": "bio2@x.com", "senha": "1"}).json()["access_token"]}
    r = c.post("/biometria/cadastro", headers=h, files={"foto": ("f.jpg", b"x", "image/jpeg")})
    assert r.status_code == 422 and r.json()["detail"] == "nenhum_rosto"

def test_face_service_fora_do_ar():
    c.post("/auth/cadastro", json=dict(nome="D", cpf="779", telefone="1", email="bio3@x.com", senha="1", consentimento_biometria=True))
    h = {"Authorization": "Bearer " + c.post("/auth/login", json={"email": "bio3@x.com", "senha": "1"}).json()["access_token"]}
    r = c.post("/biometria/cadastro", headers=h, files={"foto": ("f.jpg", b"x", "image/jpeg")})
    assert r.status_code == 503   # sem face_service rodando
