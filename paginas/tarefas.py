# -*- coding: utf-8 -*-
"""Tarefas B2C · PP · BYOrder · Persona (execução + Work Release/RFCM) por cliente, status e andar."""
from collections import defaultdict

import pandas as pd
import streamlit as st

from pedidos.dados import TIPOS, ordem_andar, ordem_status

from . import comum

MOSTRAR = ['Todos', 'Ready For Assignment', 'Held', 'RFCM']          # status que entram na conta (Todos = total)
MEDIDAS = {'tarefas': 'Tarefas', 'pecas': 'Peças', 'pedidos': 'Pedidos'}
PECAS = {'todas': 'Todas', 'completed': 'Completed', 'progresso': 'In Progress'}


def faltam_bipar(l):
    """Só a tarefa In Progress tem peça "faltando bipar"."""
    return l['faltam'] if l['status'] == 'In Progress' else 0.0


def bipadas(l):
    """Peças já bipadas (Completed): quantidade − o que falta."""
    return max(l['pecas'] - l['faltam'], 0.0)


class Soma:
    """Tarefas e pedidos distintos; peças: todas, já bipadas (Completed) e a bipar (In Progress)."""
    __slots__ = ('t', 'p', 'pecas', 'completed', 'progresso')

    def __init__(self):
        self.t, self.p, self.pecas, self.completed, self.progresso = set(), set(), 0.0, 0.0, 0.0

    def add(self, l):
        self.t.add(l['origem'] + l['tarefa'])
        self.pecas += l['pecas']
        self.completed += bipadas(l)
        self.progresso += faltam_bipar(l)
        self.p.update(x for x in l['lista_pedidos'].split(',') if x)

    def valor(self, m):
        return {'tarefas': len(self.t), 'pecas': self.pecas, 'completed': self.completed, 'progresso': self.progresso,
                'pedidos': len(self.p)}[m]


def filtrar(linhas, f, ignorar=None):
    return [l for l in linhas
            if (ignorar == 'tipo' or f['tipo'] == 'Todos' or l['tipo'] == f['tipo'])
            and (ignorar == 'origem' or f['origem'] == 'Todas' or l['origem'] == f['origem'])
            and (ignorar == 'status' or not f['status'] or l['status'] in f['status'])
            and (ignorar == 'andar' or not f['andar'] or l['andar'] in f['andar'])
            and (ignorar == 'cliente' or not f['cliente'] or l['cliente'] in f['cliente'])
            and (ignorar == 'mostrar' or f['mostrar'] == 'Todos' or l['status'] == f['mostrar'])]


def contar(linhas, campo):
    m = defaultdict(set)
    for l in linhas:
        m[l[campo]].add(l['origem'] + l['tarefa'])
    return {k: len(v) for k, v in m.items()}


def filtros(linhas):
    ss = st.session_state
    f = {'tipo': ss.get('t_tipo') or 'Todos', 'origem': ss.get('t_origem') or 'Todas', 'status': ss.get('t_status') or [],
         'andar': ss.get('t_andar') or [], 'cliente': ss.get('t_cliente') or [], 'mostrar': ss.get('t_mostrar') or 'Todos'}
    # cada filtro conta as tarefas ignorando a si mesmo (como no painel em Go)
    n = {c: contar(filtrar(linhas, f, c), c) for c in ('tipo', 'origem', 'status', 'andar', 'cliente')}
    n['mostrar'] = contar(filtrar(linhas, f, 'mostrar'), 'status')
    rot = lambda campo: (lambda v: f'{v} · {comum.fmt(n[campo].get(v, 0))}')  # noqa: E731

    c1, c2, c3 = st.columns([3, 2, 3])
    c1.segmented_control('Tipo', ['Todos'] + TIPOS, key='t_tipo', default='Todos',
                         format_func=lambda v: f'Todos · {comum.fmt(sum(n["tipo"].values()))}' if v == 'Todos' else rot('tipo')(v))
    c2.segmented_control('Origem', ['Todas', 'Execução', 'Release'], key='t_origem', default='Todas',
                         format_func=lambda v: v if v == 'Todas' else (rot('origem')(v) if v == 'Execução' else f'Release (RFCM) · {comum.fmt(n["origem"].get(v, 0))}'))
    c3.segmented_control('Mostrar', MOSTRAR, key='t_mostrar', default='Todos',
                         format_func=lambda v: f'{v} · {comum.fmt(sum(n["mostrar"].values()) if v == "Todos" else n["mostrar"].get(v, 0))}')
    c1, c2, _ = st.columns([2, 3, 3])
    c1.segmented_control('Contar por', list(MEDIDAS), key='t_medida', default='tarefas', format_func=MEDIDAS.get)
    if (ss.get('t_medida') or 'tarefas') == 'pecas':
        c2.segmented_control('Peças', list(PECAS), key='t_pecas', default='todas', format_func=PECAS.get,
                             help='Completed: peças já bipadas · In Progress: peças das tarefas In Progress que ainda faltam bipar')

    sts = sorted({l['status'] for l in linhas}, key=lambda s: (ordem_status(s), s))
    ands = sorted({l['andar'] for l in linhas}, key=ordem_andar)
    c1, c2 = st.columns([3, 2])
    c1.pills('Status', sts, selection_mode='multi', key='t_status', format_func=rot('status'))
    c2.pills('Andar', ands, selection_mode='multi', key='t_andar', format_func=rot('andar'))
    clis = sorted({l['cliente'] for l in linhas}, key=lambda c: (-n['cliente'].get(c, 0), c))
    st.pills('Cliente', clis, selection_mode='multi', key='t_cliente', format_func=rot('cliente'))
    f.update(status=ss.get('t_status') or [], andar=ss.get('t_andar') or [], cliente=ss.get('t_cliente') or [],
             tipo=ss.get('t_tipo') or 'Todos', origem=ss.get('t_origem') or 'Todas', mostrar=ss.get('t_mostrar') or 'Todos')
    return f, ands


