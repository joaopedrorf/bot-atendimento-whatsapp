# Bot de atendimento para WhatsApp (demo)

🇧🇷 Bot de atendimento para pequenos negócios: responde perguntas frequentes, agenda avaliações e chama um atendente humano quando precisa. Exemplo com uma clínica fictícia.
🇺🇸 WhatsApp customer-service bot for small businesses: answers FAQs, books appointments and hands off to a human. Demo with a fictional clinic.

## O que faz
- **Menu e perguntas do jeito da pessoa**: "vocês abrem sábado?", "quanto custa?", "aceita pix?" (sem acento, maiúsculas ou pontuação, tanto faz).
- **Agendamento em etapas**: pede nome e período e salva o pedido para a recepção.
- **Atendente humano**: avisa se está fora do horário.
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

## Rodar
```bash
python -m venv .venv
.venv\Scripts\activate          # Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt
copy .env.exemplo .env           # Linux/Mac: cp .env.exemplo .env
python app.py                    # abre em http://127.0.0.1:5000
```
Testes: `pip install pytest && python -m pytest -q` (32 testes, nenhum acessa a internet).

## Ligar de verdade
1. **IA**: pôr `ANTHROPIC_API_KEY` no `.env`.
2. **WhatsApp**: criar o app na Meta (WhatsApp Business Platform), pôr `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_ID`, `WHATSAPP_APP_SECRET` e `WHATSAPP_VERIFY_TOKEN` no `.env` e cadastrar `https://SEU-SITE/webhook` como endereço de webhook.

Python · Flask · SQLite · Anthropic SDK · pytest
