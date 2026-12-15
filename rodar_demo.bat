@echo off
cd /d "%~dp0"
set PEDIDOS_DEMO=1
python -m streamlit run app.py --server.port 8512