def pivo(ls, ands, f, metrica):
    """Cliente (e, aberto, cada status) × andar. Devolve o DataFrame e a chave (cliente, status) de cada linha."""
    col_and = [a for a in ands if not f['andar'] or a in f['andar']]
    por = {}
    tot_and, geral = defaultdict(Soma), Soma()
    for l in ls:
        c = por.setdefault(l['cliente'], {'tot': Soma(), 'and': defaultdict(Soma), 'st': {}})
        c['tot'].add(l)
        c['and'][l['andar']].add(l)
        s = c['st'].setdefault(l['status'], {'tot': Soma(), 'and': defaultdict(Soma)})
        s['tot'].add(l)
        s['and'][l['andar']].add(l)
        tot_and[l['andar']].add(l)
        geral.add(l)
    clientes = sorted(por, key=lambda c: (-por[c]['tot'].valor(metrica), c))

    abertos = comum.abertos('t_abertos')
    v = lambda s: (comum.fmt(s.valor(metrica)) if s and s.valor(metrica) else '·')  # noqa: E731
    linhas, chaves = [], []
    for c in clientes:
        x = por[c]
        linhas.append({'Cliente / status': ('▾ ' if c in abertos else '▸ ') + c, **{a: v(x['and'].get(a)) for a in col_and}, 'Total': v(x['tot'])})
        chaves.append((c, None))
        if c in abertos:
            for s in sorted(x['st'], key=lambda s: (ordem_status(s), s)):
                y = x['st'][s]
                linhas.append({'Cliente / status': '      ' + s, **{a: v(y['and'].get(a)) for a in col_and}, 'Total': v(y['tot'])})
                chaves.append((c, s))
    linhas.append({'Cliente / status': 'Total', **{a: v(tot_and.get(a)) for a in col_and}, 'Total': v(geral)})
    chaves.append((None, None))
    return pd.DataFrame(linhas), chaves, clientes, col_and, geral


def lista_por_tarefa(ls):
    """Junta por tarefa (uma tarefa pode ter vários andares/clientes)."""
    m = {}
    for l in ls:
        k = l['origem'] + l['tarefa']
        x = m.get(k)
        if x is None:
            x = m[k] = {**l, 'andares': set(), 'clientes': set(), 'pecas': 0.0, 'bipadas': 0.0, 'faltam': 0.0, 'linhas': 0, 'peds': set()}
        x['andares'].add(l['andar'])
        x['clientes'].add(l['cliente'])
        x['pecas'] += l['pecas']
        x['faltam'] += faltam_bipar(l)
        x['bipadas'] += bipadas(l)
        x['linhas'] += l['linhas']
        x['peds'].update(p for p in l['lista_pedidos'].split(',') if p)
    return sorted(m.values(), key=lambda x: x['criada'] or '')


def limpar():
    st.session_state['t_cel'] = None
    st.session_state['t_busca'] = ''


