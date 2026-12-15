# -*- coding: utf-8 -*-
"""Peças usadas por todas as telas: leitura com cache, barra lateral, números, idade, tabelas e CSV."""
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

import streamlit as st

from pedidos import config, dados

TTL = int(config.CACHE_S)


# ------------------------------------------------------------------ leitura (cada consulta fica guardada CACHE_S segundos)

@st.cache_data(ttl=TTL, show_spinner='Consultando o Manhattan…')
def _tarefas():
    return dados.ler_tarefas(), _agora()


@st.cache_data(ttl=TTL, show_spinner='Consultando o Manhattan…', max_entries=20)
def _packed(dias, com_picked):
    return dados.ler_packed(dias, com_picked), _agora()


@st.cache_data(ttl=TTL, show_spinner='Consultando o Manhattan…', max_entries=20)
def _lista(ids):
    return dados.ler_lista(ids), _agora()


@st.cache_data(ttl=TTL, show_spinner='Consultando o Manhattan…', max_entries=20)
def _rastreio(ids, dias):
    return dados.ler_rastreio(ids, dias), _agora()


def _agora():
    return datetime.now(timezone.utc)


def ler(fn, *args):
    """Devolve (dados, lido_em) ou (None, None) mostrando o erro na tela."""
    try:
        return fn(*args)
    except Exception as e:  # noqa: BLE001
        st.error(f'Não consegui ler o banco: {e}')
        return None, None


def ler_tarefas():
    return ler(_tarefas)


def ler_packed(dias, com_picked):
    return ler(_packed, int(dias), bool(com_picked))


def ler_lista(ids):
    return ler(_lista, tuple(ids))


def ler_rastreio(ids, dias):
    return ler(_rastreio, tuple(ids), int(dias))


def limpar_cache():
    for f in (_tarefas, _packed, _lista, _rastreio):
        f.clear()


# ------------------------------------------------------------------ barra lateral e estilo

@st.cache_resource
def _css():
    return (Path(__file__).resolve().parent.parent / 'static' / 'responsivo.css').read_text(encoding='utf-8')


def estilo():
    st.html(f'<style>{_css()}</style>')


def barra_lateral():
    with st.sidebar:
        if config.DEMO:
            st.warning('Modo DEMO: dados de exemplo, sem o banco.')
        st.caption(f'ORG {config.ORG} · consultas guardadas por {TTL} s · tarefas dos últimos {config.DIAS_TAREFAS} dias')
        if st.button('Ler o banco agora', width='stretch', help='Esquece o que estava guardado e consulta o banco de novo.'):
            limpar_cache()
            st.session_state['_lido_agora'] = True
            st.rerun()
        if st.session_state.pop('_lido_agora', False):
            st.toast('Consultas refeitas no banco.', icon='✅')
        st.caption('Tema claro/escuro: menu ⋮ (canto superior direito) › Settings › Theme.')


def quando_txt(em):
    if not em:
        return ''
    return 'Banco lido às ' + em.astimezone().strftime('%H:%M:%S')


# ------------------------------------------------------------------ números e textos

def fmt(n):
    """1234.5 -> '1.234,5' (como no painel em Go: uma casa só quando precisa)."""
    if n is None:
        return '—'
    n = round(float(n) * 10) / 10
    txt = f'{n:,.1f}' if n % 1 else f'{n:,.0f}'
    return txt.replace(',', 'X').replace('.', ',').replace('X', '.')


def _dt(iso):
    if not iso:
        return None
    try:
        d = datetime.fromisoformat(str(iso).replace('Z', '+00:00'))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def idade(iso):
    """'🟢 45 min' / '🟡 3h 10' / '🔴 1d 4h' (verde até 2h, amarelo até 8h)."""
    d = _dt(iso)
    if not d:
        return ''
    m = (datetime.now(timezone.utc) - d).total_seconds() / 60
    cor = '🟢' if m < 120 else '🟡' if m < 480 else '🔴'
    if m < 60:
        t = f'{round(m)} min'
    elif m < 1440:
        t = f'{int(m // 60)}h {round(m % 60):02d}'
    else:
        t = f'{int(m // 1440)}d {int((m % 1440) // 60)}h'
    return f'{cor} {t}'


