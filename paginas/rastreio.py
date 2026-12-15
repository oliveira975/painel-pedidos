# -*- coding: utf-8 -*-
"""Rastrear Order: posição atual de cada carton (OLPN) e a última atividade dele no activity tracking."""
import pandas as pd
import streamlit as st

from pedidos import config
from pedidos.dados import ids_colados

from . import comum

R_COLS = ['Delivery', 'Carton', 'Status Carton', 'Posicao Atual', 'Transaction ID', 'Criteria', 'Data Atividade', 'Cliente', 'Análise',
          'Status Minimo Delivery', 'Status Maximo Delivery', 'Posicao Anterior', 'Transportadora', 'Quantidade']
A_COLS = [('pedido', 'Order'), ('container', 'Container'), ('transaction_id', 'Transaction ID'), ('criteria_id', 'Criteria'),
          ('tipo', 'Tipo'), ('quando', 'Data'), ('usuario', 'Usuário'), ('tarefa', 'Tarefa'), ('origem', 'Origem'),
          ('destino', 'Destino'), ('quantidade', 'Qtd')]


def pagina():
    st.title('Rastrear Order')
    st.caption('Posição atual de cada carton (OLPN) e a última atividade dele no activity tracking.')
    ss = st.session_state
    with st.form('r_form', border=False):
        txt = st.text_area('Orders', placeholder='Cole as orders (um por linha, ou separadas por vírgula/espaço)', height=110,
                           label_visibility='collapsed')
        a, b = st.columns([1, 3], vertical_alignment='bottom')
        dias = a.number_input('Atividades dos últimos (dias)', 1, 120, value=30)
        if b.form_submit_button('Buscar', type='primary'):
            ids = ids_colados(txt)
            if not ids:
                st.error('Cole ao menos uma order.')
            elif len(ids) > config.MAX_ORDERS:
                st.error(f'No máximo {config.MAX_ORDERS} orders por vez.')
            else:
                ss['r_busca'] = (tuple(ids), int(dias))
                ss['r_limpa'] = ss.get('r_limpa', 0) + 1
    if 'r_busca' not in ss:
        st.info('Cole as orders e clique em Buscar.')
        return
    ids, dias = ss['r_busca']
    d, em = comum.ler_rastreio(ids, dias)
    if d is None:
        return
    st.caption(f'{comum.quando_txt(em)} · {len(ids)} orders · atividades dos últimos {dias} dias')
    if d.get('erro_atividades'):
        st.error(f'Activity tracking não respondeu (as posições abaixo estão certas): {d["erro_atividades"]}')
    if d['nao_achadas']:
        na = d['nao_achadas']
        st.warning(f'{len(na)} order(s) não encontrada(s): ' + ', '.join(na[:40]) + ('…' if len(na) > 40 else ''))

    cartons = [l for l in d['linhas'] if l.get('Carton')]
    comum.metricas([(len({l['Delivery'] for l in d['linhas']}), 'Orders encontradas'), (len(cartons), 'Cartons'),
                    (sum(1 for l in cartons if l.get('Transaction ID')), 'Cartons com atividade'),
                    (len(d['atividades']), f'Atividades ({d["dias"]} dias)'), (len(d['nao_achadas']), 'Não encontradas')])

    # ------------------------------------------------------------ cartons
    st.subheader('Cartons')
    q = st.text_input('Buscar', placeholder='Order, carton, posição, transação, criteria…', key='r_q')
    qq = (q or '').strip().lower()
    ls = [l for l in d['linhas'] if not qq or any(qq in str(l.get(c) or '').lower() for c in R_COLS)]
    tab = pd.DataFrame([{**{c: l.get(c) for c in R_COLS}, 'Data Atividade': comum.data_hora(l.get('Data Atividade')),
                         'Transaction ID': l.get('Transaction ID') or 'sem atividade'} for l in ls], columns=R_COLS)
    if tab.empty:
        st.info('Nenhum carton.')
        return
    ev = comum.tabela(tab, altura=min(36 * (len(tab) + 1) + 4, 500), on_select='rerun', selection_mode='single-row',
                      key=f'r_tab_{ss.get("r_limpa", 0)}', column_config={'Delivery': st.column_config.TextColumn(pinned=True)})
    st.caption('Clique numa linha para ver as atividades dela.')
    comum.baixar_csv(tab, 'rastreio_cartons')

    # ------------------------------------------------------------ activity tracking
    i = comum.linha_escolhida(ev)
    atv, rot = d['atividades'], 'todas as orders'
    if i is not None and i < len(ls):
        carton, order = ls[i].get('Carton') or '', ls[i].get('Delivery')
        do_carton = [a for a in atv if carton and a.get('container') == carton]
        atv = do_carton or [a for a in atv if a.get('pedido') == order]
        rot = f'carton {carton}' if do_carton else f'order {order}'
    st.subheader('Activity tracking')
    q2 = st.text_input('Buscar', placeholder='Transação, criteria, usuário, tarefa…', key='r_q2')
    q2 = (q2 or '').strip().lower()
    if q2:
        atv = [a for a in atv if any(q2 in str(a.get(k) or '').lower() for k, _ in A_COLS)]
    st.caption(f'{rot} · {comum.fmt(len(atv))} linha(s)')
    ta = pd.DataFrame([{t: (comum.data_hora(a.get(k)) if k == 'quando' else a.get(k)) for k, t in A_COLS} for a in atv],
                      columns=[t for _, t in A_COLS])
    if ta.empty:
        st.info('Nenhuma atividade encontrada nesse período.')
        return
    comum.tabela(ta, altura=min(36 * (len(ta) + 1) + 4, 500))
    comum.baixar_csv(ta, 'activity_tracking')
