# Painel de Pedidos · Streamlit

Painel em [Streamlit](https://streamlit.io) para acompanhar os pedidos do e-commerce e do B2B no Manhattan:

- **Tarefas:** as tarefas B2C, PP, BYOrder e Persona abertas, na execução e no Work Release (RFCM), por cliente,
  status e andar.
- **Pedidos Packed:** onde estão os cartons Packed (Posição Atual), com a coluna **Análise** da planilha.
- **Rastrear Order:** a posição de cada carton das orders coladas e a última atividade dele no activity tracking.

![Tarefas](docs/tarefas.png)

- **Só leitura:** o app nunca escreve no banco do Manhattan (MySQL). Cada conexão abre em `READ ONLY` e nenhuma
  consulta passa de 3 minutos.
- **Leve para o banco:** cada consulta fica guardada por 60 s, então várias pessoas olhando a mesma tela não repetem
  a consulta no banco.
- **Tema e telas:** claro e escuro, e funciona no computador, no tablet e no celular.

## Sumário

- [Como rodar](#como-rodar)
- [Configuração (.env)](#configuração-env)
- [Telas](#telas)
- [Regras](#regras)
- [Estrutura do projeto](#estrutura-do-projeto)
- [Segurança](#segurança)

## Como rodar

Precisa de **Python 3** (testado no 3.13).

```bat
pip install -r requirements.txt
copy .env.example .env      &rem e preencha os dados do banco
rodar.bat                   &rem abre em http://localhost:8511
```

### Modo demo (sem banco)

Para conhecer o painel sem acesso ao banco, o modo demo gera dados de exemplo:

```bat
rodar_demo.bat              &rem abre em http://localhost:8512
```

### Em outro sistema (Linux/macOS)

```bash
pip install -r requirements.txt
cp .env.example .env
python -m streamlit run app.py --server.port 8511
# demo:
PEDIDOS_DEMO=1 python -m streamlit run app.py --server.port 8512
```

Para acessar de outros computadores ou celulares da rede, abra `http://<ip-do-computador>:8511`.

## Configuração (.env)

Copie o `.env.example` para `.env` e preencha. O `.env` **nunca** vai para o git.

| Variável | Para que serve |
|---|---|
| `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME` | Banco do Manhattan (MySQL). Use um usuário só com `SELECT`. |
| `DB_SSL_CA`, `DB_SSL_CERT`, `DB_SSL_KEY` | SSL (opcional). Caminho do `.pem`, relativo à pasta do projeto ou absoluto. |
| `DB_SSL_VERIFY_IDENTITY` | `1` para conferir o nome do servidor no certificado. |
| `PEDIDOS_DEMO` | `1` gera dados de exemplo, sem banco. |
| `PEDIDOS_ORG` | ORG_ID do Manhattan. |
| `PEDIDOS_CACHE_S` | Segundos que uma consulta fica guardada (padrão 60). |
| `PEDIDOS_DIAS_TAREFAS` | Dias de tarefas abertas que entram na tela de Tarefas (padrão 14). |

## Telas

### Tarefas

- **Filtros:** Tipo (B2C, PP, BYORDER, PERSONA), Origem (Execução ou Release/RFCM), Status, Andar e Cliente.
  Cada filtro mostra quantas tarefas tem, contando os outros filtros.
- **Mostrar:** quais status entram na conta: Todos (o total), Ready For Assignment, Held ou RFCM.
- **Contar por:** tarefas, peças ou pedidos. Em peças, escolha também:
  - **Todas:** todas as peças das tarefas.
  - **Completed:** as peças já bipadas (só as tarefas que têm peça bipada, também nos cartões e na lista).
  - **In Progress:** só as tarefas In Progress com peça ainda por bipar (quantidade − já separada), também nos cartões e na lista.
- **Quadro cliente × andar:** clique no nome do cliente para abrir ou fechar os status dele (ou use *Expandir tudo* /
  *Recolher tudo*). Clique num número para listar as tarefas dele; clicar de novo tira o filtro.
- **Lista de tarefas:** uma linha por tarefa, com tipo, origem, status, clientes, andares, peças, completed, faltam bipar (só In Progress),
  pedidos, carrinho, usuário e idade (🟢 até 2h, 🟡 até 8h, 🔴 mais). Tem busca e *Exportar CSV (Excel)*.
- **Atualização:** a tela se atualiza sozinha a cada 2 min.

### Pedidos Packed

![Pedidos Packed](docs/packed.png)

- **Origem dos pedidos:** *Automático* traz os pedidos com carton Packed criados nos últimos N dias (com a opção de
  incluir Picked/Packing do PutWall). *Colar deliveries* busca uma lista colada, até 5.000 por vez.
- **Por cliente e análise:** quantos pedidos de cada cliente caem em cada Análise. Clique num número para listar os
  cartons.
- **GP Expedição, Induzir Paper Pro e Impressora:** os cartons por posição e pelo horário da última atualização.
  Clique numa linha para listar.
- **Onde estão:** a posição atual dos cartons de cada cliente.
- **Cartons:** a tabela com busca, filtro de cliente e análise, *Todas as colunas* e exportar CSV.

### Rastrear Order

- **Busca:** cole as orders (até 2.000) e escolha quantos dias de atividades buscar.
- **Cartons:** cada carton mostra a posição atual e a última atividade (Transaction ID, Criteria e data).
- **Atividades:** clique num carton para ver todas as atividades dele no activity tracking.
- **Avisos:** a tela avisa quais orders não foram encontradas.

### Conferir banco

- **Testar a conexão:** confere se a sessão está só leitura e roda as consultas principais uma vez, mostrando
  quantas linhas vieram e quanto tempo levou.
- **Listar os status:** mostra os status do Work Release e da execução, para conferir a regra do RFCM.

### Barra lateral

- **Ler o banco agora:** esquece o que estava guardado e consulta o banco de novo.
- **Tema claro/escuro:** menu **⋮** › **Settings** › **Theme**.

<img src="docs/celular.png" alt="Tarefas no celular" width="260">

## Regras

- **Tipo da tarefa:**
  - **PERSONA:** transações de Persona (`_Per`, `_Per_M`, `_BYOrder_PER`) ou grupo `PERSO*`.
  - **BYORDER:** transação ou grupo BYOrder.
  - **PP:** a transação de PP.
  - **B2C:** o resto.
- **Andar:** sai do endereço de origem (`M3-104` → M3, `PD-M3` → M3).
- **Release (RFCM):** tarefas do Work Release (`wr_task`) que ainda não viraram tarefa de execução (`tsk_task`).
  Se essa consulta falhar, a tela avisa e continua mostrando as de execução.
- **Cliente, SLA, Canal e Transportadora:** a mesma regra da consulta de deliveries do time.
- **Análise:** a fórmula SE da planilha, na mesma ordem. Por exemplo, posição `GP*` é *GP Expedição*;
  Packed/Packed, Single e com NF é *Induzir Paper Pro*; `PC*`/`PB*` é *Impressora*; `PW*` Picked sem NF é
  *Cub´s PutWall Picked Sem NF*.
- **Horários:** o Manhattan grava em UTC; as telas mostram no horário local (UTC-3).

## Estrutura do projeto

```
app.py                  navegação
paginas/                uma página por tela
  comum.py              cache das consultas, barra lateral, tabelas e CSV
  tarefas.py
  packed.py
  rastreio.py
  conferir.py
pedidos/
  config.py             .env e parâmetros
  db.py                 conexão MySQL só leitura
  sql.py                as consultas (todas SELECT)
  dados.py              regras: tipo, andar, Análise, rastreio
  demo.py               dados de exemplo
static/responsivo.css   ajustes para tablet e celular
.streamlit/config.toml  tema claro e escuro
```

## Segurança

- **Fora do git:** o `.env` (senha do banco), os certificados (`*.pem`, `*.key`, `certs/`) e os executáveis
  (`*.exe`, `*.zip`) estão no `.gitignore`. O `.env.example` tem só exemplos.
- **Usuário do banco:** use um usuário do MySQL só com `SELECT`. O app ainda abre cada conexão em
  `SET SESSION TRANSACTION READ ONLY`.
- **Rede:** o painel não tem login. Deixe-o acessível só na rede interna.
