# -*- coding: utf-8 -*-
"""Leitura e regras das telas (as mesmas do painel em Go): tarefas, pedidos Packed/colados e rastreio de orders."""
import re
from datetime import datetime, timedelta, timezone

from . import config, sql

NOME_STATUS_TAREFA = {'1000': 'Created', '2000': 'Held', '3000': 'Ready For Assignment', '5000': 'Assigned', '7000': 'In Progress',
                      '8000': 'Completed'}
ORDEM_STATUS = ['RFCM', 'Created', 'Held', 'Ready For Assignment', 'Assigned', 'In Progress', 'Completed']
ANDARES = ['M1', 'M2', 'M3', 'MT']
TIPOS = ['B2C', 'PP', 'BYORDER', 'PERSONA']

COLUNAS_PEDIDOS = ['Delivery', 'Status Minimo Delivery', 'Status Maximo Delivery', 'Nota Fiscal', 'Order Type', 'Tipo de Pedido',
                   'Status Carton', 'Carton', 'Transportadora', 'Posicao Atual', 'Quantidade', 'Cross Reference', 'Tracking Number',
                   'Costumer Order Reference', 'Wave', 'Posicao Anterior', 'Shipment', 'Data de Loaded', 'SLA', 'Cliente', 'Canal',
                   'Container Size', 'Pallet ID', 'PIN', 'Data de Criacao Delivery', 'Data de UpDate']

_RE_ID = re.compile(r'[A-Za-z0-9_-]{3,50}')


def _desde(dias):
    return (datetime.now(timezone.utc) - timedelta(days=dias)).replace(tzinfo=None, microsecond=0)


def eh_b2b(order):
    """Pedido B2B: a order começa com 7 (fica fora da tela Pedidos Packed)."""
    return str(order).strip().startswith('7')


def ids_colados(txt):
    """Os números colados (um por linha, ou separados por vírgula/espaço), sem repetir, na ordem."""
    vistos, out = set(), []
    for x in _RE_ID.findall(txt or ''):
        if x not in vistos:
            vistos.add(x)
            out.append(x)
    return out


def ordem_status(s):
    return ORDEM_STATUS.index(s) + 1 if s in ORDEM_STATUS else 99


def ordem_andar(a):
    return (ANDARES.index(a) if a in ANDARES else 9, a)


# ------------------------------------------------------------------ tarefas

def tipo_da_tarefa(transacao, grupo):
    """PERSONA pelas transações de Persona (inclusive BYOrder_PER) ou pelo grupo PERSO; BYORDER pela transação ou pelo
    assignable task group; PP pela transação; o resto é B2C."""
    t, g = (transacao or '').upper(), (grupo or '').upper()
    if t in ('ADIDAS_PICK_CART_B2C_PER', 'ADIDAS_PICK_CART_B2C_PER_M', 'ADIDAS_PICK_CART_B2C_BYORDER_PER') or g.startswith('PERSO'):
        return 'PERSONA'
    if 'BYORDER' in t or 'BYORDER' in g or g.startswith('BY_ORD') or g == 'BY_MULTI':
        return 'BYORDER'
    if t == 'ADIDAS_PICK_CART_PP':
        return 'PP'
    return 'B2C'


def andar_de(local):
    """'M3-104' -> M3; 'PD-M3' -> M3; sem andar conhecido: o primeiro pedaço; vazio: SEM LOCAL."""
    local = (local or '').strip().upper()
    if not local:
        return 'SEM LOCAL'
    partes = local.split('-')
    for p in partes:
        if p in ANDARES:
            return p
    return partes[0]


def _txt(v):
    return '' if v is None else str(v)


def _num(v):
    try:
        return float(v or 0)
    except (TypeError, ValueError):
        return 0.0


