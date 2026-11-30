"""Guarda o estado das conversas e os pedidos de agendamento (SQLite).

Guarda o mínimo (LGPD): telefone, nome, período preferido e em que etapa a
conversa está. O texto das mensagens não fica salvo. Quem pedir
"apagar meus dados" some do banco.
"""
import os
import sqlite3
import threading

_trava = threading.Lock()
_conexao = None


def conectar(caminho=None):
    """Abre o banco (na memória nos testes). Chamado uma vez ao iniciar."""
    global _conexao
    caminho = caminho or os.getenv('BANCO', 'instance/bot.db')
    if caminho != ':memory:':
        os.makedirs(os.path.dirname(caminho) or '.', exist_ok=True)
    _conexao = sqlite3.connect(caminho, check_same_thread=False)
    _conexao.row_factory = sqlite3.Row
    _conexao.executescript('''
        CREATE TABLE IF NOT EXISTS conversas (
            telefone TEXT PRIMARY KEY, estado TEXT, nome TEXT);
        CREATE TABLE IF NOT EXISTS pedidos (
            id INTEGER PRIMARY KEY AUTOINCREMENT, telefone TEXT, nome TEXT,
            periodo TEXT, criado_em TEXT);
    ''')
    return _conexao


def _db():
    return _conexao or conectar()


def conversa(telefone):
    linha = _db().execute('SELECT estado, nome FROM conversas WHERE telefone = ?', (telefone,)).fetchone()
    return dict(linha) if linha else {'estado': None, 'nome': None}


def mudar_estado(telefone, estado, nome=None):
    with _trava, _db():
        atual = conversa(telefone)
        _db().execute('INSERT OR REPLACE INTO conversas (telefone, estado, nome) VALUES (?, ?, ?)',
                      (telefone, estado, nome or atual['nome']))


def salvar_pedido(telefone, nome, periodo, agora):
    with _trava, _db():
        _db().execute('INSERT INTO pedidos (telefone, nome, periodo, criado_em) VALUES (?, ?, ?, ?)',
                      (telefone, nome, periodo, agora.isoformat(timespec='minutes')))


def pedidos():
    return [dict(l) for l in _db().execute('SELECT * FROM pedidos ORDER BY id DESC')]


def apagar_dados(telefone):
    with _trava, _db():
        _db().execute('DELETE FROM conversas WHERE telefone = ?', (telefone,))
        _db().execute('DELETE FROM pedidos WHERE telefone = ?', (telefone,))
