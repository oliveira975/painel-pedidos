# -*- coding: utf-8 -*-
"""Pedidos Packed: onde estão os cartons (Posição Atual) e a coluna Análise da planilha, por cliente."""
from collections import defaultdict

import pandas as pd
import streamlit as st

from pedidos import config
from pedidos.dados import eh_b2b, ids_colados, ordem_hora

from . import comum

COL_CURTAS = ['Delivery', 'Cliente', 'Análise', 'Posicao Atual', 'Hora', 'Status Carton', 'Criteria', 'Carton', 'Status Minimo Delivery',
              'Status Maximo Delivery', 'Nota Fiscal', 'Tipo de Pedido', 'Transportadora', 'Quantidade', 'Posicao Anterior', 'Data de UpDate']
# Gaylord's (GP): por GP e horário · Paper Pro: por horário · Impressoras PutWall: por impressora e horário
GRUPOS = [("Em Gaylord's de Expedição", 'GP'), ('Induzir Na PaPer Pro', None), ('Impressoras PutWall', 'Impressora')]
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
                b2b = [i for i in ids if eh_b2b(i)]
                ids = [i for i in ids if not eh_b2b(i)]
                ss['p_b2b_fora'] = len(b2b)
                if not ids:
                    st.error('Cole ao menos um número de delivery (B2C).' + ((' O colado é B2B (começa com 7).' if len(b2b) == 1 else f' Os {len(b2b)} colados são B2B (começam com 7).') if b2b else ''))
                elif len(ids) > config.MAX_DELIVERIES:
                    st.error(f'No máximo {config.MAX_DELIVERIES} deliveries por vez.')
                else:
                    ss['p_busca'] = ('lista', tuple(ids))
    b = ss['p_busca']
    if b[0] == 'auto':
        res, em = comum.ler_packed(b[1], b[2])
        desc = f'cartons {"Packed, Picked e Packing" if b[2] else "Packed"} criados nos últimos {b[1]} dias · sem B2B'
    else:
        res, em = comum.ler_lista(b[1])
        desc = f'{len(b[1])} deliveries colados'
        if ss.get('p_b2b_fora'):
            desc += f' · {ss["p_b2b_fora"]} B2B ignorados (começam com 7)'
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


def tabela_grupo(ls, analise, rotulo_pos, abertos):
    """Linhas de um grupo (Gaylord's / Paper Pro / Impressoras) e a chave (análise, posição, hora) de cada uma."""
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
        col = f'{rotulo_pos} / horário'
        for p in sorted(m):
            aberto = (analise, p) in abertos
            linhas.append({col: ('▾ ' if aberto else '▸ ') + p, **tds(m[p]['tot'])})
            chaves.append((analise, p, None))
            if aberto:
                for h in sorted(m[p]['h'], key=ordem_hora, reverse=True):
                    linhas.append({col: '      ' + h, **tds(m[p]['h'][h])})
                    chaves.append((analise, p, h))
        posicoes = list(m)
    else:
        m = defaultdict(Soma)
        for l in ls:
            m[l['Hora']].add(l)
            tot.add(l)
        col = 'Horário'
        for h in sorted(m, key=ordem_hora, reverse=True):
            linhas.append({col: h, **tds(m[h])})
            chaves.append((analise, None, h))
        posicoes = []
    linhas.append({col: 'Total', **tds(tot)})
    chaves.append((analise, None, None))
    return pd.DataFrame(linhas), chaves, col, posicoes


def grupos(ls):
    """Gaylord's de Expedição, Induzir Na PaPer Pro e Impressoras PutWall. Clique na posição abre ou fecha os horários dela;
    clique num número lista os cartons daquela linha (de novo, tira o filtro)."""
    ss = st.session_state
    st.subheader("Gaylord's de Expedição · Paper Pro · Impressoras PutWall")
    st.caption('Por posição e horário da última atualização do carton. Clique na posição para abrir ou fechar os horários · '
               'clique num número para listar os cartons (de novo, tira o filtro).')
    cols = st.columns(3)
    for col, (an, rot_pos) in zip(cols, GRUPOS):
        with col:
            g = [l for l in ls if l['Análise'] == an and l.get('Carton')]
            peds = {l['Delivery'] for l in g}
            st.markdown(f'**{an}**' + (f' · {comum.fmt(len(peds))} pedidos · {comum.fmt(len(g))} cartons' if g else ''))
            if not g:
                st.caption('Nenhum carton.')
                continue
            if rot_pos:
                todos = {(an, l.get('Posicao Atual') or SEM_POS) for l in g}
                comum.botao_alternar_tudo('p_g_ab', todos, f'p_g_{an}')
            df, chaves, col_nome, _ = tabela_grupo(g, an, rot_pos, comum.abertos('p_g_ab'))
            escolhido = ss.get('p_grupo')
            marcadas = [i for i, k in enumerate(chaves) if k == escolhido]
            ev = comum.tabela(comum.destacar(df, linhas=marcadas), altura=min(36 * (len(df) + 1) + 4, 420), on_select='rerun',
                              selection_mode='single-cell', key=f'p_g_{an}_{ss.get("p_sel", 0)}',
                              column_config={'Peças': st.column_config.NumberColumn(format='%d')})
            sel = comum.clique(ev, df, 'p_sel')
            if sel:
                k = chaves[sel[0]]
                if sel[1] == col_nome and rot_pos and k[1] is not None and k[2] is None:
                    comum.alternar('p_g_ab', (an, k[1]))
                else:
                    ss['p_grupo'] = None if k == escolhido else k
                    ss['p_cel'] = None   # como no painel em Go: um filtro troca o outro
                st.rerun()


