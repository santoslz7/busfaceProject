# Fluxo de trabalho (Git)

- `main` protegida: só entra via **Pull Request com 1 aprovação**.
- Uma branch por tarefa: `feat/backend-embarque`, `feat/web-login`, `fix/...`.
- Commits curtos: `feat: ...`, `fix: ...`, `docs: ...`.
- Antes de abrir PR: `git pull origin main` na sua branch e rodar os testes.
- Cada dev mexe na sua pasta. Mudança em pasta alheia: avisar no PR.
- Mudou um endpoint? Atualize `docs/CONTRATO_API.md` no mesmo PR.
- **Nunca** commitar `.env`, senhas, Wi-Fi do firmware ou fotos de rostos.

## Responsáveis
| Pasta | Dev |
|---|---|
| `backend/` | Leanderson |
| `face_service/`, `firmware/` | Danilo |
| `web/` | Neto |
