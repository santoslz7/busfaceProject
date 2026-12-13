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
| POST | /passagens/{id}/verificar-pagamento | Web | pronto |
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
| POST | /gps `{latitude, longitude, velocidade?}` + header `X-Device-Token` | ESP32 | pronto |
| POST | /paradas `{latitude, longitude, obrigatoria?, descricao?}` + `X-Device-Token` | ESP32 | pronto |
| POST | /panico `{latitude?, longitude?}` (corpo opcional) + `X-Device-Token` | ESP32 | pronto |
| GET | /viagens/{id}/posicao | Web (logado) | pronto |
| GET | /viagens/{id}/paradas | Web (logado) | pronto |
| GET | /admin/posicoes | Web (admin) | pronto |
| GET | /admin/alertas?status=aberto\|resolvido | Web (admin) | pronto |
| PATCH | /admin/alertas/{id}/resolver | Web (admin) | pronto |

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

## Rastreamento (GPS, paradas, pânico)
**ESP32 -> backend** (todas com header `X-Device-Token`; token inválido = 401; JSON no corpo):
- `POST /gps` `{"latitude": -12.9, "longitude": -38.5, "velocidade": 40}` -> `201 {ok, viagem_id}`. O ônibus vem do token e a viagem é a ativa (janela de 3 h); `viagem_id` é `null` se não houver. Faixas: latitude -90..90, longitude -180..180 (422 se fora).
- `POST /paradas` `{"latitude", "longitude", "obrigatoria": true, "descricao": "..."}` -> `201 {id, viagem_id}`. `409` se o ônibus não tem viagem ativa.
- `POST /panico` corpo opcional `{"latitude", "longitude"}` (as duas juntas) -> `201 {alerta_id, latitude, longitude, viagem_id}`. Sem coordenadas, usa o último GPS do ônibus. O alerta é sempre registrado.

**Site:**
- `GET /viagens/{id}/posicao` -> `{viagem_id, onibus, latitude, longitude, velocidade, atualizada_em}` (404 se nunca houve posição).
- `GET /viagens/{id}/paradas` -> `[{id, latitude, longitude, obrigatoria, descricao, data}]`
- `GET /admin/posicoes` -> `[{onibus_id, onibus, viagem_id, latitude, longitude, velocidade, atualizada_em}]` (última posição de cada ônibus).
- `GET /admin/alertas?status=` -> `[{id, onibus, viagem_id, latitude, longitude, status (aberto|resolvido), data, resolvido_em}]`
- `PATCH /admin/alertas/{id}/resolver` -> `{id, status}` (409 se já resolvido).

Observação: datas de registro (`data`, `atualizada_em`, `comprada_em`, `resolvido_em`) estão em **UTC**; `partida` das viagens é horário local do servidor. O site deve converter UTC para o fuso local ao exibir.

## Pagamento (Mercado Pago - Checkout Pro)
O modo é definido no servidor (`PAGAMENTO_MODO`). O front trata os dois formatos de resposta de `POST /passagens`:
- **simulado:** `201 {passagem_id, valor_pago, status: "valida"}` (como antes).
- **mercadopago:** `201 {passagem_id, status: "pendente", valor, pagamento_url, expira_em}`. O assento fica reservado até `expira_em` (UTC, 15 min).

**Fluxo no front (modo mercadopago):**
1. Receber `pagamento_url`, guardar o `passagem_id` (`localStorage`) e redirecionar: `window.location.href = pagamento_url`.
2. O passageiro paga no Mercado Pago e clica em "Voltar ao site". Ele volta para `<FRONTEND_URL>/pagamento/retorno` (o front precisa ter essa rota).
3. Nessa rota, chamar `POST /passagens/{id}/verificar-pagamento` -> `{"status": "valida" | "pendente"}`.
   Se vier `pendente` (ex.: Pix aguardando), repetir a cada 5 s por cerca de 2 min e oferecer "Verificar novamente".
4. Em `GET /passagens/minhas`, passagens `pendente` trazem `pagamento_url` e `expira_em` (botão "Pagar agora").

**Erros:** `409` assento ocupado (compra) ou valor divergente (verificação); `502` falha ao falar com o Mercado Pago; `503` pagamento não configurado; `404` passagem de outro usuário.
Passagem `pendente` **não embarca**; só `valida`. Reserva vencida sem pagamento libera o assento automaticamente.