def linha_tarefa(l, origem):
    st = _txt(l.get('status'))
    if origem == 'Execução':
        st = NOME_STATUS_TAREFA.get(st, st)
    elif not st:
        st = 'Release'
    u = _txt(l.get('usuario')).split('@')[0]
    return {'origem': origem, 'tarefa': _txt(l.get('tarefa')), 'tipo': tipo_da_tarefa(l.get('transacao'), l.get('grupo')),
            'status': st, 'cliente': _txt(l.get('cliente')), 'andar': andar_de(l.get('local2')), 'linhas': int(_num(l.get('linhas'))),
            'pedidos': int(_num(l.get('pedidos'))), 'pecas': _num(l.get('pecas')), 'faltam': _num(l.get('faltam')),
            'carrinho': _txt(l.get('carrinho')), 'usuario': u, 'criada': _txt(l.get('criada')), 'transacao': _txt(l.get('transacao')),
            'grupo': _txt(l.get('grupo')), 'lista_pedidos': _txt(l.get('lista_pedidos'))}


def juntar_listas(a, b):
    return ','.join(sorted({x.strip() for x in f'{a},{b}'.split(',') if x.strip()}))


def somar_mesmo_andar(ls):
    """A consulta separa por endereço (M2-117, M2-118...); aqui junta tarefa × andar × cliente."""
    idx, out = {}, []
    for l in ls:
        k = (l['origem'], l['tarefa'], l['status'], l['andar'], l['cliente'])
        if k in idx:
            o = out[idx[k]]
            o['linhas'] += l['linhas']
            o['pecas'] += l['pecas']
            o['faltam'] += l['faltam']
            o['lista_pedidos'] = juntar_listas(o['lista_pedidos'], l['lista_pedidos'])
            o['pedidos'] = len([x for x in o['lista_pedidos'].split(',') if x])
            continue
        idx[k] = len(out)
        out.append(dict(l))
    return out


def ler_tarefas():
    """{'linhas': [...abertas], 'completed': [...], 'erro_release': str|None, 'erro_completed': str|None, 'dias': n, 'horas': n}"""
    base = {'erro_release': None, 'erro_completed': None, 'dias': config.DIAS_TAREFAS, 'horas': config.HORAS_COMPLETED}
    if config.DEMO:
        from . import demo
        ls = somar_mesmo_andar(demo.tarefas())
        return {**base, 'linhas': [l for l in ls if l['status'] != 'Completed'], 'completed': [l for l in ls if l['status'] == 'Completed']}
    from .db import consultar
    desde = _desde(config.DIAS_TAREFAS)
    execucao, _ = consultar(sql.TAREFAS, org=config.ORG, desde=desde)
    out = [linha_tarefa(l, 'Execução') for l in execucao]
    erro = None
    # O release é à parte: se a consulta dele falhar, a tela de execução continua funcionando.
    try:
        release, _ = consultar(sql.RELEASE, org=config.ORG, desde=desde)
        out += [linha_tarefa(l, 'Release') for l in release]
    except Exception as e:  # noqa: BLE001
        erro = str(e)
    # As Completed também são à parte (outra janela de tempo: a última atualização).
    completed, erro_c = [], None
    try:
        cs, _ = consultar(sql.TAREFAS_COMPLETED, org=config.ORG,
                          desde=(datetime.now(timezone.utc) - timedelta(hours=config.HORAS_COMPLETED)).replace(tzinfo=None, microsecond=0))
        completed = somar_mesmo_andar([linha_tarefa(l, 'Execução') for l in cs])
    except Exception as e:  # noqa: BLE001
        erro_c = str(e)
    return {**base, 'linhas': somar_mesmo_andar(out), 'completed': completed, 'erro_release': erro, 'erro_completed': erro_c}


def explorar(dias=3):
    """Os status do Work Release e da execução nos últimos dias (para conferir o RFCM)."""
    from .db import consultar
    desde = _desde(dias)
    rel, _ = consultar(sql.EXPLORAR_RELEASE, org=config.ORG, desde=desde)
    exe, _ = consultar(sql.EXPLORAR_EXECUCAO, org=config.ORG, desde=desde)
    return rel, exe


# ------------------------------------------------------------------ pedidos (Packed / lista colada)

