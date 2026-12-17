# Painel de Pedidos · Streamlit

Painel em [Streamlit](https://streamlit.io) para acompanhar os pedidos do e-commerce e do B2B no Manhattan:

- **Tarefas:** as tarefas B2C, PP, BYOrder e Persona, na execução e no Work Release (RFCM), por cliente, status e
  andar. Mostra as abertas e, se você quiser, as Completed das últimas horas.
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
- [Publicar no GitHub](#publicar-no-github)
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
| `PEDIDOS_HORAS_COMPLETED` | Horas de tarefas Completed, pela última atualização, que entram em *Mostrar › Completed* (padrão 12). |

## Telas

### Tarefas

- **Filtros:** Tipo (B2C, PP, BYORDER, PERSONA), Origem (Execução ou Release/RFCM), Andar e Cliente.
  Cada filtro mostra quantas tarefas tem, contando os outros filtros.
- **Mostrar:** os status das tarefas, um ou vários (RFCM, Held, Ready For Assignment, Assigned, In Progress, Completed).
  **Todos** marca todos os status (inclusive Completed); desmarque os que não quiser. Sem nenhum escolhido,
  mostra o total das tarefas abertas. **Completed** traz as tarefas com status Completed (8000)
  atualizadas nas últimas `PEDIDOS_HORAS_COMPLETED` horas.
- **Contar por:** tarefas, peças ou pedidos.
- **Quadro cliente × andar:** clique no nome do cliente para abrir ou fechar os status dele (ou use *Expandir tudo* /
  *Recolher tudo*). Clique num número para listar as tarefas dele; clicar de novo tira o filtro.
- **Lista de tarefas:** uma linha por tarefa, com tipo, origem, status, clientes, andares, peças, faltam bipar (só In Progress),
  pedidos, carrinho, usuário e idade (🟢 até 2h, 🟡 até 8h, 🔴 mais). Tem busca e *Exportar CSV (Excel)*.
- **Atualização:** a tela se atualiza sozinha a cada 2 min.

### Pedidos Packed

![Pedidos Packed](docs/packed.png)

- **Origem dos pedidos:** *Automático* traz os pedidos com carton Packed criados nos últimos N dias (com a opção de
  incluir Picked/Packing do PutWall). *Colar deliveries* busca uma lista colada, até 5.000 por vez.
  Os pedidos B2B (order começando com 7) ficam de fora nos dois modos; na lista colada, a tela diz quantos ignorou.
- **Por cliente e análise:** quantos pedidos de cada cliente caem em cada Análise. Clique num número para listar os
  cartons; clicar de novo tira o filtro.
- **Gaylord's de Expedição, Induzir Na PaPer Pro e Impressoras PutWall:** os cartons por posição e pelo horário da última atualização.
  Clique na posição para abrir ou fechar os horários dela (ou use *Expandir tudo* / *Recolher tudo*). Clique num
  número para listar os cartons daquela linha; clicar de novo tira o filtro.
- **Onde estão:** a posição atual dos cartons de cada cliente. Clique no cliente para abrir ou fechar as posições dele.
- **Limpar seleção:** tira os filtros dos quadros, a busca e os filtros de cliente e análise.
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
- **Status da execução (`tsk_task.STATUS`):** 1000 Created, 2000 Held, 3000 Ready For Assignment, 5000 Assigned,
  7000 In Progress e 8000 Completed. As abertas entram pela data de criação (`PEDIDOS_DIAS_TAREFAS`); as Completed,
  numa consulta à parte, pela última atualização (`PEDIDOS_HORAS_COMPLETED`). Se a das Completed falhar, só ela
  fica de fora e a tela avisa.
- **Peças:** soma de `QUANTITY` das linhas da tarefa (sem as canceladas). **Faltam bipar** é `QUANTITY − COMPLETED_QUANTITY`
  e só aparece nas tarefas In Progress.
- **Cliente, SLA, Canal e Transportadora:** a mesma regra da consulta de deliveries do time.
- **Análise:** a fórmula SE da planilha, na mesma ordem. Por exemplo, posição `GP*` é *Em Gaylord's de Expedição*;
  Packed/Packed, Single e com NF é *Induzir Na PaPer Pro*; `PC*`/`PB*` ou Criteria `B2C_LABEL` (última atividade do carton) é *Impressoras PutWall*; Multi, Picked, sem
  posição e com Cross Reference é *Retirado-Falta dar pack*; Shipped é *Pedido Entregue*; `PW*` Picked sem NF é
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

## Publicar no GitHub

Crie o repositório **vazio** no GitHub (sem README, sem `.gitignore` e sem licença) e, na pasta do projeto:

```bat
git remote add origin https://github.com/<usuario>/<repositorio>.git
git push -u origin main
```

Antes de cada push, confira com `git status` que o `.env`, certificados e executáveis não estão na lista.

## Segurança

- **Fora do git:** o `.env` (senha do banco), os certificados (`*.pem`, `*.key`, `certs/`) e os executáveis
  (`*.exe`, `*.zip`) estão no `.gitignore`. O `.env.example` tem só exemplos.
- **Usuário do banco:** use um usuário do MySQL só com `SELECT`. O app ainda abre cada conexão em
  `SET SESSION TRANSACTION READ ONLY`.
- **Rede:** o painel não tem login. Deixe-o acessível só na rede interna.
