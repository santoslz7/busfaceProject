# firmware/esp32cam (Danilo)
- Wi-Fi + captura JPEG -> `POST {BACKEND}/embarque/validar` (multipart `imagem`, header `X-Device-Token`).
- Interpretar JSON `{"liberar": bool, "motivo": "..."}`. `liberar=true` -> LED GPIO 4 por 3 s (simula trava).
- Falha de rede/câmera: piscar LED e sinalizar validação manual.
- Credenciais em `secrets.h` (ignorado pelo git). Contrato: `../../docs/CONTRATO_API.md`.
