"""Punto de entrada exclusivo para Streamlit Community Cloud."""
import os
import runpy
from pathlib import Path
os.environ['CONECTAITO_PUBLICO'] = '1'
runpy.run_path(str(Path(__file__).resolve().parent / 'app.py'), run_name='__main__')
