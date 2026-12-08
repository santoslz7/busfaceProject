# BusFace - venda de passagens com reconhecimento facial (projeto acadêmico)

```
ESP32-CAM -> backend (FastAPI) -> face_service (InsightFace)
Web (passageiro/admin) -> backend -> banco (SQLite -> PostgreSQL)
```
| Pasta | O que é | Dev |
|---|---|---|
| backend/ | API, regras, banco, LGPD | A |
| face_service/ | extrai embedding facial | Danilo |
| firmware/esp32cam/ | câmera + LED (simula trava) | a definir |
| web/ | app do passageiro + painel admin | a definir |
| docs/ | contrato da API | todos |

## Rodar o backend
```
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1        # Windows
python -m pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload     # docs em http://127.0.0.1:8000/docs
python -m pytest                  # testes
```
Virar admin: `python criar_admin.py seu@email.com`

## Rodar o face_service
```
cd face_service
python -m venv .venv && .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
uvicorn main:app --port 8001 --reload
```