def data_hora(iso):
    d = _dt(iso)
    return d.astimezone().strftime('%d/%m/%y %H:%M') if d else (str(iso) if iso else '')


def tabela(df, altura=None, **kw):
    """st.dataframe com largura cheia e sem índice (a altura só quando pedida)."""
    if altura:
        kw['height'] = altura
    return st.dataframe(df, width='stretch', hide_index=True, **kw)


def baixar_csv(df, nome, rotulo='Exportar CSV (Excel)', chave=None):
    """CSV com ; e BOM, que o Excel abre direto com acentos."""
    txt = '﻿' + df.to_csv(sep=';', index=False, lineterminator='\r\n')
    carimbo = datetime.now().strftime('%Y-%m-%d-%H-%M')
    st.download_button(rotulo, txt.encode('utf-8'), file_name=f'{nome}_{carimbo}.csv', mime='text/csv', key=chave or f'csv_{nome}')


def metricas(pares):
    """Linha de cartões: [(valor, rótulo) ou (valor, rótulo, ajuda), ...]."""
    cols = st.columns(len(pares))
    for c, (v, t, *ajuda) in zip(cols, pares):
        c.metric(t, fmt(v), border=True, help=ajuda[0] if ajuda else None)


def celula_escolhida(evento, df):
    """(linha, coluna) da célula clicada num st.dataframe com selection_mode='single-cell', ou None."""
    try:
        cel = evento.selection.cells
    except AttributeError:
        return None
    if not cel:
        return None
    r, c = cel[0]
    if isinstance(c, int):
        c = df.columns[c]
    return int(r), c


def linha_escolhida(evento):
    try:
        rows = evento.selection.rows
    except AttributeError:
        return None
    return rows[0] if rows else None



# ------------------------------------------------------------------ tabelas que abrem e fecham (como no painel em Go)
# Um clique numa célula vira estado na sessão (linha aberta, filtro escolhido) e a seleção da tabela é limpa,
# para o próximo clique (inclusive na mesma célula) valer de novo.

DESTAQUE = 'background-color: rgba(42, 120, 214, .35); font-weight: 700'


def clique(ev, df, contador):
    """(linha, coluna) do clique novo, ou None. Limpa a seleção da tabela trocando a chave dela."""
    sel = celula_escolhida(ev, df)
    if sel is None or sel[0] >= len(df):
        return None
    st.session_state[contador] = st.session_state.get(contador, 0) + 1
    return sel


def alternar(chave, item):
    """Abre ou fecha um item (conjunto na sessão)."""
    s = set(st.session_state.get(chave) or ())
    s.symmetric_difference_update({item})
    st.session_state[chave] = s


def abertos(chave):
    return set(st.session_state.get(chave) or ())


def botoes_expandir(chave, todos, prefixo):
    """Expandir tudo / Recolher tudo."""
    a, b, _ = st.columns([1, 1, 6], gap='small')
    if a.button('▾ Expandir tudo', key=f'{prefixo}_exp', type='tertiary'):
        st.session_state[chave] = set(todos)
    if b.button('▸ Recolher tudo', key=f'{prefixo}_rec', type='tertiary'):
        st.session_state[chave] = set()


def botao_alternar_tudo(chave, todos, prefixo):
    """Um botão só (para quadros estreitos): Recolher tudo se há algo aberto, senão Expandir tudo."""
    todos = set(todos)
    aberto = abertos(chave) & todos
    if st.button('▸ Recolher tudo' if aberto else '▾ Expandir tudo', key=f'{prefixo}_alt', type='tertiary'):
        st.session_state[chave] = (abertos(chave) - todos) if aberto else (abertos(chave) | todos)
        st.rerun()


def destacar(df, celulas=(), linhas=()):
    """Styler com as células (linha, coluna) e as linhas inteiras escolhidas em destaque."""
    cel, lin = set(celulas), set(linhas)
    if not cel and not lin:
        return df

    def pinta(_):
        out = pd.DataFrame('', index=df.index, columns=df.columns)
        for r in lin:
            if r < len(df):
                out.iloc[r, :] = DESTAQUE
        for r, c in cel:
            if r < len(df) and c in df.columns:
                out.iloc[r, df.columns.get_loc(c)] = DESTAQUE
        return out
    return df.style.apply(pinta, axis=None)
