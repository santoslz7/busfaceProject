# TODO (Dev A, Dia 5): chamado pela ESP32-CAM. Ver fluxo em docs/CONTRATO_API.md
from fastapi import APIRouter, Header, UploadFile, File, HTTPException

router = APIRouter(prefix="/embarque", tags=["embarque"])

@router.post("/validar")
async def validar(imagem: UploadFile = File(...), x_device_token: str = Header(...)):
    raise HTTPException(501, "A implementar - ver docs/CONTRATO_API.md")
