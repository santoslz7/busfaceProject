# Uso: python test_local.py fotoA.jpg fotoB.jpg   (com o serviço rodando em :8001)
import sys
import numpy as np
import requests

def embedding(caminho):
    with open(caminho, "rb") as f:
        r = requests.post("http://localhost:8001/embedding", files={"imagem": f})
    if r.status_code != 200:
        sys.exit(f"{caminho}: {r.json()}")
    return np.array(r.json()["embedding"])

a, b = embedding(sys.argv[1]), embedding(sys.argv[2])
print("similaridade:", round(float(np.dot(a, b)), 4))
