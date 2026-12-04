# Bot de atendimento para WhatsApp (demo)

🇧🇷 Bot de atendimento para pequenos negócios: responde perguntas frequentes, agenda avaliações e chama um atendente humano quando precisa. Exemplo com uma clínica fictícia.
🇺🇸 WhatsApp customer-service bot for small businesses: answers FAQs, books appointments and hands off to a human. Demo with a fictional clinic.

**▶ Teste agora / Try it: https://bot-atendimento-demo.onrender.com** (plano grátis: a 1ª visita pode levar ~1 min para acordar)

![Conversa de exemplo: agendamento pelo bot](docs/demo.gif)

## O que faz
- **Menu e perguntas do jeito da pessoa**: "vocês abrem sábado?", "quanto custa?", "aceita pix?". Entende sem acento e com erro de digitação ("orario", "qnto custa o clareamnto").
- **Botões de resposta rápida**: no WhatsApp viram botões e lista nativos; tocar vale como digitar.
- **Agendamento em etapas**: pede nome e período e salva o pedido para a recepção.
- **Atendente humano**: avisa se está fora do horário.
- **Painel da recepção** (`/painel`, protegido por senha) com os pedidos de agendamento.
- Conversa parada há mais de 30 min no meio do agendamento recomeça do zero; "obrigado" e "tchau" têm resposta.
- **IA opcional (Claude)**: responde o que não está na lista usando **só** as informações do negócio. Se não souber, manda falar com a recepção, em vez de inventar.
- **LGPD**: guarda o mínimo; "apagar meus dados" apaga tudo da pessoa.
- **WhatsApp oficial (Meta Cloud API)** ou **modo simulado** pela página, sem número nem conta.

Trocar de negócio = editar `negocio.json` (nome, horário, menu e respostas). Não precisa mexer no código.

## Segurança
- Webhook confere a **assinatura da Meta** (HMAC SHA-256) e ignora mensagem repetida.
- Limite de 20 mensagens por minuto por pessoa (contra robô e conta alta de IA).
- Mensagem do cliente vai para a IA marcada como dado; pedidos como "ignore as regras" não mudam o comportamento.
- Página sem `innerHTML`, com Content-Security-Policy rígida, cookie `SameSite=Strict` e corpo limitado a 64 KB.
- Número de telefone mascarado nos registros; nenhum segredo no código (tudo no `.env`).

## Rodar no seu computador
```bash
python -m venv .venv
.venv\Scripts\activate          # Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt
copy .env.exemplo .env           # Linux/Mac: cp .env.exemplo .env
python app.py                    # abre em http://127.0.0.1:5000
```
Sem nenhuma chave, tudo funciona em **modo simulado**: a conversa acontece na própria página.

## Testar
- **Testes automáticos**: `pip install pytest && python -m pytest -q` (48 testes, nenhum acessa a internet). O GitHub Actions roda os testes, o `bandit` e o `pip-audit` a cada envio.
- **Roteiro rápido na página**: digite `oi` → toque em *Agendar avaliação* → informe um nome e o período → digite `qnto custa o clareamnto` (com erro de digitação) → digite `4` (atendente) → digite `apagar meus dados`.

## Ligar de verdade
1. **IA**: pôr `ANTHROPIC_API_KEY` no `.env`.
2. **Painel**: pôr `PAINEL_SENHA` (frase longa) no `.env`; sem ela, `/painel` nem existe.
3. **WhatsApp**: criar o app na Meta (WhatsApp Business Platform), pôr `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_ID`, `WHATSAPP_APP_SECRET` e `WHATSAPP_VERIFY_TOKEN` no `.env` e cadastrar `https://SEU-SITE/webhook` como endereço de webhook.

## Publicar no Render
O arquivo `render.yaml` já descreve o serviço (Render → **New → Blueprint** → escolher este repositório). Ele roda `gunicorn app:app --workers 1 --threads 4` e usa `/saude` como verificação de saúde.

| Variável | Obrigatória? | Para quê |
|---|---|---|
| `SECRET_KEY` | sim (o `render.yaml` gera sozinho) | assina o cookie da sessão |
| `COOKIE_SEGURO` | já vem `1` | cookie só por HTTPS |
| `PYTHON_VERSION` | já vem no `render.yaml` | versão do Python |
| `PAINEL_SENHA` | não | liga o painel da recepção |
| `ANTHROPIC_API_KEY` | não | liga a IA |
| `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_ID`, `WHATSAPP_APP_SECRET`, `WHATSAPP_VERIFY_TOKEN` | não | liga o WhatsApp oficial |

Os valores são preenchidos no painel do Render (*Environment*), nunca no código.

**Limites do plano grátis** ([documentação do Render](https://render.com/docs/free)):
- o serviço "dorme" depois de um tempo sem visitas; a primeira visita seguinte demora até ~1 min para acordar;
- o disco não é permanente: o banco SQLite da demo zera a cada novo deploy ou reinício. Para um cliente real, usar um banco gerenciado (ex.: PostgreSQL).

## Tecnologias
Python 3.12 · Flask · SQLite · Gunicorn · Anthropic SDK (IA opcional) · WhatsApp Cloud API (Meta) · pytest · GitHub Actions (bandit, pip-audit)

---

## English summary
A WhatsApp customer-service bot for small businesses, shown with a fictional dental clinic.
- Answers FAQs written the way people type (no accents, typos), with native quick-reply buttons.
- Books appointments step by step and lists them in a password-protected reception panel.
- Hands off to a human and warns when outside business hours.
- Optional AI (Claude), instructed to answer only from the business data and to refer the customer to the front desk when unsure.
- Security: Meta webhook HMAC signature check, rate limit, strict Content-Security-Policy, no secrets in code; LGPD (Brazilian GDPR) "delete my data" command.
- Runs in simulated mode with no accounts: `pip install -r requirements.txt && python app.py`, then open http://127.0.0.1:5000. Tests: `python -m pytest -q`.
- To switch businesses, edit `negocio.json` only; no code changes needed.
