# -*- coding: utf-8 -*-
"""Conferir o banco: testa a conexão e lista os status do Work Release e da execução (para validar a regra do RFCM)."""
import time

import pandas as pd
import streamlit as st

from pedidos import config, dados, sql

from . import comum


def pagina():
    st.title('Conferir banco')
    st.caption('Testa a conexão com o Manhattan e mostra os status que existem no Work Release e na execução. '
               'Use para conferir se as tarefas do RFCM estão vindo certas.')
    if config.DEMO:
        st.info('Modo demo: não há banco para conferir.')
        return

    if st.button('Testar a conexão e as consultas', type='primary'):
        from pedidos.db import consultar, testar
        try:
            ro = testar()
            st.success('Conexão funcionando. Sessão só leitura: ' + ('sim' if ro else 'NÃO (confira o usuário do banco)'))
        except Exception as e:  # noqa: BLE001
            st.error(f'Falhou: {e}')
            return
        desde = dados._desde(config.DIAS_TAREFAS)
        etapas = [('Tarefas (execução)', lambda: consultar(sql.TAREFAS, org=config.ORG, desde=desde)[0]),
                  ('Tarefas (release / RFCM)', lambda: consultar(sql.RELEASE, org=config.ORG, desde=desde)[0]),
                  (f'Tarefas Completed ({config.HORAS_COMPLETED} h)', lambda: consultar(
                      sql.TAREFAS_COMPLETED, org=config.ORG,
                      desde=dados._desde(config.HORAS_COMPLETED / 24))[0]),
                  ('Pedidos Packed (30 dias)', lambda: dados.ler_packed(30, False)['linhas'])]
        linhas = []
        for nome, fn in etapas:
            t0 = time.time()
            try:
                n = len(fn())
                linhas.append({'Consulta': nome, 'Linhas': n, 'Segundos': round(time.time() - t0, 1), 'Erro': ''})
            except Exception as e:  # noqa: BLE001
                linhas.append({'Consulta': nome, 'Linhas': None, 'Segundos': round(time.time() - t0, 1), 'Erro': str(e)})
        comum.tabela(pd.DataFrame(linhas))

    st.subheader('Status do Work Release e da execução')
    dias = st.number_input('Últimos (dias)', 1, 30, value=3)
    if st.button('Listar os status'):
        try:
            rel, exe = dados.explorar(int(dias))
        except Exception as e:  # noqa: BLE001
            st.error(f'Falhou: {e}')
            return
        st.markdown('**Work Release (wr_task)**: status, descrição, transação, tarefas e quantas já viraram tarefa de execução')
        comum.tabela(pd.DataFrame(rel))
        st.markdown('**Execução (tsk_task) abertas**: status, transação e tarefas')
        comum.tabela(pd.DataFrame(exe))
