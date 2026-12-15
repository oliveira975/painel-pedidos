# -*- coding: utf-8 -*-
"""Pedidos Packed: onde estão os cartons (Posição Atual) e a coluna Análise da planilha, por cliente."""
from collections import defaultdict

import pandas as pd
import streamlit as st

from pedidos import config
from pedidos.dados import ids_colados, ordem_hora

from . import comum

COL_CURTAS = ['Delivery', 'Cliente', 'Análise', 'Posicao Atual', 'Hora', 'Status Carton', 'Carton', 'Status Minimo Delivery',
              'Status Maximo Delivery', 'Nota Fiscal', 'Tipo de Pedido', 'Transportadora', 'Quantidade', 'Posicao Anterior', 'Data de UpDate']
# GP Expedição: por GP e horário · Induzir Paper Pro: por horário · Impressora: por impressora e horário
GRUPOS = [('GP Expedição', 'GP'), ('Induzir Paper Pro', None), ('Impressora', 'Impressora')]
SEM_POS = '(sem posição)'


def _q(l):
    try:
        return float(l.get('Quantidade') or 0)
    except (TypeError, ValueError):
        return 0.0


class Soma:
    __slots__ = ('cartons', 'peds', 'pecas')

    def __init__(self):
        self.cartons, self.peds, self.pecas = 0, set(), 0.0

    def add(self, l):
        self.cartons += 1
        self.peds.add(l.get('Delivery'))
        self.pecas += _q(l)


def busca():
    """Os parâmetros da busca ficam na sessão; o automático (30 dias, só Packed) já abre carregado."""
    ss = st.session_state
    ss.setdefault('p_busca', ('auto', 30, False))
    modo = st.segmented_control('Origem dos pedidos', ['auto', 'lista'], default='auto', key='p_modo',
                                format_func={'auto': 'Automático (cartons Packed)', 'lista': 'Colar deliveries'}.get) or 'auto'
    if modo == 'auto':
        with st.form('p_form_auto', border=False):
            a, b, c = st.columns([1, 2, 1], vertical_alignment='bottom')
            dias = a.number_input('Cartons criados nos últimos (dias)', 1, 120, value=30)
            picked = b.checkbox('Incluir Picked/Packing (PutWall)')
            if c.form_submit_button('Buscar', type='primary', width='stretch'):
                ss['p_busca'] = ('auto', int(dias), bool(picked))
                comum._packed.clear()
    else:
        with st.form('p_form_lista', border=False):
            txt = st.text_area('Deliveries', placeholder='Cole os números de delivery (um por linha, ou separados por vírgula/espaço)',
                               height=110, label_visibility='collapsed')
            if st.form_submit_button('Buscar esses deliveries', type='primary'):
                ids = ids_colados(txt)
                if not ids:
                    st.error('Cole ao menos um número de delivery.')
                elif len(ids) > config.MAX_DELIVERIES:
                    st.error(f'No máximo {config.MAX_DELIVERIES} deliveries por vez.')
                else:
                    ss['p_busca'] = ('lista', tuple(ids))
    b = ss['p_busca']
    if b[0] == 'auto':
        res, em = comum.ler_packed(b[1], b[2])
        desc = f'cartons {"Packed, Picked e Packing" if b[2] else "Packed"} criados nos últimos {b[1]} dias'
    else:
        res, em = comum.ler_lista(b[1])
        desc = f'{len(b[1])} deliveries colados'
    return res, em, desc


def pivo_analise(ls):
    conta = defaultdict(set)
    for l in ls:
        c, a, d = l['Cliente'], l['Análise'], l['Delivery']
        for k in ((c, a), (c, None), (None, a), (None, None)):
            conta[k].add(d)
    analises = sorted({l['Análise'] for l in ls}, key=lambda a: -len(conta[(None, a)]))
    clientes = sorted({l['Cliente'] for l in ls}, key=lambda c: -len(conta[(c, None)]))
    v = lambda k: comum.fmt(len(conta[k])) if conta.get(k) else '·'  # noqa: E731
    linhas = [{'Cliente': c, **{a: v((c, a)) for a in analises}, 'Total': v((c, None))} for c in clientes]
    linhas.append({'Cliente': 'Total', **{a: v((None, a)) for a in analises}, 'Total': v((None, None))})
    return pd.DataFrame(linhas), clientes, analises


