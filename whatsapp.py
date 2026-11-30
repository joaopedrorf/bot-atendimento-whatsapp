"""Ligação com a API oficial do WhatsApp (Meta Cloud API).

Sem WHATSAPP_TOKEN e WHATSAPP_PHONE_ID, fica em modo simulado: as respostas
aparecem só no registro (log), nada sai para a internet.
"""
import hashlib
import hmac
import json
import logging
import os
import urllib.request

VERSAO_API = 'v21.0'
log = logging.getLogger(__name__)


def configuracao():
    return {
        'token': os.getenv('WHATSAPP_TOKEN', ''),
        'phone_id': os.getenv('WHATSAPP_PHONE_ID', ''),
        'app_secret': os.getenv('WHATSAPP_APP_SECRET', ''),
        'verify_token': os.getenv('WHATSAPP_VERIFY_TOKEN', ''),
    }


def mascarar(telefone):
    """5567999991234 -> ******1234: o registro não guarda o número inteiro."""
    return '*' * max(len(telefone) - 4, 0) + telefone[-4:]


def assinatura_valida(corpo_bruto, cabecalho):
    """Confere o X-Hub-Signature-256: prova que o aviso veio mesmo da Meta."""
    segredo = configuracao()['app_secret']
    if not segredo or not cabecalho or not cabecalho.startswith('sha256='):
        return False
    esperado = hmac.new(segredo.encode('utf-8'), corpo_bruto, hashlib.sha256).hexdigest()
    return hmac.compare_digest(esperado.encode(), cabecalho.removeprefix('sha256=').encode('utf-8'))


def mensagens_recebidas(dados):
    """Tira (telefone, texto, id) do JSON da Meta. Ignora status e o que não for texto."""
    for entrada in dados.get('entry') or []:
        for mudanca in entrada.get('changes') or []:
            for msg in (mudanca.get('value') or {}).get('messages') or []:
                if not isinstance(msg.get('from'), str):
                    continue
                if msg.get('type') == 'text':
                    yield msg['from'], (msg.get('text') or {}).get('body', ''), msg.get('id', '')
                elif msg.get('type') == 'interactive':
                    # Toque num botão ou item de lista: vale o id, como se a pessoa tivesse digitado
                    escolha = msg.get('interactive') or {}
                    resposta = escolha.get('button_reply') or escolha.get('list_reply') or {}
                    if isinstance(resposta.get('id'), str):
                        yield msg['from'], resposta['id'], msg.get('id', '')


def montar_corpo(telefone, texto, botoes=()):
    """Texto simples; com até 3 opções vira botões; com mais, vira lista (limites da Meta)."""
    base = {'messaging_product': 'whatsapp', 'to': telefone}
    if not botoes:
        return {**base, 'type': 'text', 'text': {'body': texto}}
    if len(botoes) <= 3:
        acao = {'buttons': [{'type': 'reply', 'reply': {'id': i[:256], 'title': t[:20]}} for i, t in botoes]}
        tipo = 'button'
    else:
        acao = {'button': 'Ver opções',
                'sections': [{'title': 'Menu', 'rows': [{'id': i[:200], 'title': t[:24]} for i, t in botoes[:10]]}]}
        tipo = 'list'
    return {**base, 'type': 'interactive',
            'interactive': {'type': tipo, 'body': {'text': texto[:1024]}, 'action': acao}}


def enviar(telefone, texto, transporte=None, botoes=()):
    c = configuracao()
    if not (c['token'] and c['phone_id']):
        log.info('[simulado] para %s: %s', mascarar(telefone), texto[:80])
        return 'simulado'
    if not c['phone_id'].isdigit():
        raise ValueError('WHATSAPP_PHONE_ID deve ter só números')
    corpo = montar_corpo(telefone, texto, botoes)
    url = f'https://graph.facebook.com/{VERSAO_API}/{c["phone_id"]}/messages'
    (transporte or _post)(url, corpo, c['token'])
    return 'enviado'


def _post(url, corpo, token):
    pedido = urllib.request.Request(
        url, data=json.dumps(corpo).encode('utf-8'), method='POST',
        headers={'Authorization': f'Bearer {token}', 'Content-Type': 'application/json'})
    with urllib.request.urlopen(pedido, timeout=15) as resposta:  # nosec B310  (URL fixa https da Meta)
        return json.loads(resposta.read().decode('utf-8'))
