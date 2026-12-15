# -*- coding: utf-8 -*-
"""Tarefas B2C · PP · BYOrder · Persona (execução + Work Release/RFCM) por cliente, status e andar."""
from collections import defaultdict

import pandas as pd
import streamlit as st

from pedidos.dados import TIPOS, ordem_andar, ordem_status

from . import comum

MEDIDAS = {'tarefas': 'Tarefas', 'pecas': 'Peças', 'pedidos': 'Pedidos'}


def faltam_bipar(l):
    """Só a tarefa In Progress tem peça "faltando bipar"."""
    return l['faltam'] if l['status'] == 'In Progress' else 0.0


class Soma:
    """Tarefas e pedidos distintos; peças: todas, das tarefas Completed e das tarefas In Progress."""
    __slots__ = ('t', 'p', 'pecas', 'completed', 'progresso')

    def __init__(self):
        self.t, self.p, self.pecas, self.completed, self.progresso = set(), set(), 0.0, 0.0, 0.0

    def add(self, l):
        self.t.add(l['origem'] + l['tarefa'])
        self.pecas += l['pecas']
        self.completed += l['pecas'] if l['status'] == 'Completed' else 0.0     # peças das tarefas Completed
        self.progresso += l['pecas'] if l['status'] == 'In Progress' else 0.0   # peças das tarefas In Progress
        self.p.update(x for x in l['lista_pedidos'].split(',') if x)

    def valor(self, m):
        return {'tarefas': len(self.t), 'pecas': self.pecas, 'completed': self.completed, 'progresso': self.progresso,
                'pedidos': len(self.p)}[m]


def filtrar(linhas, f, ignorar=None):
    return [l for l in linhas
            if (ignorar == 'tipo' or f['tipo'] == 'Todos' or l['tipo'] == f['tipo'])
            and (ignorar == 'origem' or f['origem'] == 'Todas' or l['origem'] == f['origem'])
            # sem status escolhido = o total das abertas (Completed só entra se for escolhido)
            and (ignorar == 'status' or (l['status'] in f['status'] if f['status'] else l['status'] != 'Completed'))
            and (ignorar == 'andar' or not f['andar'] or l['andar'] in f['andar'])
            and (ignorar == 'cliente' or not f['cliente'] or l['cliente'] in f['cliente'])]


def contar(linhas, campo):
    m = defaultdict(set)
    for l in linhas:
        m[l[campo]].add(l['origem'] + l['tarefa'])
    return {k: len(v) for k, v in m.items()}


def status_escolhidos():
    return [x for x in (st.session_state.get('t_status') or []) if x != 'Todos']


def _mostrar_mudou():
    """Todos marca todos os status; desmarcar Todos limpa; desmarcar um status tira o Todos."""
    ss = st.session_state
    novo, antes = ss.get('t_status') or [], ss.get('t_status_antes') or []
    todos = ss.get('t_status_opcoes') or []
    if 'Todos' in novo and 'Todos' not in antes:
        novo = ['Todos'] + todos
    elif 'Todos' in antes and 'Todos' not in novo:
        novo = []
    elif 'Todos' in novo and len([x for x in novo if x != 'Todos']) < len(todos):
        novo = [x for x in novo if x != 'Todos']
    ss['t_status'] = ss['t_status_antes'] = novo


