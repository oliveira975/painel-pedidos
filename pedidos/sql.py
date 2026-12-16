# -*- coding: utf-8 -*-
"""As consultas (todas SELECT). A regra de Cliente é a da consulta de deliveries do time, usada nas telas.

Parâmetros com nome (:org, :desde, :ids); a mesma consulta do painel em Go.
"""

CASO_CLIENTE = """CASE
        WHEN {ref6} IN ('VTX_ML', 'AM_ML_') THEN 'Meli'
        WHEN {ref6} IN ('VTX_MG', 'AM_MG_') THEN 'Magalu'
        WHEN {ref6} IN ('VTX_NS', 'AM_NS_') THEN 'Netshoes'
        WHEN {ref6} IN ('VTX_CN', 'AM_CN_') THEN 'Centauro'
        WHEN {ref6} IN ('VTX_DF', 'AM_DF_') THEN 'Dafiti'
        WHEN {order_type} = 'ZECO' THEN 'Ecom Regular'
        WHEN {order_type} = 'PECO' THEN 'Ecom Persona'
        WHEN {order_type} = 'SAC'  THEN 'SAC'
        WHEN {order_type} = 'PSAC' THEN 'SAC Persona'
        WHEN {bf} = '7000019745' THEN 'FO ARICANDUVA'
        WHEN {dest} LIKE '%GFG%'       THEN 'Dafiti'
        WHEN {dest} LIKE '%ALPAR%'     THEN 'ALPAR'
        WHEN {dest} LIKE '%IGUASPORT%' THEN 'Iguasport'
        WHEN {dest} LIKE '%NS2%'       THEN 'NS2'
        WHEN {dest} LIKE '%SBF%'       THEN 'SBF'
        WHEN {dest} LIKE '%EBAZAR%'    THEN 'Ebazar'
        WHEN {dest} LIKE '%DAFITI%'    THEN 'Dafiti'
        WHEN {bill_to} = '7000019745' THEN 'FO ARICANDUVA'
        WHEN {bill_to} = '7000000031' THEN 'FO TEODORO'
        WHEN {bill_to} = '7000000116' THEN 'FO MARATONA'
        WHEN {bill_to} IN ('7000013254', '7000000125', '7000014376', '7000013253', '7000000119',
                           '7000015494', '7000015729', '7000000135', '7000017550', '7000011160',
                           '7000014411', '7000012431', '7000000113', '7000017503', '7000013252',
                           '7000000033', '7000019416', '7000000023', '7000017553', '7000019226',
                           '7000019025', '7000015478', '7000019204', '7000019137', '7000000123')
             THEN 'ADIDAS DO BRASIL - RETAIL'
        WHEN {bill_to} = '7000016060' THEN 'FO BELO HORIZONTE - RETAIL'
        WHEN {bill_to} = '7000016167' THEN 'DRASTOSA'
        WHEN {bill_to} IN ('7000020319', '7000020300', '7000017455', '7000020339', '7000020299',
                           '7000018863', '7000018664', '7000018162', '7000018161', '7000018139',
                           '7000019198', '7000018151', '7000018165', '7000018160', '7000020011',
                           '7000020010', '7000013631', '7000018156', '7000015890', '7000018914')
             THEN 'DANKI'
        WHEN {ship_via} = 'PROP' THEN 'Marketing Dedicado'
        WHEN {order_type} IN ('ZFOC', 'ZPRO') THEN 'Marketing'
        ELSE 'B2B Regular'
    END"""


def cliente_sql(**campos):
    s = CASO_CLIENTE
    for k, v in campos.items():
        s = s.replace('{' + k + '}', v)
    return s


# Cliente direto do dco_order (alias ord), para as telas de tarefas (sem transportadora).
CLIENTE_DO_PEDIDO = "CASE WHEN ord.ORDER_ID IS NULL THEN 'Sem pedido' ELSE " + cliente_sql(
    ref6='LEFT(ord.EXT_DHL_CUST_ORD_REF, 6)', order_type='ord.ORDER_TYPE', bf='ord.BILL_TO_FACILITY_ID',
    dest='ord.DESTINATION_ADDRESS_FIRSTNAME', bill_to='COALESCE(ord.BILL_TO_FACILITY_ID, ord.EXT_DHL_CUSTOMER_BILL_TO)',
    ship_via='NULL') + ' END'


