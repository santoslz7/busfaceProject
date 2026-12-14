import os
os.environ["DATABASE_URL"] = "sqlite:///./test_busface.db"
if os.path.exists("test_busface.db"):
    os.remove("test_busface.db")
from cryptography.fernet import Fernet
os.environ["FACE_KEY"] = Fernet.generate_key().decode()
os.environ["PAGAMENTO_MODO"] = "simulado"  # testes não dependem do .env