def onde_estao(ls, clientes):
    """Posição atual dos cartons por cliente. Clique no cliente abre ou fecha as posições dele."""
    ss = st.session_state
    with st.expander('Onde estão · posição atual dos cartons por cliente', expanded=True):
        onde = defaultdict(lambda: defaultdict(Soma))
        for l in ls:
            if l.get('Carton'):
                onde[l['Cliente']][l.get('Posicao Atual') or SEM_POS].add(l)
        com_carton = [c for c in clientes if c in onde]
        if not com_carton:
            st.caption('Nenhum carton.')
            return
        comum.botoes_expandir('p_onde_ab', com_carton, 'p_onde')
        abertos = comum.abertos('p_onde_ab')
        linhas, chaves = [], []
        for c in com_carton:
            pos = sorted(onde[c].items(), key=lambda kv: -kv[1].cartons)
            tot = Soma()
            for _, x in pos:
                tot.cartons += x.cartons
                tot.pecas += x.pecas
                tot.peds |= x.peds
            linhas.append({'Cliente / posição atual': ('▾ ' if c in abertos else '▸ ') + c, 'Posições': len(pos), 'Cartons': tot.cartons,
                           'Pedidos': len(tot.peds), 'Peças': tot.pecas})
            chaves.append(c)
            if c in abertos:
                for p, x in pos:
                    linhas.append({'Cliente / posição atual': '      ' + p, 'Posições': '', 'Cartons': x.cartons,
                                   'Pedidos': len(x.peds), 'Peças': x.pecas})
                    chaves.append(None)
        df = pd.DataFrame(linhas)
        df['Posições'] = df['Posições'].astype(str)   # vazio nas linhas de posição (nulo aparece como "None")
        ev = comum.tabela(df, altura=min(36 * (len(df) + 1) + 4, 520), on_select='rerun', selection_mode='single-cell',
                          key=f'p_onde_{ss.get("p_sel", 0)}', column_config={'Peças': st.column_config.NumberColumn(format='%d'),
                                                                       'Posições': st.column_config.TextColumn(alignment='right')})
        st.caption('Clique no cliente para abrir ou fechar as posições dele.')
        sel = comum.clique(ev, df, 'p_sel')
        if sel:
            if chaves[sel[0]]:
                comum.alternar('p_onde_ab', chaves[sel[0]])
            st.rerun()


def limpar():
    ss = st.session_state
    ss['p_cel'] = None
    ss['p_grupo'] = None
    ss['p_q'] = ''
    ss['p_limpa'] = ss.get('p_limpa', 0) + 1


def pagina():
    st.title('Pedidos Packed')
    st.caption('Onde estão os cartons Packed (Posição Atual) e a Análise da planilha, por cliente.')
    res, em, desc = busca()
    if res is None:
        return
    ss = st.session_state
    n = ss.get('p_limpa', 0)   # muda para limpar os filtros de cliente e análise
    todas = res['linhas']
    st.caption(f'{comum.quando_txt(em)} · {desc}')
    if res.get('erro_atividades'):
        st.warning('Activity tracking não respondeu: a Criteria ficou vazia e a regra B2C_LABEL (Impressoras PutWall) '
                   f'não foi aplicada. {res["erro_atividades"]}')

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
    filtro_pivo = ss.get('p_cel')
    marcada = []
    if filtro_pivo:
        fc, fa = filtro_pivo
        for i, c in enumerate(df['Cliente']):
            if c == (fc or 'Total'):
                marcada = [(i, fa or 'Total')]
    cfg = {a: st.column_config.TextColumn(a, alignment='right') for a in analises + ['Total']}
    cfg['Cliente'] = st.column_config.TextColumn('Cliente', pinned=True)
    ev = comum.tabela(comum.destacar(df, celulas=marcada), altura=min(36 * (len(df) + 1) + 4, 520), column_config=cfg,
                      on_select='rerun', selection_mode='single-cell', key=f'p_pivo_{ss.get("p_sel", 0)}')
    st.caption('Pedidos (deliveries). Clique num número para listar os cartons (de novo, tira o filtro).')
    sel = comum.clique(ev, df, 'p_sel')
    if sel:
        if sel[1] != 'Cliente' and df.iloc[sel[0]][sel[1]] != '·':
            c = df.iloc[sel[0]]['Cliente']
            novo = (None if c == 'Total' else c, None if sel[1] == 'Total' else sel[1])
            ss['p_cel'] = None if novo == filtro_pivo else novo
            ss['p_grupo'] = None
        st.rerun()

    grupos(ls)
    filtro_grupo = ss.get('p_grupo')
    onde_estao(ls, clientes)

    # ------------------------------------------------------------ cartons
    st.subheader('Cartons')
    a, b, c, d = st.columns([3, 2, 2, 1], vertical_alignment='bottom')
    q = a.text_input('Buscar', placeholder='Delivery, carton, posição, tracking…', key='p_q')
    f_cli = b.selectbox('Cliente', ['Todos os clientes'] + sorted({l['Cliente'] for l in ls}), key=f'p_sel_cli_{n}')
    f_an = c.selectbox('Análise', ['Todas as análises'] + sorted({l['Análise'] for l in ls}), key=f'p_sel_an_{n}')
    d.button('Limpar seleção', width='stretch', on_click=limpar)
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
