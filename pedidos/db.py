# -*- coding: utf-8 -*-
"""Conexão com o MySQL do Manhattan: só leitura (a sessão abre em READ ONLY, além de as consultas serem todas SELECT)."""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import create_engine, text

from . import config

_engine = None


def engine():
    global _engine
    if _engine is None:
        import mysql.connector
        kw = config.mysql_kwargs()

        def conectar():
            con = mysql.connector.connect(**kw)
            cur = con.cursor()
            cur.execute('SET SESSION TRANSACTION READ ONLY')  # o MySQL recusa qualquer escrita
            cur.execute('SET SESSION MAX_EXECUTION_TIME = 180000')  # nenhuma consulta passa de 3 min
            cur.close()
            return con

        _engine = create_engine('mysql+mysqlconnector://', creator=conectar,
                                pool_size=4, max_overflow=2, pool_recycle=280, pool_pre_ping=True)
    return _engine


def _valor(v):
    if isinstance(v, Decimal):
        return float(v) if v % 1 else int(v)
    if isinstance(v, datetime):
        return v.strftime('%Y-%m-%dT%H:%M:%S') + 'Z'   # o Manhattan grava em UTC
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, (bytes, bytearray)):
        return v.decode('utf-8', 'replace')
    return v


def consultar(sql, **params):
    """Roda um SELECT e devolve (linhas como dicionários, ordem das colunas)."""
    with engine().connect() as con:
        r = con.execute(text(sql), params)
        cols = list(r.keys())
        linhas = [{c: _valor(v) for c, v in zip(cols, row)} for row in r]
        con.rollback()
    return linhas, cols


def testar():
    """Para o botão de teste: confere a conexão e se a sessão está só leitura."""
    with engine().connect() as con:
        ro = con.execute(text('SELECT @@transaction_read_only')).scalar()
        con.rollback()
    return bool(int(ro or 0))
