"""Cérebro do bot: decide o que responder a cada mensagem.

Não sabe nada de WhatsApp nem de site: recebe (telefone, texto) e devolve as
respostas e os botões de resposta rápida. Assim o mesmo código serve o
simulador da página e o WhatsApp oficial, e os testes não precisam de internet.
"""
import difflib
import json
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

import banco

PASTA = Path(__file__).parent
TAMANHO_MAXIMO = 500  # mensagens maiores são cortadas: ninguém precisa de mais para tirar dúvida
CONVERSA_ESQUECIDA = timedelta(minutes=30)  # parou no meio do agendamento? recomeça do zero

COMANDOS_MENU = {'menu', 'oi', 'ola', 'inicio', 'comecar', 'bom dia', 'boa tarde', 'boa noite', '0', 'voltar'}
COMANDOS_APAGAR = {'apagar meus dados', 'apagar dados', 'excluir meus dados'}
AGRADECIMENTO = {'obrigado', 'obrigada', 'obg', 'valeu', 'vlw', 'agradeco', 'brigado', 'brigada'}
DESPEDIDA = {'tchau', 'ate mais', 'ate logo', 'flw', 'falou'}
PERIODOS = {'1': 'manhã', 'manha': 'manhã', '2': 'tarde', 'tarde': 'tarde'}
BOTOES_PERIODO = [('1', 'Manhã'), ('2', 'Tarde')]
BOTAO_MENU = [('menu', 'Ver o menu')]


@dataclass
class Resposta:
    """O que o bot manda de volta: textos e, se houver, botões (id, rótulo) na última mensagem."""
    textos: list
    botoes: list = field(default_factory=list)


def carregar_negocio(caminho=PASTA / 'negocio.json'):
    with open(caminho, encoding='utf-8') as arquivo:
        return json.load(arquivo)


def normalizar(texto):
    """'Qual o HORÁRIO?' -> 'qual o horario': sem acento, minúsculo, sem pontuação."""
    sem_acento = unicodedata.normalize('NFKD', texto).encode('ascii', 'ignore').decode()
    return re.sub(r'[^a-z0-9 ]+', ' ', sem_acento.lower()).strip()


def _palavras_corrigidas(texto, vocabulario):
    """Troca palavra com erro de digitação pela conhecida mais parecida ('orario' -> 'horario')."""
    palavras = set()
    for palavra in normalizar(texto).split():
        palavras.add(palavra)
        if len(palavra) >= 4 and palavra not in vocabulario:
            parecida = difflib.get_close_matches(palavra, vocabulario, n=1, cutoff=0.8)
            palavras.update(parecida)
    return palavras


def achar_faq(texto, negocio):
    """Devolve a chave da pergunta frequente com mais palavras em comum, ou None."""
    vocabulario = [p for item in negocio['faq'].values() for p in item['palavras']]
    palavras = _palavras_corrigidas(texto, vocabulario)
    melhor, pontos_melhor = None, 0
    for chave, item in negocio['faq'].items():
        # Assuntos genéricos (preço, horário) têm peso menor: em "quanto custa o
        # clareamento", o assunto específico ganha o empate
        pontos = len(palavras & set(item['palavras'])) * item.get('peso', 1)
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


def saudacao(agora):
    if agora.hour < 12:
        return 'Bom dia'
    return 'Boa tarde' if agora.hour < 18 else 'Boa noite'


def texto_menu(negocio):
    linhas = [f"*{item['id']}* · {item['titulo']}" for item in negocio['menu']]
    return 'Escolha uma opção (digite o número):\n' + '\n'.join(linhas)


def botoes_menu(negocio):
    return [(item['id'], item['titulo']) for item in negocio['menu']]


def _menu(negocio, agora, *antes):
    return Resposta([*antes, texto_menu(negocio)], botoes_menu(negocio))


def _conversa_expirou(conversa, agora):
    if not conversa['estado'] or not conversa['atualizado']:
        return False
    return agora - datetime.fromisoformat(conversa['atualizado']) > CONVERSA_ESQUECIDA


