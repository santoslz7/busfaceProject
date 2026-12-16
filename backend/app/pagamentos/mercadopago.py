"""Cliente mínimo do Mercado Pago (Checkout Pro - API de Preferências)."""
from datetime import datetime, timedelta, timezone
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
    agora = datetime.now(timezone.utc)
    fmt = lambda d: d.strftime("%Y-%m-%dT%H:%M:%S.000+00:00")  # ISO 8601 pedido pelo Mercado Pago
    corpo = {
        "items": [{"id": referencia, "title": titulo, "quantity": 1,
                   "unit_price": float(valor), "currency_id": "BRL"}],
        "external_reference": referencia,
        "back_urls": {"success": retorno, "failure": retorno, "pending": retorno},
        # o link de pagamento expira junto com a reserva do assento
        "expires": True,
        "expiration_date_from": fmt(agora - timedelta(minutes=1)),
        "expiration_date_to": fmt(agora + timedelta(minutes=config.RESERVA_MIN)),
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