def tabela_grupo(ls, analise, rotulo_pos, abrir):
    """Linhas de um grupo (GP / Paper Pro / Impressora) e a chave (análise, posição, hora) de cada uma."""
    tot = Soma()
    linhas, chaves = [], []
    tds = lambda s: {'Pedidos': len(s.peds), 'Cartons': s.cartons, 'Peças': s.pecas}  # noqa: E731
    if rotulo_pos:
        m = {}
        for l in ls:
            p = l.get('Posicao Atual') or SEM_POS
            x = m.setdefault(p, {'tot': Soma(), 'h': defaultdict(Soma)})
            x['tot'].add(l)
            x['h'][l['Hora']].add(l)
            tot.add(l)
        for p in sorted(m):
            linhas.append({f'{rotulo_pos} / horário': ('▾ ' if abrir else '▸ ') + p, **tds(m[p]['tot'])})
            chaves.append((analise, p, None))
            if abrir:
                for h in sorted(m[p]['h'], key=ordem_hora, reverse=True):
                    linhas.append({f'{rotulo_pos} / horário': '      ' + h, **tds(m[p]['h'][h])})
                    chaves.append((analise, p, h))
        col = f'{rotulo_pos} / horário'
    else:
        m = defaultdict(Soma)
        for l in ls:
            m[l['Hora']].add(l)
            tot.add(l)
        for h in sorted(m, key=ordem_hora, reverse=True):
            linhas.append({'Horário': h, **tds(m[h])})
            chaves.append((analise, None, h))
        col = 'Horário'
    linhas.append({col: 'Total', **tds(tot)})
    chaves.append((analise, None, None))
    return pd.DataFrame(linhas), chaves, tot


def grupos(ls, n):
    st.subheader('GP Expedição · Induzir Paper Pro · Impressora')
    st.caption('Por posição e horário da última atualização do carton. Clique numa linha para listar os cartons dela.')
    escolhido = None
    cols = st.columns(3)
    for col, (an, rot_pos) in zip(cols, GRUPOS):
        with col:
            g = [l for l in ls if l['Análise'] == an and l.get('Carton')]
            if not g:
                st.markdown(f'**{an}**')
                st.caption('Nenhum carton.')
                continue
            peds = {l['Delivery'] for l in g}
            st.markdown(f'**{an}** · {comum.fmt(len(peds))} pedidos · {comum.fmt(len(g))} cartons')
            abrir = st.toggle('por horário', key=f'p_abrir_{an}', value=False) if rot_pos else False
            df, chaves, _ = tabela_grupo(g, an, rot_pos, abrir)
            ev = comum.tabela(df, altura=min(36 * (len(df) + 1) + 4, 420), on_select='rerun', selection_mode='single-row',
                              key=f'p_g_{an}_{n}', column_config={'Peças': st.column_config.NumberColumn(format='%d')})
            i = comum.linha_escolhida(ev)
            if i is not None and i < len(chaves):
                escolhido = chaves[i]
    return escolhido


def onde_estao(ls, clientes):
    with st.expander('Onde estão · posição atual dos cartons por cliente', expanded=True):
        abrir = st.toggle('Abrir as posições de cada cliente', key='p_onde_abrir')
        onde = defaultdict(lambda: defaultdict(Soma))
        for l in ls:
            if l.get('Carton'):
                onde[l['Cliente']][l.get('Posicao Atual') or SEM_POS].add(l)
        linhas = []
        for c in [c for c in clientes if c in onde]:
            pos = sorted(onde[c].items(), key=lambda kv: -kv[1].cartons)
            tot = Soma()
            for _, x in pos:
                tot.cartons += x.cartons
                tot.pecas += x.pecas
                tot.peds |= x.peds
            linhas.append({'Cliente / posição atual': ('▾ ' if abrir else '▸ ') + c, 'Posições': len(pos), 'Cartons': tot.cartons,
                           'Pedidos': len(tot.peds), 'Peças': tot.pecas})
            if abrir:
                linhas += [{'Cliente / posição atual': '      ' + p, 'Posições': None, 'Cartons': x.cartons, 'Pedidos': len(x.peds),
                            'Peças': x.pecas} for p, x in pos]
        if linhas:
            df = pd.DataFrame(linhas)
            df['Posições'] = df['Posições'].astype('Int64')
            comum.tabela(df, altura=min(36 * (len(df) + 1) + 4, 520), column_config={'Peças': st.column_config.NumberColumn(format='%d')})
        else:
            st.caption('Nenhum carton.')