def transacoes(alias):
    """B2C, PP, BYOrder e Persona. A separação fina é no Python (tipo_da_tarefa)."""
    return (f"({alias}.TRANSACTION_ID IN ('Adidas_Pick_Cart_B2C', 'Adidas_Pick_Cart_PP', 'Adidas_Pick_Cart_B2C_Per', "
            f"'Adidas_Pick_Cart_B2C_Per_M') OR {alias}.TRANSACTION_ID LIKE '%BYOrder%')")


# Tarefas abertas da execução (tsk_task), uma linha por tarefa × endereço × cliente.
TAREFAS = """
SELECT x.tarefa, x.status, x.transacao, x.grupo, x.carrinho, x.usuario, x.criada, x.local2, x.cliente,
       COUNT(*) AS linhas, COUNT(DISTINCT x.pedido) AS pedidos, SUM(x.qtd) AS pecas, SUM(x.faltam) AS faltam,
       GROUP_CONCAT(DISTINCT x.pedido ORDER BY x.pedido SEPARATOR ',') AS lista_pedidos
FROM (
    SELECT t.TASK_ID AS tarefa, t.STATUS AS status, t.TRANSACTION_ID AS transacao,
           COALESCE((SELECT MAX(g.TASK_GROUP_ID) FROM default_task.tsk_assignable_task_group g
                     WHERE g.ORG_ID = t.ORG_ID AND g.TASK_ID = t.TASK_ID), '') AS grupo,
           COALESCE(t.PICK_CART_NUMBER, '') AS carrinho, COALESCE(t.CURRENT_USER_ID, '') AS usuario,
           t.CREATED_DATE_TIME AS criada,
           SUBSTRING_INDEX(COALESCE(d.SOURCE_LOCATION_ID, ''), '-', 2) AS local2,
           COALESCE(d.ORDER_ID, '') AS pedido,
           COALESCE(d.QUANTITY, 0) AS qtd,
           GREATEST(COALESCE(d.QUANTITY, 0) - COALESCE(d.COMPLETED_QUANTITY, 0), 0) AS faltam,
           """ + CLIENTE_DO_PEDIDO + """ AS cliente
    FROM default_task.tsk_task t
    JOIN default_task.tsk_task_detail d
      ON d.ORG_ID = t.ORG_ID AND d.TASK_ID = t.TASK_ID AND d.STATUS <> '9000'
    LEFT JOIN default_dcorder.dco_order ord
      ON ord.ORG_ID = d.ORG_ID AND ord.ORDER_ID = d.ORDER_ID
    WHERE t.ORG_ID = :org
      AND t.STATUS IN ('1000', '2000', '3000', '5000', '7000')
      AND t.CREATED_DATE_TIME >= :desde
      AND """ + transacoes('t') + """
) x
GROUP BY x.tarefa, x.status, x.transacao, x.grupo, x.carrinho, x.usuario, x.criada, x.local2, x.cliente"""

# Tarefas Completed (8000) atualizadas desde :desde. "faltam" aqui = o que NÃO foi bipado (a tarefa terminou com falta).
TAREFAS_COMPLETED = (TAREFAS
                     .replace("AND t.STATUS IN ('1000', '2000', '3000', '5000', '7000')\n      AND t.CREATED_DATE_TIME >= :desde",
                              "AND t.STATUS = '8000'\n      AND t.UPDATED_TIMESTAMP >= :desde"))
assert TAREFAS_COMPLETED != TAREFAS