@st.fragment(run_every=120)
def conteudo():
    res, em = comum.ler_tarefas()
    if res is None:
        return
    linhas = res['linhas']
    st.caption(f'{comum.quando_txt(em)} · tarefas abertas criadas nos últimos {res["dias"]} dias · atualiza a cada 2 min')
    if res.get('erro_release'):
        st.warning(f'As tarefas do Work Release (RFCM) não vieram: {res["erro_release"]}. As de execução estão abaixo.')

    f, ands = filtros(linhas)
    ss = st.session_state
    metrica = ss.get('t_medida') or 'tarefas'
    if metrica == 'pecas' and (ss.get('t_pecas') or 'todas') != 'todas':
        metrica = ss['t_pecas']
    ls = filtrar(linhas, f)
    if metrica == 'completed':      # só o que já tem peça bipada
        ls = [l for l in ls if bipadas(l) > 0]
    elif metrica == 'progresso':    # só tarefas In Progress com peça ainda por bipar
        ls = [l for l in ls if faltam_bipar(l) > 0]
    df, chaves, clientes, col_and, geral = pivo(ls, ands, f, metrica)
    comum.metricas([(len(geral.t), 'Tarefas'), (geral.pecas, 'Peças'),
                    (geral.completed, 'Completed', 'Peças já bipadas.'),
                    (geral.progresso, 'In Progress', 'Peças das tarefas In Progress que ainda faltam bipar.'),
                    (len(geral.p), 'Pedidos'), (len({l['cliente'] for l in ls}), 'Clientes')])

    st.subheader('Por cliente, status e andar')
    if not clientes:
        st.info('Nenhuma tarefa com esses filtros.')
        return
    comum.botoes_expandir('t_abertos', clientes, 't')
    df, chaves, *_ = pivo(ls, ands, f, metrica)   # de novo: os botões podem ter aberto ou fechado clientes

    # filtro escolhido (cliente, status, andar): o destaque mostra qual célula está valendo
    filtro_cel = st.session_state.get('t_cel')
    marcada = []
    if filtro_cel:
        cli, st_, an = filtro_cel
        for i, k in enumerate(chaves):
            if k == (cli, st_):
                marcada = [(i, an or 'Total')]
    cfg = {c: st.column_config.TextColumn(c, alignment='right', width='small') for c in col_and + ['Total']}
    cfg['Cliente / status'] = st.column_config.TextColumn('Cliente / status', width='medium', pinned=True)
    ev = comum.tabela(comum.destacar(df, celulas=marcada), altura=min(36 * (len(df) + 1) + 4, 560), column_config=cfg,
                      on_select='rerun', selection_mode='single-cell', key=f't_pivo_{st.session_state.get("t_sel", 0)}')
    st.caption('Clique no cliente para abrir ou fechar os status dele · clique num número para listar as tarefas (de novo, tira o filtro).')

    sel = comum.clique(ev, df, 't_sel')
    if sel:
        cli, st_ = chaves[sel[0]]
        if sel[1] == 'Cliente / status':
            if cli and st_ is None:
                comum.alternar('t_abertos', cli)
        elif df.iloc[sel[0]][sel[1]] != '·':
            novo = (cli, st_, None if sel[1] == 'Total' else sel[1])
            st.session_state['t_cel'] = None if novo == filtro_cel else novo
        st.rerun(scope='fragment')

    st.subheader('Tarefas')
    a, b = st.columns([4, 1])
    busca = a.text_input('Buscar', placeholder='Tarefa, pedido, carrinho, usuário…', key='t_busca', label_visibility='collapsed')
    b.button('Limpar seleção', width='stretch', on_click=limpar)   # callback: roda antes de o campo de busca existir
    out = ls
    if filtro_cel:
        c, s, an = filtro_cel
        out = [l for l in out if (not c or l['cliente'] == c) and (not s or l['status'] == s) and (not an or l['andar'] == an)]
    q = (busca or '').strip().lower()
    if q:
        out = [l for l in out if q in ' '.join((l['tarefa'], l['carrinho'], l['usuario'], l['lista_pedidos'], l['cliente'], l['grupo'])).lower()]
    lista = lista_por_tarefa(out)
    rot_sel = ' · '.join(x for x in filtro_cel if x) if filtro_cel else ''
    st.caption(f'**{comum.fmt(len(lista))} tarefas**' + (f' · {rot_sel or "total"}' if filtro_cel else ''))
    tab = pd.DataFrame([{
        'Tarefa': x['tarefa'], 'Tipo': x['tipo'], 'Origem': 'Release' if x['origem'] == 'Release' else 'Execução', 'Status': x['status'],
        'Cliente(s)': ', '.join(sorted(x['clientes'])), 'Andar(es)': ', '.join(sorted(x['andares'], key=ordem_andar)),
        'Peças': x['pecas'], 'Completed': x['bipadas'], 'Faltam bipar': comum.fmt(x['faltam']) if x['status'] == 'In Progress' else '', 'Pedidos': len(x['peds']), 'Carrinho': x['carrinho'],
        'Usuário': x['usuario'], 'Grupo': x['grupo'], 'Idade': comum.idade(x['criada']),
        'Lista de pedidos': ' '.join(sorted(x['peds'])), 'Transação': x['transacao'], 'Criada': comum.data_hora(x['criada']),
    } for x in lista])
    if tab.empty:
        st.info('Nenhuma tarefa nessa seleção.')
        return
    comum.tabela(tab, altura=min(36 * (len(tab) + 1) + 4, 600), column_config={
        'Tarefa': st.column_config.TextColumn(pinned=True),
        'Completed': st.column_config.NumberColumn(help='Peças já bipadas', format='%d'),
        'Peças': st.column_config.NumberColumn(format='%d'), 'Faltam bipar': st.column_config.TextColumn(alignment='right', help='Só nas tarefas In Progress: peças que ainda não foram bipadas'),
        'Lista de pedidos': st.column_config.TextColumn(width='medium')})
    comum.baixar_csv(tab, 'tarefas')


def pagina():
    st.title('Tarefas')
    st.caption('B2C · PP · BYOrder · Persona, na execução e no Work Release (RFCM), por cliente, status e andar.')
    conteudo()