def pagina():
    st.title('Pedidos Packed')
    st.caption('Onde estão os cartons Packed (Posição Atual) e a Análise da planilha, por cliente.')
    res, em, desc = busca()
    if res is None:
        return
    ss = st.session_state
    n = ss.get('p_limpa', 0)   # muda para limpar as seleções das tabelas
    todas = res['linhas']
    st.caption(f'{comum.quando_txt(em)} · {desc}')

    peds_cli = defaultdict(set)
    for l in todas:
        peds_cli[l['Cliente']].add(l['Delivery'])
    clis = sorted(peds_cli, key=lambda c: (-len(peds_cli[c]), c))
    sel_cli = st.pills('Cliente', clis, selection_mode='multi', key=f'p_clientes_{n}',
                       format_func=lambda c: f'{c} · {comum.fmt(len(peds_cli[c]))}')
    ls = [l for l in todas if not sel_cli or l['Cliente'] in sel_cli]

    peds = {l['Delivery'] for l in ls}
    sem_nf = {l['Delivery'] for l in ls if l.get('Nota Fiscal') == 'Sem NF'}
    comum.metricas([(len(peds), 'Pedidos'), (sum(1 for l in ls if l.get('Carton')), 'Cartons'), (sum(_q(l) for l in ls), 'Peças'),
                    (len(sem_nf), 'Pedidos sem NF'), (sum(1 for l in ls if not l.get('Posicao Atual')), 'Cartons sem posição atual')])
    if not ls:
        st.info('Nenhum pedido.')
        return

    st.subheader('Por cliente e análise')
    df, clientes, analises = pivo_analise(ls)
    cfg = {a: st.column_config.TextColumn(a, alignment='right') for a in analises + ['Total']}
    cfg['Cliente'] = st.column_config.TextColumn('Cliente', pinned=True)
    ev = comum.tabela(df, altura=min(36 * (len(df) + 1) + 4, 520), column_config=cfg, on_select='rerun',
                      selection_mode='single-cell', key=f'p_pivo_{n}')
    st.caption('Pedidos (deliveries). Clique num número para listar os cartons.')
    sel = comum.celula_escolhida(ev, df)
    filtro_pivo = None
    if sel and sel[1] != 'Cliente' and sel[0] < len(df):
        c = df.iloc[sel[0]]['Cliente']
        filtro_pivo = (None if c == 'Total' else c, None if sel[1] == 'Total' else sel[1])

    filtro_grupo = grupos(ls, n)
    onde_estao(ls, clientes)

    # ------------------------------------------------------------ cartons
    st.subheader('Cartons')
    a, b, c, d = st.columns([3, 2, 2, 1], vertical_alignment='bottom')
    q = a.text_input('Buscar', placeholder='Delivery, carton, posição, tracking…', key='p_q')
    f_cli = b.selectbox('Cliente', ['Todos os clientes'] + sorted({l['Cliente'] for l in ls}), key=f'p_sel_cli_{n}')
    f_an = c.selectbox('Análise', ['Todas as análises'] + sorted({l['Análise'] for l in ls}), key=f'p_sel_an_{n}')
    if d.button('Limpar seleção', width='stretch'):
        ss['p_limpa'] = n + 1
        ss['p_q'] = ''
        st.rerun()
    todas_cols = st.checkbox('Todas as colunas', key='p_todas')

    out = ls
    rotulos = []
    if filtro_pivo:
        fc, fa = filtro_pivo
        out = [l for l in out if (not fc or l['Cliente'] == fc) and (not fa or l['Análise'] == fa)]
        rotulos.append(' · '.join(x for x in filtro_pivo if x) or 'total')
    if filtro_grupo:
        an, pos, hora = filtro_grupo
        out = [l for l in out if l['Análise'] == an and (pos is None or (l.get('Posicao Atual') or SEM_POS) == pos)
               and (hora is None or l['Hora'] == hora)]
        rotulos.append(' · '.join(x for x in filtro_grupo if x))
    if f_cli != 'Todos os clientes':
        out = [l for l in out if l['Cliente'] == f_cli]
    if f_an != 'Todas as análises':
        out = [l for l in out if l['Análise'] == f_an]
    qq = (q or '').strip().lower()
    if qq:
        out = [l for l in out if any(qq in str(l.get(k) or '').lower() for k in res['colunas'])]
    cols = res['colunas'] if todas_cols else [x for x in COL_CURTAS if x in res['colunas']]
    st.caption(f'**{comum.fmt(len(out))} cartons · {comum.fmt(len({l["Delivery"] for l in out}))} pedidos**'
               + (f' · {" + ".join(rotulos)}' if rotulos else ''))
    tab = pd.DataFrame(out, columns=res['colunas'])
    comum.tabela(tab[cols], altura=min(36 * (len(tab) + 1) + 4, 600),
                 column_config={'Delivery': st.column_config.TextColumn(pinned=True)})
    comum.baixar_csv(tab, 'pedidos')
