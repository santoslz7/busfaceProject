"""Cliente HTTP do face_service (Danilo). Só o backend chama esse serviço."""
import httpx
from fastapi import HTTPException
from .config import FACE_SERVICE_URL

async def extrair_embedding(conteudo: bytes) -> list[float]:
    try:
        async with httpx.AsyncClient(timeout=15) as c:
            r = await c.post(f"{FACE_SERVICE_URL}/embedding",
                             files={"imagem": ("foto.jpg", conteudo, "image/jpeg")})
    except httpx.HTTPError:
        raise HTTPException(503, "Serviço de reconhecimento facial indisponível")
    if r.status_code == 422:
        raise HTTPException(422, r.json().get("erro", "rosto_invalido"))
    if r.status_code != 200:
        raise HTTPException(502, "Falha no serviço de reconhecimento facial")
    return r.json()["embedding"]