# Tarefas do Work Release (RFCM e os outros status do release) que ainda não viraram tarefa de execução.
RELEASE = """
SELECT x.tarefa, x.status, x.status_id, x.transacao, x.grupo, x.carrinho, '' AS usuario, x.criada, x.local2, x.cliente,
       COUNT(*) AS linhas, COUNT(DISTINCT x.pedido) AS pedidos, SUM(x.qtd) AS pecas, SUM(x.faltam) AS faltam,
       GROUP_CONCAT(DISTINCT x.pedido ORDER BY x.pedido SEPARATOR ',') AS lista_pedidos
FROM (
    SELECT w.TASK_ID AS tarefa, COALESCE(w.STATUS_ID, '') AS status_id,
           COALESCE((SELECT MAX(s.DESCRIPTION) FROM default_workrelease.wr_work_status s
                     WHERE s.WORK_STATUS_ID = w.STATUS_ID), w.STATUS_ID, '') AS status,
           COALESCE(w.TRANSACTION_ID, '') AS transacao, COALESCE(w.TASK_GROUP_ID, '') AS grupo,
           COALESCE(w.PICK_CART_NUMBER, '') AS carrinho, w.CREATED_TIMESTAMP AS criada,
           SUBSTRING_INDEX(COALESCE(a.LOCATION_ID, ''), '-', 2) AS local2,
           COALESCE(a.ORDER_ID, '') AS pedido,
           COALESCE(a.QUANTITY, 0) AS qtd,
           GREATEST(COALESCE(a.QUANTITY, 0) - COALESCE(a.COMPLETED_QUANTITY, 0), 0) AS faltam,
           """ + CLIENTE_DO_PEDIDO + """ AS cliente
    FROM default_workrelease.wr_task w
    JOIN default_workrelease.wr_task_detail td ON td.TASK_PK = w.PK
    JOIN default_workrelease.wr_allocation a ON a.ORG_ID = w.ORG_ID AND a.ALLOCATION_ID = td.ALLOCATION_ID
    LEFT JOIN default_dcorder.dco_order ord ON ord.ORG_ID = a.ORG_ID AND ord.ORDER_ID = a.ORDER_ID
    WHERE w.ORG_ID = :org
      AND w.CREATED_TIMESTAMP >= :desde
      AND """ + transacoes('w') + """
      AND NOT EXISTS (SELECT 1 FROM default_task.tsk_task t WHERE t.ORG_ID = w.ORG_ID AND t.TASK_ID = w.TASK_ID)
) x
GROUP BY x.tarefa, x.status, x.status_id, x.transacao, x.grupo, x.carrinho, x.criada, x.local2, x.cliente"""

# O que existe no release e na execução nos últimos dias (para conferir os status do RFCM).
EXPLORAR_RELEASE = """
SELECT COALESCE(w.STATUS_ID, '') AS status_id,
       COALESCE((SELECT MAX(s.DESCRIPTION) FROM default_workrelease.wr_work_status s WHERE s.WORK_STATUS_ID = w.STATUS_ID), '') AS descricao,
       COALESCE(w.TRANSACTION_ID, '') AS transacao, COUNT(*) AS tarefas,
       SUM(EXISTS (SELECT 1 FROM default_task.tsk_task t WHERE t.ORG_ID = w.ORG_ID AND t.TASK_ID = w.TASK_ID)) AS ja_na_execucao
FROM default_workrelease.wr_task w
WHERE w.ORG_ID = :org AND w.CREATED_TIMESTAMP >= :desde
GROUP BY w.STATUS_ID, w.TRANSACTION_ID
ORDER BY w.STATUS_ID, w.TRANSACTION_ID"""

EXPLORAR_EXECUCAO = """
SELECT t.STATUS AS status, t.TRANSACTION_ID AS transacao, COUNT(*) AS tarefas
FROM default_task.tsk_task t
WHERE t.ORG_ID = :org AND t.CREATED_DATE_TIME >= :desde AND t.STATUS IN ('1000', '2000', '3000', '5000', '7000')
GROUP BY t.STATUS, t.TRANSACTION_ID
ORDER BY t.STATUS, t.TRANSACTION_ID"""

# ------------------------------------------------------------------ pedidos (consulta original, com a origem dos ids trocável)

# Os deliveries colados (um por linha), como o @orders da consulta original. :ids = ids separados por \n.
IDS_LISTA = """ids AS (
    SELECT DISTINCT TRIM(j.order_id) AS order_id
    FROM JSON_TABLE(
        CONCAT('["',
               REPLACE(REPLACE(REPLACE(REPLACE(REPLACE(REPLACE(:ids, '"', ''), ' ', ''), CHAR(9), ''), CHAR(13), ''), CHAR(10), ','), ',', '","'),
               '"]'),
        '$[*]' COLUMNS (order_id VARCHAR(50) PATH '$')
    ) AS j
    WHERE TRIM(j.order_id) <> ''
)"""

