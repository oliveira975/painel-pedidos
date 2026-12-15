# -*- coding: utf-8 -*-
"""Painel de Pedidos em Streamlit.

    streamlit run app.py                     (banco do Manhattan, com o .env preenchido)
    PEDIDOS_DEMO=1 streamlit run app.py      (dados de exemplo, sem banco)

Tarefas B2C / PP / BYOrder / Persona (execução + Work Release/RFCM) por cliente, status e andar;
pedidos Packed com a Análise da planilha; rastreio de orders pelo activity tracking.
"""
import os
import sys

import streamlit as st

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

st.set_page_config(page_title='Painel de Pedidos', page_icon='📦', layout='wide')

from pedidos import config  # noqa: E402

if not config.DEMO:
    try:
        config.mysql_kwargs()
    except RuntimeError as e:
        st.error(f'Configuração do banco: {e}')
        st.info('Copie o arquivo .env.example para .env e preencha os dados do banco, ou rode em modo demo (PEDIDOS_DEMO=1).')
        st.stop()

from paginas import comum, conferir, packed, rastreio, tarefas  # noqa: E402

paginas = st.navigation({
    'Pedidos': [
        st.Page(tarefas.pagina, title='Tarefas', icon='🧾', url_path='tarefas', default=True),
        st.Page(packed.pagina, title='Pedidos Packed', icon='📦', url_path='packed'),
        st.Page(rastreio.pagina, title='Rastrear Order', icon='🔎', url_path='rastreio'),
    ],
    'Configurar': [
        st.Page(conferir.pagina, title='Conferir banco', icon='🩺', url_path='conferir'),
    ],
})

comum.estilo()
comum.barra_lateral()
paginas.run()
