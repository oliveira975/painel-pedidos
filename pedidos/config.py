# -*- coding: utf-8 -*-
"""Configuração do Painel de Pedidos (Streamlit).

Tudo vem de variáveis de ambiente ou do arquivo `.env` na pasta do projeto (copie o `.env.example`).
O `.env` tem a senha do banco: ele NUNCA vai para o git (está no .gitignore).

Banco do Manhattan (MySQL, só leitura):
  DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, DB_NAME
  DB_SSL_CA                 arquivo .pem da CA do servidor (relativo à pasta do projeto ou absoluto)
  DB_SSL_CERT / DB_SSL_KEY  certificado e chave do cliente (só se o servidor exigir)
  DB_SSL_VERIFY_IDENTITY    1 = confere também o nome no certificado

Painel:
  PEDIDOS_DEMO=1            dados de exemplo, sem banco
  PEDIDOS_ORG               ORG_ID do Manhattan
  PEDIDOS_CACHE_S           segundos que uma consulta fica guardada (padrão 60)
  PEDIDOS_DIAS_TAREFAS      dias de tarefas abertas que entram na tela de tarefas (padrão 14)
  PEDIDOS_DIAS_CRITERIA     dias de activity tracking para a Criteria dos deliveries colados (padrão 3)
  PEDIDOS_HORAS_COMPLETED   horas de tarefas Completed (atualizadas) que entram no filtro Completed (padrão 12)
"""
import os

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # pasta do projeto


def _ler_env(caminho):
    if not os.path.exists(caminho):
        return
    with open(caminho, encoding='utf-8') as f:
        for linha in f:
            linha = linha.strip()
            if not linha or linha.startswith('#') or '=' not in linha:
                continue
            k, v = linha.split('=', 1)
            v = v.strip()
            if len(v) >= 2 and v[0] == v[-1] and v[0] in '"\'':
                v = v[1:-1]
            os.environ.setdefault(k.strip(), v)


_ler_env(os.path.join(RAIZ, '.env'))


def _numero(var, padrao, tipo=float):
    try:
        v = tipo(os.environ.get(var, '') or padrao)
    except ValueError:
        v = padrao
    return v if v > 0 else padrao


DEMO = os.environ.get('PEDIDOS_DEMO', '') == '1'
ORG = os.environ.get('PEDIDOS_ORG', '').strip() or 'BR_5078'
CACHE_S = _numero('PEDIDOS_CACHE_S', 60.0)
DIAS_TAREFAS = _numero('PEDIDOS_DIAS_TAREFAS', 14, int)
HORAS_COMPLETED = _numero('PEDIDOS_HORAS_COMPLETED', 12, int)
DIAS_CRITERIA = _numero('PEDIDOS_DIAS_CRITERIA', 3, int)

MAX_DELIVERIES = 5000   # por busca colada
MAX_ORDERS = 2000       # por rastreio


def _caminho(var):
    v = os.environ.get(var, '').strip()
    if not v:
        return ''
    return os.path.normpath(v if os.path.isabs(v) else os.path.join(RAIZ, v))


def _obrigatoria(var):
    v = os.environ.get(var, '').strip()
    if not v:
        raise RuntimeError(f'Falta {var} no .env (copie o .env.example para .env e preencha).')
    return v


def mysql_kwargs():
    """Parâmetros do mysql.connector. A sessão é só de leitura (transaction_read_only)."""
    cfg = {
        'host': _obrigatoria('DB_HOST'),
        'port': int(os.environ.get('DB_PORT', '3306')),
        'user': _obrigatoria('DB_USER'),
        'password': _obrigatoria('DB_PASSWORD'),
        'database': os.environ.get('DB_NAME', 'default_task'),
        'charset': 'utf8mb4',
        'use_pure': True,
        'connection_timeout': 15,
    }
    ca = _caminho('DB_SSL_CA')
    if ca and os.path.exists(ca):
        cfg['ssl_ca'] = ca
        cfg['ssl_verify_cert'] = True
        cfg['ssl_verify_identity'] = os.environ.get('DB_SSL_VERIFY_IDENTITY', '0') == '1'
        cert, key = _caminho('DB_SSL_CERT'), _caminho('DB_SSL_KEY')
        if cert and key:
            cfg['ssl_cert'] = cert
            cfg['ssl_key'] = key
    else:
        print('[config] DB_SSL_CA vazio ou não encontrado: conexão SSL sem verificar o certificado.')
    return cfg