# Pedidos que têm carton nesses status (Packed e, se pedido, Picked/Packing), criados nos últimos dias.
# Sem os pedidos B2B (order começando com 7).
IDS_PACKED = """ids AS (
    SELECT DISTINCT o2.ORDER_ID AS order_id
    FROM default_pickpack.ppk_olpn o2
    WHERE o2.ORG_ID = :org AND o2.STATUS IN ({status}) AND o2.CREATED_TIMESTAMP >= :desde
      AND o2.ORDER_ID NOT LIKE '7%'
)"""

NOME_STATUS_PEDIDO = """CASE {c}
        WHEN '0000' THEN 'Created'
        WHEN '0500' THEN 'Draft'
        WHEN '1000' THEN 'Released'
        WHEN '1500' THEN 'Work In Progress'
        WHEN '2090' THEN 'Allocated'
        WHEN '7100' THEN 'Packing'
        WHEN '7200' THEN 'Packed'
        WHEN '7400' THEN 'Staged'
        WHEN '7600' THEN 'Manifested'
        WHEN '7800' THEN 'Loaded'
        WHEN '8000' THEN 'Shipped'
        WHEN '8590' THEN 'Work Completed'
        WHEN '9000' THEN 'Cancelled'
        ELSE {c}
    END"""

CLIENTE_DO_B = cliente_sql(ref6='b.ref6', order_type='b.order_type', bf='b.BILL_TO_FACILITY_ID',
                           dest='b.dest_nome', bill_to='b.bill_to', ship_via='b.ship_via')

