import numpy as np

def similaridade(a, b) -> float:
    """Similaridade de cosseno entre dois embeddings (-1 a 1)."""
    a, b = np.asarray(a, dtype=np.float32), np.asarray(b, dtype=np.float32)
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))

def melhor_match(emb, candidatos: dict, limiar: float):
    """candidatos: {usuario_id: embedding}. Retorna (usuario_id, score) ou (None, 0.0)."""
    melhor, score = None, -1.0
    for uid, e in candidatos.items():
        s = similaridade(emb, e)
        if s > score:
            melhor, score = uid, s
    return (melhor, score) if score >= limiar else (None, 0.0)
