"""Cliente mínimo do Mercado Pago (Checkout Pro - API de Preferências)."""
import httpx
from ..core import config

API = "https://api.mercadopago.com"

class MPErro(Exception):
    pass

def _headers() -> dict:
    if not config.MP_ACCESS_TOKEN:
        raise MPErro("MP_ACCESS_TOKEN não configurado")
    return {"Authorization": f"Bearer {config.MP_ACCESS_TOKEN}"}

def criar_preferencia(referencia: str, titulo: str, valor: float) -> dict:
    retorno = f"{config.FRONTEND_URL}/pagamento/retorno"
    corpo = {
        "items": [{"id": referencia, "title": titulo, "quantity": 1,
                   "unit_price": float(valor), "currency_id": "BRL"}],
        "external_reference": referencia,
        "back_urls": {"success": retorno, "failure": retorno, "pending": retorno},
    }
    try:
        r = httpx.post(f"{API}/checkout/preferences", json=corpo, headers=_headers(), timeout=20)
    except httpx.HTTPError as e:
        raise MPErro(str(e))
    if r.status_code not in (200, 201):
        raise MPErro(f"Mercado Pago respondeu {r.status_code}")
    d = r.json()
    ponto = d.get("sandbox_init_point") if config.MP_USAR_SANDBOX else d.get("init_point")
    return {"preference_id": d["id"], "init_point": ponto or d.get("init_point")}

def buscar_pagamento_aprovado(referencia: str):
    """Procura no Mercado Pago um pagamento APROVADO com essa referência. None se não houver."""
    try:
        r = httpx.get(f"{API}/v1/payments/search", headers=_headers(), timeout=20,
                      params={"external_reference": referencia, "sort": "date_created", "criteria": "desc"})
    except httpx.HTTPError as e:
        raise MPErro(str(e))
    if r.status_code != 200:
        raise MPErro(f"Mercado Pago respondeu {r.status_code}")
    for p in r.json().get("results", []):
        if p.get("status") == "approved":
            return p
    return None