# A consulta original (mesmas colunas), com {ids} = IDS_LISTA ou IDS_PACKED.
PEDIDOS = """
WITH
{ids}

SELECT
    b.order_id AS `Delivery`,
    """ + NOME_STATUS_PEDIDO.replace('{c}', 'b.MINIMUM_STATUS') + """ AS `Status Minimo Delivery`,
    """ + NOME_STATUS_PEDIDO.replace('{c}', 'b.MAXIMUM_STATUS') + """ AS `Status Maximo Delivery`,
    COALESCE(NULLIF(b.billing_account_number, ''), 'Sem NF') AS `Nota Fiscal`,
    b.order_type AS `Order Type`,
    CASE WHEN b.single_unit_order = 0 THEN 'Multi' ELSE 'Single' END AS `Tipo de Pedido`,
    b.Status_Olpn AS `Status Carton`,
    COALESCE(b.olpn_id, '') AS `Carton`,
    CASE
        WHEN b.ship_via IN ('LGEX', 'LGST')               THEN 'LOGGI'
        WHEN b.ship_via IN ('PECO', 'PECA')               THEN 'PATRUS'
        WHEN b.ship_via IN ('TEST', 'TEAG')               THEN 'TOTAL EXPRESS'
        WHEN b.ship_via =  'RDS'                          THEN 'REDE SUL'
        WHEN b.ship_via =  'LST'                          THEN 'LS-TRANSLOG'
        WHEN b.ship_via IN ('NTS2', 'NTS', 'NTSA')        THEN 'NETSHOES'
        WHEN b.ship_via IN ('ME2A', 'ME2')                THEN 'MERCADO LIVRE'
        WHEN b.ship_via IN ('MGLU', 'MGZA')               THEN 'MAGAZINE LUIZA'
        WHEN b.ship_via IN ('ASUL', 'ATLA', 'ATLP', 'ATRE') THEN 'ATLAS'
        WHEN b.ship_via IN ('DSSP', 'DSPL')               THEN 'DISPLAN'
        WHEN b.ship_via IN ('PATR', 'PRIO', 'PROL')       THEN 'PATRUS'
        WHEN b.ship_via =  'ROUT'                         THEN 'ROUTE'
        WHEN b.ship_via =  'VBLO'                         THEN 'VBLOG'
        WHEN b.ship_via =  'AZL'                          THEN 'AZUL LINHAS ÁEREAS'
        WHEN b.ship_via =  'DHL'                          THEN 'DHL'
        WHEN b.ship_via =  'PROP'                         THEN 'PROP'
        WHEN b.ship_via =  'RETIRA'                       THEN 'RETIRA'
        WHEN b.ship_via =  'YLPT'                         THEN 'YUPPIE'
        ELSE 'VALIDAR'
    END AS `Transportadora`,
    COALESCE(b.CURRENT_LOCATION_ID, '')    AS `Posicao Atual`,
    b.Olpn_Qty                             AS `Quantidade`,
    COALESCE(b.CROSS_REFERENCE_LPN_ID, '') AS `Cross Reference`,
    b.tracking_number                      AS `Tracking Number`,
    b.EXT_DHL_CUST_ORD_REF                 AS `Costumer Order Reference`,
    b.ORDER_PLANNING_RUN_ID                AS `Wave`,
    b.LAST_LOCATION_ID                     AS `Posicao Anterior`,
    b.SHIPMENT_ID                          AS `Shipment`,
    DATE_FORMAT(CONVERT_TZ(b.LOADED_DATE_TIME, '+00:00', '-03:00'), '%d/%m/%Y %H:%i') AS `Data de Loaded`,
    CASE
        WHEN b.is_franchise THEN 'Franchise'
        WHEN b.ref6 IN ('VTX_ML', 'AM_ML_', 'VTX_MG', 'AM_MG_', 'VTX_NS', 'AM_NS_',
                        'VTX_CN', 'AM_CN_', 'VTX_DF', 'AM_DF_') THEN 'Ecom Partner Program'
        WHEN b.attr2 = 'STRD_PERSO' THEN 'Ecom Persona'
        WHEN b.attr2 IN ('NXTDAY_INL', '2NDDAY_INL') THEN 'Ecom Regular'
        WHEN b.order_type IN ('ZECO', 'SAC') THEN 'Ecom Regular'
        WHEN b.order_type IN ('PECO', 'PSAC') THEN 'Ecom Persona'
        WHEN b.order_type = 'ZRPL' THEN 'Retail'
        WHEN b.order_type = 'B021' THEN 'Franchise'
        WHEN b.dest_nome LIKE '%GFG%' OR b.bill_to = '7000014748' THEN 'Wholesales Key Account'
        WHEN b.PRE_PACK_TYPE_ID IS NOT NULL
             AND b.dest_nome NOT LIKE 'VAREJO SUL%'
             AND b.dest_nome NOT LIKE 'DS LOG%' THEN 'Wholesales Key Account'
        WHEN b.dest_nome LIKE '%NS2%' OR b.dest_nome LIKE '%SBF%' OR b.dest_nome LIKE '%EBAZAR%'
             OR b.dest_nome LIKE '%DAFITI%' OR b.dest_nome LIKE '%IGUASPORT%' THEN 'Wholesales Key Account'
        WHEN b.order_type IN ('ZFOC', 'ZPRO') THEN 'Promo'
        ELSE 'Wholesales Others'
    END AS `SLA`,
    """ + CLIENTE_DO_B + """ AS `Cliente`,
    CASE
        WHEN b.is_franchise THEN 'FRANCHISE'
        WHEN b.attr3 IN ('ME2', 'MGZ', 'NTS') THEN 'Ecom Partner Program'
        WHEN b.attr2 = 'STRD_PERSO' THEN 'Ecom Personalização'
        WHEN b.attr2 = 'NXTDAY_INL' THEN 'Ecom Regular'
        WHEN b.attr2 = '2NDDAY_INL' THEN 'Ecom 2DD'
        WHEN b.order_type IN ('ZECO', 'SAC')
             AND b.DESTINATION_ADDRESS_STATE IN ('RJ', 'DF', 'GO', 'BA', 'RS', 'ES', 'AM', 'PR', 'SC', 'SP', 'MG')
             THEN 'Ecom 3DD'
        WHEN b.order_type IN ('ZECO', 'SAC') THEN 'Ecom Regular'
        WHEN b.order_type IN ('PECO', 'PSAC') THEN 'Ecom Personalização'
        WHEN b.order_type = 'ZRPL' THEN 'RETAIL'
        WHEN b.order_type = 'B021' THEN 'FRANCHISE'
        WHEN b.dest_nome LIKE '%GFG%' OR b.bill_to = '7000014748' THEN 'KEY ACCOUNT PHO'
        WHEN b.PRE_PACK_TYPE_ID IS NOT NULL THEN 'KEY ACCOUNT GRADE'
        WHEN b.dest_nome LIKE 'ALPAR%' THEN 'KEY ACCOUNT GRADE'
        WHEN b.dest_nome LIKE '%NS2%' OR b.dest_nome LIKE '%SBF%'
             OR b.dest_nome LIKE '%EBAZAR%' OR b.dest_nome LIKE '%DAFITI%' THEN 'KEY ACCOUNT PHO'
        WHEN b.order_type = 'ZBNL' THEN 'TRANSF EMBU'
        WHEN b.order_type IN ('ZFOC', 'ZPRO') THEN 'MKT'
        WHEN b.order_type = 'VAS' THEN 'VAS'
        WHEN b.order_type IN ('ZREL', 'OR', 'ZFUT') THEN 'FIELD ACCOUNT'
        ELSE 'Wholesales'
    END AS `Canal`,
    COALESCE(b.CONTAINER_SIZE_ID, 'FULL CASE') AS `Container Size`,
    b.PALLET_ID AS `Pallet ID`,
    CASE WHEN b.DESTINATION_ADDRESS_STATE IN ('AM', 'AP', 'RR', 'RO', 'AC') THEN 'Com PIN' ELSE 'Sem PIN' END AS `PIN`,
    DATE_FORMAT(CONVERT_TZ(b.CREATED_TIMESTAMP, '+00:00', '-03:00'), '%d/%m/%Y %H')    AS `Data de Criacao Delivery`,
    DATE_FORMAT(CONVERT_TZ(b.UPDATED_TIMESTAMP, '+00:00', '-03:00'), '%d/%m/%Y %H:%i') AS `Data de UpDate`
FROM (
    SELECT
        ord.order_id, ord.MINIMUM_STATUS, ord.MAXIMUM_STATUS, ord.billing_account_number, ord.CREATED_TIMESTAMP,
        ord.single_unit_order, ord.order_type, ord.PRE_PACK_TYPE_ID, ord.DESTINATION_ADDRESS_STATE,
        ord.BILL_TO_FACILITY_ID, ord.EXT_DHL_CUST_ORD_REF,
        ord.destination_address_firstname                              AS dest_nome,
        COALESCE(ord.BILL_TO_FACILITY_ID, ord.EXT_DHL_CUSTOMER_BILL_TO) AS bill_to,
        LEFT(ord.EXT_DHL_CUST_ORD_REF, 6)                               AS ref6,
        ord.JSON_STORE ->> '$.Fields."extend::DhlRteStratAttr2"'        AS attr2,
        ord.JSON_STORE ->> '$.Fields."extend::DhlRteStratAttr3"'        AS attr3,
        COALESCE(ord.BILL_TO_FACILITY_ID, ord.EXT_DHL_CUSTOMER_BILL_TO) IN (
            '7000015178', '7000010697', '7000019462', '7000010082', '7000014631', '7000019461', '7000013579',
            '7000020143', '7000019935', '7000012725', '7000011759', '7000008231', '7000000198', '7000011080',
            '7000011719', '7000010081', '7000019460', '7000007686', '7000013590', '7000005877', '7000014619',
            '7000019176', '7000010097', '7000014207', '7000006163', '7000012595', '7000012730', '7000008470',
            '7000013591', '7000010093', '7000016948', '7000015296', '7000016410', '7000013856', '7000014257',
            '7000013853', '7000013823', '7000006650', '7000005956', '7000014173', '7000010699', '7000010084',
            '7000010088', '7000006652', '7000013578', '7000012240', '7000006939', '7000007365', '7000018109',
            '7000011645', '7000011555', '7000014611', '7000010096', '7000011047', '7000011048', '7000014287',
            '7000014116', '7000018113', '7000007512', '7000016956', '7000016957', '7000010100', '7000005890',
            '7000019286', '7000019285', '7000016412', '7000012331', '7000014115', '7000018108', '7000016949',
            '7000012329', '7000010695', '7000014174', '7000013045', '7000011049', '7000007467', '7000012330',
            '7000013577', '7000011083', '7000007612', '7000016413', '7000012713', '7000010090', '7000010089',
            '7000010696', '7000011646', '7000012327', '7000011746', '7000008769', '7000011081', '7000010092',
            '7000011082', '7000012194', '7000007146', '7000008230', '7000011361', '7000014878'
        )                                                               AS is_franchise,
        olpn.olpn_id,
        CASE olpn.status
            WHEN '0000' THEN 'Initiated'
            WHEN '1000' THEN 'Created'
            WHEN '6800' THEN 'Picking'
            WHEN '7000' THEN 'Picked'
            WHEN '7100' THEN 'Packing'
            WHEN '7200' THEN 'Packed'
            WHEN '7600' THEN 'Manifested'
            WHEN '7800' THEN 'Loaded'
            WHEN '7900' THEN 'PendingShipConfirm'
            WHEN '8000' THEN 'Shipped'
            WHEN '9000' THEN 'Cancelled'
        END                                                             AS Status_Olpn,
        COALESCE(olpn.SHIP_VIA_ID,
                 MAX(olpn.SHIP_VIA_ID) OVER (PARTITION BY ord.order_id)) AS ship_via,
        olpn.CURRENT_LOCATION_ID, olpn.LAST_LOCATION_ID, olpn.CROSS_REFERENCE_LPN_ID, olpn.UPDATED_TIMESTAMP,
        CAST(olpn.TOTAL_LPN_QTY AS SIGNED)                              AS Olpn_Qty,
        olpn.ORDER_PLANNING_RUN_ID, olpn.PALLET_ID, olpn.tracking_number, olpn.CONTAINER_SIZE_ID, olpn.SHIPMENT_ID,
        ordl.LOADED_DATE_TIME
    FROM default_dcorder.dco_order ord
    LEFT JOIN default_pickpack.ppk_olpn olpn
           ON olpn.org_id   = ord.org_id
          AND olpn.order_id = ord.order_id
          AND olpn.status  <> '9000'
    LEFT JOIN (
        SELECT org_id, order_id, MAX(LOADED_DATE_TIME) AS LOADED_DATE_TIME
        FROM default_dcorder.dco_order_line
        WHERE org_id = :org
          AND order_id IN (SELECT order_id FROM ids)
        GROUP BY org_id, order_id
    ) ordl
           ON ordl.org_id   = ord.org_id
          AND ordl.order_id = ord.order_id
    WHERE ord.org_id = :org
      AND ord.order_id IN (SELECT order_id FROM ids)
) AS b
ORDER BY `Cliente`, `Posicao Atual`, `Delivery`"""


