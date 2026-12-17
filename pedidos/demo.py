# -*- coding: utf-8 -*-
"""Dados de exemplo (PEDIDOS_DEMO=1): o mesmo formato das consultas, para ver as telas sem o banco.
Os números mudam a cada minuto, como se o banco estivesse sendo lido."""
import random
import time
from datetime import datetime, timedelta, timezone



CLIENTES = ['Ecom Regular', 'Ecom Regular', 'Ecom Regular', 'Meli', 'Magalu', 'Netshoes', 'Centauro', 'Dafiti', 'Ecom Persona', 'SAC']
MARKETPLACES = ['Meli', 'Magalu', 'Netshoes', 'Centauro', 'Dafiti']


def _rnd():
    return random.Random(int(time.time()) // 60)


def _iso(dt):
    return dt.strftime('%Y-%m-%dT%H:%M:%S') + 'Z'


def tarefas():
    r = _rnd()
    agora = datetime.now(timezone.utc)
    trans = {'B2C': 'Adidas_Pick_Cart_B2C', 'PP': 'Adidas_Pick_Cart_PP', 'BYORDER': 'Adidas_Pick_Cart_B2C_BYOrder',
             'PERSONA': 'Adidas_Pick_Cart_B2C_Per'}
    out = []
    for i in range(420):
        tipo = r.choice(['B2C', 'B2C', 'B2C', 'PP', 'BYORDER', 'PERSONA'])
        origem, status = 'Execução', r.choice(['Ready For Assignment', 'Ready For Assignment', 'Assigned', 'In Progress', 'Held'])
        pref = 'PICK' if status in ('In Progress', 'Assigned') else 'WRPICK'
        if r.random() < 0.22:
            origem, status, pref = 'Release', 'RFCM', 'WRPICK'
        elif r.random() < 0.25:
            status, pref = 'Completed', 'PICK'
        tarefa = f'{pref}{700000 + i}'
        criada = _iso(agora - timedelta(minutes=r.randrange(40 * 60)))
        for a in r.sample(range(4), 1 + r.randrange(2)):
            cli = r.choice(CLIENTES)
            if tipo == 'PERSONA':
                cli = 'Ecom Persona'
            if tipo == 'PP':
                cli = r.choice(MARKETPLACES)
            linhas = 1 + r.randrange(12)
            pecas = float(linhas + r.randrange(linhas * 2 + 1))
            faltam = float(r.randrange(int(pecas) + 1)) if status == 'In Progress' else (
                float(r.random() < 0.1) if status == 'Completed' else pecas)
            peds = sorted({str(356000000 + r.randrange(999999)) for _ in range(1 + r.randrange(linhas))})
            out.append({'origem': origem, 'tarefa': tarefa, 'tipo': tipo, 'status': status, 'cliente': cli,
                        'andar': ['M1', 'M2', 'M3', 'MT'][a], 'linhas': linhas, 'pedidos': len(peds), 'pecas': pecas, 'faltam': faltam,
                        'carrinho': f'CART{r.randrange(400):04d}' if pref == 'PICK' else '',
                        'usuario': r.choice(['ana.souza', 'bruno.lima', 'carla.dias', 'diego.alves']) if pref == 'PICK' else '',
                        'criada': criada, 'transacao': trans[tipo], 'grupo': '', 'lista_pedidos': ','.join(peds)})
    return out


def pedidos(ids, com_picked):
    r = _rnd()
    agora = datetime.now()   # as datas da consulta já vêm no horário local
    posicoes = ['', '', 'PDMRKT-01', 'PD-MEL-03', 'PDAGNF-02', 'GP-0012', 'GP-0044', 'PW-01-12', 'PW-02-07', 'PC-01', 'SAC-02',
                'PDDIVE-01', 'PDPPAG-01', 'HSP-01']
    transp = ['LOGGI', 'TOTAL EXPRESS', 'MERCADO LIVRE', 'MAGAZINE LUIZA', 'NETSHOES', 'PATRUS']
    n = len(ids) if ids is not None else 180
    out = []
    for i in range(n):
        dl = ids[i] if ids is not None else str(356000000 + r.randrange(999999))
        cli = r.choice(CLIENTES)
        ot = {'Ecom Persona': 'PECO', 'SAC': 'SAC'}.get(cli, 'ZECO')
        nf = 'Sem NF' if r.random() < 0.15 else str(8100000 + r.randrange(99999))
        single = r.choice(['Single', 'Multi'])
        for _ in range(1 + r.randrange(2)):
            stc = r.choice(['Picked', 'Picking']) if com_picked and r.random() < 0.25 else 'Packed'
            pos = r.choice(posicoes) if stc == 'Packed' else r.choice(['PW-01-12', 'PW-02-07', 'PW-03-01'])
            out.append({
                'Delivery': dl, 'Status Minimo Delivery': 'Packed' if stc == 'Packed' else 'Packing', 'Status Maximo Delivery': 'Packed',
                'Nota Fiscal': nf, 'Order Type': ot, 'Tipo de Pedido': single, 'Status Carton': stc,
                'Carton': f'00000999990{r.randrange(999999999):09d}', 'Transportadora': r.choice(transp), 'Posicao Atual': pos,
                'Quantidade': 1 + r.randrange(4), 'Cross Reference': '', 'Tracking Number': f'EL{r.randrange(999999999):09d}BR',
                'Costumer Order Reference': f'ABR{r.getrandbits(32):08X}', 'Wave': f'W{r.randrange(9999999999):010d}',
                'Posicao Anterior': f'M{1 + r.randrange(3)}-1{r.randrange(40):02d}-07-D-3', 'Shipment': None, 'Data de Loaded': None,
                'SLA': 'Ecom Regular', 'Cliente': cli, 'Canal': 'Ecom Regular', 'Container Size': r.choice(['BAG_S', 'BAG_M', 'C02']),
                'Pallet ID': None, 'PIN': 'Sem PIN',
                'Data de Criacao Delivery': (agora - timedelta(hours=r.randrange(96))).strftime('%d/%m/%Y %H'),
                'Data de UpDate': (agora - timedelta(minutes=r.randrange(600))).strftime('%d/%m/%Y %H:%M')})
    return out


def atividades(pedidos_):
    """Algumas atividades por carton, da mais recente para a mais antiga."""
    r = _rnd()
    trans = [('Adidas_Pick_to_Cart', 'Pick'), ('Adidas_Pack_Olpn', 'Pack'), ('Adidas_Move_Olpn', 'Move'),
             ('Adidas_PutWall_Consolidate', 'Consolidate')]
    crit = ['CRIT_ECOM', 'CRIT_B2C_SINGLE', 'CRIT_B2C_MULTI', 'CRIT_PERSONA', 'B2C_LABEL', '']
    out = []
    for p in pedidos_:
        n = 1 + r.randrange(4)
        t = datetime.now(timezone.utc) - timedelta(minutes=r.randrange(600))
        for i in range(n):
            tr = trans[(n - 1 - i) % len(trans)]
            out.append({'pedido': p['Delivery'], 'container': p['Carton'], 'transaction_id': tr[0], 'criteria_id': r.choice(crit),
                        'tipo': tr[1], 'quando': _iso(t), 'usuario': f'op{r.randrange(40):02d}', 'tarefa': f'WRPICK{r.randrange(999999):06d}',
                        'origem': p['Posicao Anterior'], 'destino': p['Posicao Atual'], 'quantidade': 1 + r.randrange(4)})
            t -= timedelta(minutes=5 + r.randrange(90))
    return out