def filtros(linhas):
    ss = st.session_state
    f = {'tipo': ss.get('t_tipo') or 'Todos', 'origem': ss.get('t_origem') or 'Todas', 'status': status_escolhidos(),
         'andar': ss.get('t_andar') or [], 'cliente': ss.get('t_cliente') or []}
    # cada filtro conta as tarefas ignorando a si mesmo (como no painel em Go)
    n = {c: contar(filtrar(linhas, f, c), c) for c in ('tipo', 'origem', 'status', 'andar', 'cliente')}
    rot = lambda campo: (lambda v: f'{v} · {comum.fmt(n[campo].get(v, 0))}')  # noqa: E731

    c1, c2 = st.columns([3, 2])
    c1.segmented_control('Tipo', ['Todos'] + TIPOS, key='t_tipo', default='Todos',
                         format_func=lambda v: f'Todos · {comum.fmt(sum(n["tipo"].values()))}' if v == 'Todos' else rot('tipo')(v))
    c2.segmented_control('Origem', ['Todas', 'Execução', 'Release'], key='t_origem', default='Todas',
                         format_func=lambda v: v if v == 'Todas' else (rot('origem')(v) if v == 'Execução' else f'Release (RFCM) · {comum.fmt(n["origem"].get(v, 0))}'))

    sts = sorted({l['status'] for l in linhas}, key=lambda s: (ordem_status(s), s))
    abertas = sum(v for k, v in n['status'].items() if k != 'Completed')
    c1, c2 = st.columns([3, 2])
    c2.segmented_control('Contar por', list(MEDIDAS), key='t_medida', default='tarefas', format_func=MEDIDAS.get)
    ss['t_status_opcoes'] = sts
    ss['t_status'] = [x for x in (ss.get('t_status') or []) if x == 'Todos' or x in sts]   # status que sumiram saem
    c1.pills('Mostrar', ['Todos'] + sts, selection_mode='multi', key='t_status', on_change=_mostrar_mudou,
             format_func=lambda v: f'Todos · {comum.fmt(sum(n["status"].values()))}' if v == 'Todos' else rot('status')(v),
             help=f'Escolha um ou mais status, ou Todos (marca todos, inclusive Completed). Sem nenhum: o total das '
                  f'tarefas abertas ({comum.fmt(abertas)}). Completed: as terminadas nas últimas horas.')
    ands = sorted({l['andar'] for l in linhas}, key=ordem_andar)
    st.pills('Andar', ands, selection_mode='multi', key='t_andar', format_func=rot('andar'))
    clis = sorted({l['cliente'] for l in linhas}, key=lambda c: (-n['cliente'].get(c, 0), c))
    st.pills('Cliente', clis, selection_mode='multi', key='t_cliente', format_func=rot('cliente'))
    f.update(status=status_escolhidos(), andar=ss.get('t_andar') or [], cliente=ss.get('t_cliente') or [],
             tipo=ss.get('t_tipo') or 'Todos', origem=ss.get('t_origem') or 'Todas')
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
            x = m[k] = {**l, 'andares': set(), 'clientes': set(), 'pecas': 0.0, 'faltam': 0.0, 'linhas': 0, 'peds': set()}
        x['andares'].add(l['andar'])
        x['clientes'].add(l['cliente'])
        x['pecas'] += l['pecas']
        x['faltam'] += faltam_bipar(l)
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
    ss = st.session_state
    metrica = ss.get('t_medida') or 'tarefas'
    # abertas (criadas nos últimos dias) + Completed (atualizadas nas últimas horas); o filtro Status escolhe
    linhas = res['linhas'] + res.get('completed', [])
    com_completed = 'Completed' in status_escolhidos()
    st.caption(f'{comum.quando_txt(em)} · tarefas abertas criadas nos últimos {res["dias"]} dias'
               + (f' · Completed atualizadas nas últimas {res.get("horas", 12)} h' if com_completed else '')
               + ' · atualiza a cada 2 min')
    if res.get('erro_release'):
        st.warning(f'As tarefas do Work Release (RFCM) não vieram: {res["erro_release"]}. As de execução estão abaixo.')
    if com_completed and res.get('erro_completed'):
        st.warning(f'As tarefas Completed não vieram: {res["erro_completed"]}')

    f, ands = filtros(linhas)
    ls = filtrar(linhas, f)
    df, chaves, clientes, col_and, geral = pivo(ls, ands, f, metrica)
    # os cartões Completed e In Progress mostram esses status mesmo sem escolhê-los (com os outros filtros)
    por_status = Soma()
    for l in filtrar(linhas, f, 'status'):
        por_status.add(l)
    h = res.get('horas', 12)
    comum.metricas([(len(geral.t), 'Tarefas'), (geral.pecas, 'Peças'),
                    (por_status.progresso, 'In Progress', 'Peças das tarefas com status In Progress.'),
                    (por_status.completed, 'Completed', f'Peças das tarefas com status Completed nas últimas {h} h.'),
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
        'Peças': x['pecas'], 'Faltam bipar': comum.fmt(x['faltam']) if x['status'] == 'In Progress' else '', 'Pedidos': len(x['peds']), 'Carrinho': x['carrinho'],
        'Usuário': x['usuario'], 'Grupo': x['grupo'], 'Idade': comum.idade(x['criada']),
        'Lista de pedidos': ' '.join(sorted(x['peds'])), 'Transação': x['transacao'], 'Criada': comum.data_hora(x['criada']),
    } for x in lista])
    if tab.empty:
        st.info('Nenhuma tarefa nessa seleção.')
        return
    comum.tabela(tab, altura=min(36 * (len(tab) + 1) + 4, 600), column_config={
        'Tarefa': st.column_config.TextColumn(pinned=True),
        'Peças': st.column_config.NumberColumn(format='%d'), 'Faltam bipar': st.column_config.TextColumn(alignment='right', help='Só nas tarefas In Progress: peças que ainda não foram bipadas'),
        'Lista de pedidos': st.column_config.TextColumn(width='medium')})
    comum.baixar_csv(tab, 'tarefas')


def pagina():
    st.title('Tarefas')
    st.caption('B2C · PP · BYOrder · Persona, na execução e no Work Release (RFCM), por cliente, status e andar.')
    conteudo()