def responder(telefone, texto, negocio, agora=None, ia=None):
    """Recebe a mensagem e devolve uma Resposta (textos + botões)."""
    agora = agora or datetime.now()
    texto = (texto or '').strip()[:TAMANHO_MAXIMO]
    comando = normalizar(texto)
    conversa = banco.conversa(telefone)
    if _conversa_expirou(conversa, agora):
        banco.mudar_estado(telefone, None, agora=agora)
        conversa['estado'] = None
    estado = conversa['estado']

    if comando in COMANDOS_APAGAR:
        banco.apagar_dados(telefone)
        return Resposta(['🗑️ Pronto: apagamos seu nome, seu pedido de agendamento e o histórico desta conversa.'])

    if comando in COMANDOS_MENU or not texto:
        banco.mudar_estado(telefone, None, agora=agora)
        boas_vindas = negocio['boas_vindas'].replace('Olá!', f'{saudacao(agora)}!', 1)
        return _menu(negocio, agora, boas_vindas)

    # Só mensagem curta: "obrigada, e quanto custa?" ainda é uma pergunta
    if len(comando.split()) <= 3 and (set(comando.split()) & AGRADECIMENTO or comando in DESPEDIDA):
        banco.mudar_estado(telefone, None, agora=agora)
        return Resposta(['😊 Nós que agradecemos! Quando precisar, é só mandar *menu*.'])

    # ---------- Agendamento (conversa em etapas) ----------
    if estado == 'agendar_nome':
        nome = ' '.join(texto.split())
        if not re.fullmatch(r"[A-Za-zÀ-ÿ' ]{2,60}", nome):
            return Resposta(['Pode me dizer só o seu nome? (letras, até 60 caracteres)'], BOTAO_MENU)
        banco.mudar_estado(telefone, 'agendar_periodo', nome=nome.title(), agora=agora)
        return Resposta([f'Prazer, {nome.split()[0].title()}! Você prefere *1* · manhã ou *2* · tarde?'],
                        BOTOES_PERIODO)

    if estado == 'agendar_periodo':
        periodo = PERIODOS.get(comando)
        if not periodo:
            return Resposta(['É só responder *1* para manhã ou *2* para tarde. 🙂'], BOTOES_PERIODO)
        banco.salvar_pedido(telefone, conversa['nome'], periodo, agora)
        banco.mudar_estado(telefone, None, agora=agora)
        return Resposta([f"✅ Anotado: *{conversa['nome']}*, avaliação no período da *{periodo}*.\n"
                         'A recepção confirma o dia e a hora por aqui em até 1 hora útil.',
                         'Precisa de mais alguma coisa?'], BOTAO_MENU)

    if estado == 'humano':
        return Resposta(['📨 Sua mensagem ficou registrada para a recepção. Para voltar ao menu, digite *menu*.'],
                        BOTAO_MENU)

    # ---------- Opções do menu ----------
    opcao = next((item for item in negocio['menu'] if item['id'] == comando), None)
    if opcao and opcao.get('faq'):
        return Resposta([negocio['faq'][opcao['faq']]['resposta'], 'Posso ajudar em algo mais?'], BOTAO_MENU)
    if opcao and opcao.get('acao') == 'agendar':
        banco.mudar_estado(telefone, 'agendar_nome', agora=agora)
        return Resposta(['Ótimo! A avaliação é gratuita. Qual é o seu nome?'])
    if opcao and opcao.get('acao') == 'humano':
        banco.mudar_estado(telefone, 'humano', agora=agora)
        if esta_aberto(negocio, agora):
            return Resposta(['👩‍💼 Chamei a recepção. Uma pessoa responde por aqui em poucos minutos.'], BOTAO_MENU)
        return Resposta(['🌙 Estamos fora do horário agora. A recepção responde assim que abrir '
                         '(seg a sex 8h–18h, sáb 8h–12h).'], BOTAO_MENU)

    # ---------- Pergunta escrita do jeito da pessoa ----------
    chave = achar_faq(texto, negocio)
    if chave:
        return Resposta([negocio['faq'][chave]['resposta'], 'Posso ajudar em algo mais?'], BOTAO_MENU)

    if ia:
        resposta = ia(texto)
        if resposta:
            return Resposta([resposta], BOTAO_MENU)

    return _menu(negocio, agora, 'Desculpe, não entendi. 🤔')
