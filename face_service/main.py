# Serviço STATELESS: só extrai o embedding do rosto. Não guarda nada, não conhece usuários.
# TODO (Dev B): implementar com InsightFace. Contrato em ../docs/CONTRATO_API.md
from fastapi import FastAPI, UploadFile, File, HTTPException

app = FastAPI(title="BusFace Face Service")

@app.get("/health")
def health():
    return {"ok": True}

@app.post("/embedding")
async def embedding(imagem: UploadFile = File(...)):
    raise HTTPException(501, "A implementar")