def analise(l):
    """A fórmula SE do Excel, na mesma ordem (o Excel compara texto sem diferenciar maiúsculas).
    pos = Posicao Atual (coluna J da planilha)."""
    pos = _txt(l.get('Posicao Atual')).strip().upper()
    ini = lambda *ps: any(pos.startswith(p) for p in ps)  # noqa: E731
    eq = lambda campo, v: _txt(l.get(campo)).strip().lower() == v.lower()  # noqa: E731
    mn = lambda v: eq('Status Minimo Delivery', v)  # noqa: E731
    mx = lambda v: eq('Status Maximo Delivery', v)  # noqa: E731
    carton = lambda v: eq('Status Carton', v)  # noqa: E731
    sem_nf = eq('Nota Fiscal', 'Sem NF')
    cross = _txt(l.get('Cross Reference')).strip() != ''
    regras = [
        (ini('HSP'), 'Shortage-Inventario'),
        (ini('PDDIVE'), 'Tratativa Adidas'),
        (ini('PDPPAG'), 'Agendamento'),
        (ini('PP-AGE'), 'Agendamento'),
        (ini('PDMRKT'), 'Aguardando MKTP'),
        (ini('PD-MEL'), 'PD Meli Expedição'),
        (ini('PDAGNF'), "PD's de NF -Putwall"),
        (ini('GP'), "Em Gaylord's de Expedição"),
        # COUNTA(Cross Reference)=1: o carton tem Cross Reference
        (eq('Tipo de Pedido', 'Multi') and carton('Picked') and pos == '' and cross, 'Retirado-Falta dar pack'),
        (mn('Released') and mx('Released') and carton('Created'), 'Shortage-Inventario'),
        (ini('SAC'), 'PD de SAC Expedição'),
        (ini('PC'), 'Impressoras PutWall'),
        (ini('PB'), 'Impressoras PutWall'),
        # a última atividade do carton foi na impressora de etiqueta B2C (pode não ter posição PC/PB)
        (_txt(l.get('Criteria')).strip().upper() == 'B2C_LABEL', 'Impressoras PutWall'),
        (ini('PW') and carton('Picking'), 'Cub´s PutWall Pendente de consolidação'),
        (ini('PW') and carton('Picked') and sem_nf, 'Cub´s PutWall Picked Sem NF'),
        (ini('PW') and carton('Picked'), 'Cub´s PutWall Picked Com NF'),
        (ini('PDAGRA'), 'Pedido cancelado'),
        (ini('PDCANC'), 'Pedido cancelado'),
        (mn('Packed') and mx('Packed') and not sem_nf and eq('Tipo de Pedido', 'Single'), 'Induzir Na PaPer Pro'),
        (mn('Packed') and not sem_nf, 'Packed - Sem local (Com NF)'),
        (mn('Packed') and sem_nf, 'Sem nota-Adidas'),
        (mn('Allocated') or mn('Packing'), 'Validar-Tote/Tarefa'),
        (mn('Loaded'), 'Pedido Finalizado'),
        (mn('Created'), 'Gerar-Planejamento'),
        (mn('Released') and not mx('Released'), 'Shortage-Inventario'),
        (mn('Cancelled'), 'Pedido cancelado'),
        (mn('Shipped'), 'Pedido Entregue'),
        (mn('Released') and mx('Released'), 'Gerar-Planejamento'),
        (mn('Pedido de cancelamento'), 'Pedido cancelado'),
    ]
    for cond, rotulo in regras:
        if cond:
            return rotulo
    return '-'


_RE_DATA = re.compile(r'^(\d{2})/(\d{2})/\d{4} (\d{2})')


def hora_de(t, com_dia):
    """'dd/mm/aaaa 20:30' -> '20h' (com a data na frente quando a lista tem mais de um dia: '12/12 20h')."""
    m = _RE_DATA.match(t or '')
    if not m:
        return '(sem horário)'
    return (f'{m[1]}/{m[2]} ' if com_dia else '') + f'{m[3]}h'


