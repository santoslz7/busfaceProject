# Contrato da API (fonte da verdade: http://localhost:8000/docs)

Autenticação: header `Authorization: Bearer <token>` (JWT do `/auth/login`).

## Backend (Dev A) - http://localhost:8000
| Método | Rota | Quem usa | Status |
|---|---|---|---|
| POST | /auth/cadastro | Web | pronto |
| POST | /auth/login | Web | pronto |
| GET | /auth/me | Web | pronto |
| GET | /viagens?origem=&destino=&data=YYYY-MM-DD | Web | pronto |
| GET | /viagens/{id}/assentos | Web | pronto |
| POST | /passagens `{viagem_id, assento}` | Web | pronto |
| GET | /passagens/minhas | Web | pronto |
| CRUD | /admin/onibus, /motoristas, /rotas, /viagens | Web (admin) | pronto |
| POST | /biometria/cadastro (multipart `foto`) | Web | pronto |
| GET | /biometria/status | Web | pronto |
| DELETE | /biometria (exclui o rosto, LGPD) | Web | pronto |
| POST | /embarque/validar (multipart `imagem`, header `X-Device-Token`) | ESP32 | pronto |
| POST | /embarque/manual `{passagem_id}` (admin) | Web | pronto |
| GET | /admin/passageiros?q= | Web (admin) | pronto |
| GET | /admin/passagens?viagem_id=&status= | Web (admin) | pronto |
| GET | /admin/embarques?viagem_id= | Web (admin) | pronto |
| GET | /admin/negadas?viagem_id= | Web (admin) | pronto |
| GET | /admin/relatorios/vendas?de=&ate= (AAAA-MM-DD) | Web (admin) | pronto |
| GET | /admin/relatorios/ocupacao?de=&ate= | Web (admin) | pronto |
| POST/DELETE | /admin/viagens/{id}/assentos/{n}/bloquear | Web (admin) | pronto |

## Face service (Dev B) - http://localhost:8001 (só o backend chama)
- `POST /embedding` (multipart `imagem`)
  - 200: `{"embedding": [512 floats], "qualidade": 0.0-1.0}`
  - 422: `{"erro": "nenhum_rosto" | "varios_rostos" | "baixa_qualidade" | "imagem_invalida"}`
- `GET /health` -> `{"ok": true}`
- Stateless: não guarda imagem nem embedding.

## ESP32-CAM <-> Backend
`POST /embarque/validar`, JPEG em multipart (`imagem`) + header `X-Device-Token`.
Resposta 200: `{"liberar": true|false, "motivo": "ok"|"sem_passagem"|"ja_utilizada"|"nao_reconhecido"|"sem_viagem"|"servico_indisponivel"|"falha_camera", "nome": "..."}`
Firmware: se `liberar=true`, acende o LED (GPIO 4) por 3 s simulando a trava. Se sem rede/erro: sinaliza falha -> validação manual.

## Fluxo de validação (Dev A implementa)
1. Identifica o ônibus pelo token e acha a viagem em andamento.
2. Envia a imagem ao face_service e recebe o embedding.
3. Compara (cosseno) com os embeddings decifrados dos portadores de passagem dessa viagem.
4. Sem match: compara com os demais cadastrados para distinguir `sem_passagem` de `nao_reconhecido`.
5. Passagem `valida` -> cria `embarques`, marca `utilizada`, responde liberar. Senão, grava em `tentativas_negadas`.

## Respostas do admin (todas exigem admin; 403 se não for)
- `/admin/passageiros` -> `[{id, nome, cpf, telefone, email, biometria (bool), criado_em}]`
- `/admin/passagens` -> `[{id, viagem_id, passageiro, cpf, origem, destino, partida, assento, status, valor, comprada_em}]` (status: valida | utilizada | cancelada)
- `/admin/embarques` -> `[{id, viagem_id, passagem_id, passageiro, assento, metodo (facial|manual), data, origem, destino, partida}]`
- `/admin/negadas` -> `[{id, viagem_id, passageiro (nulo se rosto desconhecido), motivo, data, origem, destino}]`
- `/admin/relatorios/vendas` -> `{total_passagens, receita, por_rota: [{origem, destino, passagens, receita}], por_dia: [{data, passagens, receita}]}`
- `/admin/relatorios/ocupacao` -> `{media_ocupacao_pct, viagens: [{viagem_id, origem, destino, partida, onibus, capacidade, vendidas, bloqueados, embarcados, ocupacao_pct}]}`
- `POST /admin/viagens/{id}/assentos/{n}/bloquear` -> 201 (409 se ocupado); `DELETE` mesma rota -> 204 libera. Assento bloqueado aparece como `ocupado` no mapa e não conta como venda.