def pedidos_packed(com_picked):
    status = "'7000', '7100', '7200'" if com_picked else "'7200'"
    return PEDIDOS.replace('{ids}', IDS_PACKED.replace('{status}', status), 1)


PEDIDOS_LISTA = PEDIDOS.replace('{ids}', IDS_LISTA, 1)

# O activity tracking das orders coladas: pelo ORDER_ID e pelos cartons (CONTAINER_ID = OLPN_ID) delas, nos últimos dias.
ATIVIDADES = """
WITH
""" + IDS_LISTA + """,
olpns AS (
    SELECT DISTINCT o.OLPN_ID AS olpn_id, o.ORDER_ID AS order_id
    FROM default_pickpack.ppk_olpn o
    JOIN ids ON ids.order_id = o.ORDER_ID
    WHERE o.ORG_ID = :org
)
SELECT x.pedido, x.container, x.transaction_id, x.criteria_id, x.tipo, x.quando, x.usuario, x.tarefa, x.origem, x.destino, x.quantidade
FROM (
    SELECT a.PK, a.ORDER_ID AS pedido, a.CONTAINER_ID AS container, a.TRANSACTION_ID AS transaction_id, a.CRITERIA_ID AS criteria_id,
           a.TRANSACTION_TYPE_ID AS tipo, a.ACTIVITY_DATE_TIME AS quando, a.USER_ID AS usuario, a.TASK_ID AS tarefa,
           a.SOURCE_LOCATION_ID AS origem, a.TARGET_LOCATION_ID AS destino, a.QUANTITY AS quantidade
    FROM default_task.tsk_activity_tracking a
    JOIN ids ON ids.order_id = a.ORDER_ID
    WHERE a.ORG_ID = :org AND a.ACTIVITY_DATE_TIME >= :desde
    UNION
    SELECT a.PK, olpns.order_id, a.CONTAINER_ID, a.TRANSACTION_ID, a.CRITERIA_ID,
           a.TRANSACTION_TYPE_ID, a.ACTIVITY_DATE_TIME, a.USER_ID, a.TASK_ID,
           a.SOURCE_LOCATION_ID, a.TARGET_LOCATION_ID, a.QUANTITY
    FROM default_task.tsk_activity_tracking a
    JOIN olpns ON olpns.olpn_id = a.CONTAINER_ID
    WHERE a.ORG_ID = :org AND a.ACTIVITY_DATE_TIME >= :desde
) x
ORDER BY x.pedido, x.quando DESC
LIMIT 50000"""
