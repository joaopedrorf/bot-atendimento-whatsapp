"""Site do bot: simulador na página inicial + webhook do WhatsApp oficial."""
import base64
import logging
import os
import secrets
import time
from collections import OrderedDict, defaultdict, deque

from dotenv import load_dotenv
from flask import Flask, abort, jsonify, render_template, request, session

import banco
import bot
import ia
import whatsapp

load_dotenv()
logging.basicConfig(level=logging.INFO, format='%(levelname)s %(name)s: %(message)s')

POLITICA = "; ".join([
    "default-src 'self'", "script-src 'self'", "style-src 'self'", "img-src 'self' data:",
    "connect-src 'self'", "form-action 'self'", "frame-ancestors 'none'", "base-uri 'self'",
])


class Limitador:
    """No máximo N mensagens por minuto por pessoa: barra robô e conta alta da IA."""

    def __init__(self, maximo=20, janela=60):
        self.maximo, self.janela = maximo, janela
        self.registros = defaultdict(deque)

    def permitir(self, chave, agora=None):
        agora = time.monotonic() if agora is None else agora
        fila = self.registros[chave]
        while fila and fila[0] <= agora - self.janela:
            fila.popleft()
        if len(fila) >= self.maximo:
            return False
        fila.append(agora)
        return True


def create_app(config=None):
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.getenv('SECRET_KEY') or secrets.token_hex(32),
        MAX_CONTENT_LENGTH=64 * 1024,  # corpo maior que 64 KB é recusado
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE='Strict',
        SESSION_COOKIE_SECURE=os.getenv('COOKIE_SEGURO') == '1' or bool(os.getenv('RENDER')),
    )
    if config:
        app.config.update(config)

    banco.conectar(app.config.get('BANCO'))
    negocio = bot.carregar_negocio()
    app.negocio = negocio
    app.ia = app.config.get('IA', ia.criar(negocio))
    app.limitador = Limitador()
    vistas = OrderedDict()  # ids de mensagens da Meta já tratadas (ela reenvia se demorar)

    @app.after_request
    def cabecalhos(resposta):
        resposta.headers.setdefault('Content-Security-Policy', POLITICA)
        resposta.headers.setdefault('X-Content-Type-Options', 'nosniff')
        resposta.headers.setdefault('X-Frame-Options', 'DENY')
        resposta.headers.setdefault('Referrer-Policy', 'same-origin')
        return resposta

    @app.route('/')
    def inicio():
        session.setdefault('visitante', 'web-' + secrets.token_hex(8))
        return render_template('index.html', negocio=negocio, ia_ligada=bool(app.ia))

    @app.route('/api/mensagem', methods=['POST'])
    def mensagem_simulada():
        # Só aceita JSON vindo da própria página (o navegador não manda JSON de outro site sem permissão)
        if not request.is_json or 'visitante' not in session:
            abort(400)
        visitante = session['visitante']
        if not app.limitador.permitir(visitante):
            return jsonify(respostas=['⏳ Muitas mensagens seguidas. Espere um minuto.']), 429
        texto = str((request.get_json(silent=True) or {}).get('texto', ''))
        resposta = bot.responder(visitante, texto, negocio, ia=app.ia)
        return jsonify(respostas=resposta.textos, botoes=[{'id': i, 'titulo': t} for i, t in resposta.botoes])

    @app.route('/webhook', methods=['GET'])
    def verificar_webhook():
        """A Meta chama uma vez, ao configurar, para conferir que o endereço é nosso."""
        token = request.args.get('hub.verify_token', '')
        esperado = whatsapp.configuracao()['verify_token']
        if (request.args.get('hub.mode') == 'subscribe' and esperado
                and secrets.compare_digest(token.encode('utf-8'), esperado.encode('utf-8'))):
            return request.args.get('hub.challenge', ''), 200, {'Content-Type': 'text/plain'}
        return '', 403

    @app.route('/webhook', methods=['POST'])
    def receber_webhook():
        corpo = request.get_data(cache=True)
        if not whatsapp.assinatura_valida(corpo, request.headers.get('X-Hub-Signature-256', '')):
            return '', 403
        for telefone, texto, msg_id in whatsapp.mensagens_recebidas(request.get_json(silent=True) or {}):
            if msg_id in vistas:
                continue
            vistas[msg_id] = True
            if len(vistas) > 5000:
                vistas.popitem(last=False)
            if not app.limitador.permitir(telefone):
                continue
            resposta = bot.responder(telefone, texto, negocio, ia=app.ia)
            for n, mensagem in enumerate(resposta.textos, start=1):
                ultima = n == len(resposta.textos)
                try:
                    whatsapp.enviar(telefone, mensagem, botoes=resposta.botoes if ultima else ())
                except Exception:  # falha de rede não pode derrubar o aviso inteiro
                    logging.exception('Falha ao enviar para %s', whatsapp.mascarar(telefone))
                    break
        return {'ok': True}  # sempre 200 rápido: senão a Meta reenvia o mesmo aviso

    @app.route('/painel')
    def painel():
        """Pedidos de agendamento para a recepção. Desligado se PAINEL_SENHA não existir."""
        senha = os.getenv('PAINEL_SENHA', '')
        if not senha:
            abort(404)
        cabecalho = request.headers.get('Authorization', '')
        try:
            enviada = base64.b64decode(cabecalho.removeprefix('Basic ')).decode('utf-8').partition(':')[2]
        except ValueError:
            enviada = ''
        if not app.limitador.permitir('painel:' + (request.remote_addr or '')):
            abort(429)
        if not secrets.compare_digest(enviada.encode('utf-8'), senha.encode('utf-8')):
            return '', 401, {'WWW-Authenticate': 'Basic realm="painel"'}
        return render_template('painel.html', negocio=negocio, pedidos=banco.pedidos())

    @app.route('/saude')
    def saude():
        return {'ok': True}

    return app


app = create_app()

if __name__ == '__main__':
    app.run(debug=os.getenv('FLASK_DEBUG') == '1')
