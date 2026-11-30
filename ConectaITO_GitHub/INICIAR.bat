@echo off
cd /d "%~dp0"
where py >nul 2>&1
if errorlevel 1 (
  echo No se encontro el iniciador py de Python. Instala Python para Windows.
  pause
  exit /b 1
)
py -c "import streamlit,pandas,plotly,psycopg,numpy" >nul 2>&1
if errorlevel 1 (
  echo Instalando dependencias necesarias...
  py -m pip install -r requirements.txt
  if errorlevel 1 goto :error
)
start "" "http://localhost:8501"
py -m streamlit run app.py --server.port 8501
if errorlevel 1 goto :error
exit /b 0
:error
echo No se pudo iniciar. Revisa los mensajes de la consola.
pause
exit /b 1
