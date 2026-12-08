"""Cifragem dos embeddings faciais (Fernet = AES + autenticação)."""
import numpy as np
from cryptography.fernet import Fernet
from .config import FACE_KEY

def _fernet() -> Fernet:
    if not FACE_KEY:
        raise RuntimeError("FACE_KEY não configurada no .env")
    return Fernet(FACE_KEY.encode())

def cifrar_embedding(vetor) -> bytes:
    return _fernet().encrypt(np.asarray(vetor, dtype=np.float32).tobytes())

def decifrar_embedding(blob: bytes) -> np.ndarray:
    return np.frombuffer(_fernet().decrypt(blob), dtype=np.float32)
