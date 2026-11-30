"""Cérebro do bot: decide o que responder a cada mensagem.

Não sabe nada de WhatsApp nem de site: recebe (telefone, texto) e devolve a
lista de respostas. Assim o mesmo código serve o simulador da página e o
WhatsApp oficial, e os testes não precisam de internet.
"""
import json
import re
import unicodedata
from datetime import datetime
from pathlib import Path

import banco

PASTA = Path(__file__).parent
TAMANHO_MAXIMO = 500  # mensagens maiores são cortadas: ninguém precisa de mais para tirar dúvida

COMANDOS_MENU = {'menu', 'oi', 'ola', 'inicio', 'comecar', 'bom dia', 'boa tarde', 'boa noite', '0'}
COMANDOS_APAGAR = {'apagar meus dados', 'apagar dados', 'excluir meus dados'}
PERIODOS = {'1': 'manhã', 'manha': 'manhã', '2': 'tarde', 'tarde': 'tarde'}


def carregar_negocio(caminho=PASTA / 'negocio.json'):
    with open(caminho, encoding='utf-8') as arquivo:
        return json.load(arquivo)


def normalizar(texto):
    """'Qual o HORÁRIO?' -> 'qual o horario': sem acento, minúsculo, sem pontuação."""
    sem_acento = unicodedata.normalize('NFKD', texto).encode('ascii', 'ignore').decode()
    return re.sub(r'[^a-z0-9 ]+', ' ', sem_acento.lower()).strip()


def achar_faq(texto, negocio):
    """Devolve a chave da pergunta frequente com mais palavras em comum, ou None."""
    palavras = set(normalizar(texto).split())
    melhor, pontos_melhor = None, 0
    for chave, item in negocio['faq'].items():
        pontos = len(palavras & set(item['palavras']))
        if pontos > pontos_melhor:
            melhor, pontos_melhor = chave, pontos
    return melhor


def esta_aberto(negocio, agora):
    h = negocio['horario']
    dia = agora.weekday()  # 0 = segunda
    if dia in h['dias']:
        abre, fecha = h['abre'], h['fecha']
    elif dia == 5:
        abre, fecha = h['sabado_abre'], h['sabado_fecha']
    else:
        return False
    return abre <= agora.strftime('%H:%M') < fecha


def texto_menu(negocio):
    linhas = [f"*{item['id']}* · {item['titulo']}" for item in negocio['menu']]
    return 'Escolha uma opção (digite o número):\n' + '\n'.join(linhas)


def responder(telefone, texto, negocio, agora=None, ia=None):
    """Recebe a mensagem e devolve uma lista de textos para mandar de volta."""
    agora = agora or datetime.now()
    texto = (texto or '').strip()[:TAMANHO_MAXIMO]
    comando = normalizar(texto)
    conversa = banco.conversa(telefone)
    estado = conversa['estado']

    if comando in COMANDOS_APAGAR:
        banco.apagar_dados(telefone)
        return ['🗑️ Pronto: apagamos seu nome, seu pedido de agendamento e o histórico desta conversa.']

    if comando in COMANDOS_MENU or not texto:
        banco.mudar_estado(telefone, None)
        return [negocio['boas_vindas'], texto_menu(negocio)]

    # ---------- Agendamento (conversa em etapas) ----------
    if estado == 'agendar_nome':
        nome = ' '.join(texto.split())
        if not re.fullmatch(r"[A-Za-zÀ-ÿ' ]{2,60}", nome):
            return ['Pode me dizer só o seu nome? (letras, até 60 caracteres)']
        banco.mudar_estado(telefone, 'agendar_periodo', nome=nome.title())
        return [f'Prazer, {nome.split()[0].title()}! Você prefere *1* · manhã ou *2* · tarde?']

    if estado == 'agendar_periodo':
        periodo = PERIODOS.get(comando)
        if not periodo:
            return ['É só responder *1* para manhã ou *2* para tarde. 🙂']
        banco.salvar_pedido(telefone, conversa['nome'], periodo, agora)
        banco.mudar_estado(telefone, None)
        return [f"✅ Anotado: *{conversa['nome']}*, avaliação no período da *{periodo}*.\n"
                'A recepção confirma o dia e a hora por aqui em até 1 hora útil.',
                'Precisa de mais alguma coisa? Digite *menu*.']

    if estado == 'humano':
        return ['📨 Sua mensagem ficou registrada para a recepção. Para voltar ao menu, digite *menu*.']

    # ---------- Opções do menu ----------
    opcao = next((item for item in negocio['menu'] if item['id'] == comando), None)
    if opcao and opcao.get('faq'):
        return [negocio['faq'][opcao['faq']]['resposta'], 'Posso ajudar em algo mais? Digite *menu*.']
    if opcao and opcao.get('acao') == 'agendar':
        banco.mudar_estado(telefone, 'agendar_nome')
        return ['Ótimo! A avaliação é gratuita. Qual é o seu nome?']
    if opcao and opcao.get('acao') == 'humano':
        banco.mudar_estado(telefone, 'humano')
        if esta_aberto(negocio, agora):
            return ['👩‍💼 Chamei a recepção. Uma pessoa responde por aqui em poucos minutos.']
        return ['🌙 Estamos fora do horário agora. A recepção responde assim que abrir '
                '(seg a sex 8h–18h, sáb 8h–12h).']

    # ---------- Pergunta escrita do jeito da pessoa ----------
    chave = achar_faq(texto, negocio)
    if chave:
        return [negocio['faq'][chave]['resposta'], 'Posso ajudar em algo mais? Digite *menu*.']

    if ia:
        resposta = ia(texto)
        if resposta:
            return [resposta, 'Se preferir, digite *menu* para ver as opções.']

    return ['Desculpe, não entendi. 🤔', texto_menu(negocio)]
