import os
from dotenv import load_dotenv
load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./busface.db")
JWT_SECRET = os.getenv("JWT_SECRET", "troque-esta-chave")
FACE_KEY = os.getenv("FACE_KEY", "")  # chave Fernet p/ cifrar embeddings
FACE_SERVICE_URL = os.getenv("FACE_SERVICE_URL", "http://localhost:8001")
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
FACE_THRESHOLD = float(os.getenv("FACE_THRESHOLD", "0.45"))  # limiar de similaridade (calibrar com o Danilo)

# Pagamento
PAGAMENTO_MODO = os.getenv("PAGAMENTO_MODO", "simulado")  # simulado | mercadopago
MP_ACCESS_TOKEN = os.getenv("MP_ACCESS_TOKEN", "")
MP_USAR_SANDBOX = os.getenv("MP_USAR_SANDBOX", "false").lower() == "true"
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173")
RESERVA_MIN = int(os.getenv("RESERVA_MIN", "15"))  # minutos de reserva do assento até pagar