def ordem_hora(h):
    """Chave para ordenar as horas (mais recente primeiro com reverse=True)."""
    m = re.match(r'^(?:(\d{2})/(\d{2}) )?(\d{2})h', h or '')
    return ((m[2] or '') + (m[1] or '') + m[3]) if m else ''


def completar_pedidos(linhas, cols):
    """Acrescenta a Análise e a Hora (da última atualização do carton). A Criteria vem antes (com_criteria)."""
    dias = {(l.get('Data de UpDate') or '')[:10] for l in linhas if l.get('Data de UpDate')}
    for l in linhas:
        l['Análise'] = analise(l)
        l['Hora'] = hora_de(l.get('Data de UpDate'), len(dias) > 1)
    cols = [c for c in cols if c != 'Criteria'] + ['Criteria', 'Análise']
    cols.insert(cols.index('Posicao Atual') + 1, 'Hora')
    return {'colunas': cols, 'linhas': linhas}


def com_criteria(linhas, dias):
    """Busca o activity tracking das orders e põe em cada carton a Criteria da última atividade dele
    (se o carton não tem, a da última atividade da order). Devolve (atividades, erro); com erro, segue sem Criteria."""
    ids = sorted({str(l['Delivery']) for l in linhas if l.get('Delivery')})
    ativ, erro = [], None
    if config.DEMO:
        from . import demo
        ativ = demo.atividades(linhas)
    elif ids:
        from .db import consultar
        try:
            ativ, _ = consultar(sql.ATIVIDADES, ids='\n'.join(ids), org=config.ORG, desde=_desde(dias))
        except Exception as e:  # noqa: BLE001
            erro = str(e)
    # a lista já vem da mais recente para a mais antiga em cada order
    por_carton, por_pedido = {}, {}
    for a in ativ:
        if a.get('container'):
            por_carton.setdefault(a['container'], a)
        if a.get('pedido'):
            por_pedido.setdefault(a['pedido'], a)
    for l in linhas:
        a = por_carton.get(l.get('Carton')) or por_pedido.get(l.get('Delivery'))
        l['_ativ'] = a
        l['Criteria'] = a.get('criteria_id') if a else None
    return ativ, erro


def _pedidos(ls, cols, dias):
    ativ, erro = com_criteria(ls, dias)
    r = completar_pedidos(ls, cols)
    r['atividades'], r['erro_atividades'], r['dias'] = ativ, erro, dias
    return r


def ler_packed(dias, com_picked):
    if config.DEMO:
        from . import demo
        return _pedidos(demo.pedidos(None, com_picked), COLUNAS_PEDIDOS, dias)
    from .db import consultar
    ls, cols = consultar(sql.pedidos_packed(com_picked), org=config.ORG, desde=_desde(dias))
    return _pedidos(ls, cols, dias)


def ler_lista(ids, dias=config.DIAS_CRITERIA):
    if config.DEMO:
        from . import demo
        return _pedidos(demo.pedidos(list(ids), True), COLUNAS_PEDIDOS, dias)
    from .db import consultar
    ls, cols = consultar(sql.PEDIDOS_LISTA, ids='\n'.join(ids), org=config.ORG)
    return _pedidos(ls, cols, dias)


# ------------------------------------------------------------------ rastrear orders (OLPN + activity tracking)

def ler_rastreio(ids, dias):
    """A consulta dos deliveries (Posicao Atual de cada carton) + o activity tracking das orders.
    Em cada carton vai a última atividade dele (se não tem, a última da order): Transaction ID e Criteria."""
    r = ler_lista(ids, dias)
    for l in r['linhas']:
        a = l.get('_ativ')
        l['Transaction ID'] = a.get('transaction_id') if a else None
        l['Data Atividade'] = a.get('quando') if a else None
    achados = {l.get('Delivery') for l in r['linhas']}
    r['nao_achadas'] = [i for i in ids if i not in achados]
    r['colunas'] = r['colunas'] + ['Transaction ID', 'Data Atividade']
    return r
