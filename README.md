# ConectaITO 2.0

Proyecto académico de Ingeniería en Sistemas Computacionales: sistema de apoyo a decisiones sobre rendimiento territorial de Internet. Python, Streamlit, Plotly, pandas y PostgreSQL.

## Módulos
Resumen ejecutivo, rendimiento, histórico, geografía, calidad y toma de decisiones. Los datos corresponden a cuadrículas, no a edificios o redes internas del Instituto Tecnológico de Oaxaca.

## Demostración pública
En Streamlit Community Cloud seleccionar `app_publica.py` como archivo principal (rama `main`). No requiere credenciales de base de datos; deshabilita las conexiones SQL y la carga de archivos por visitantes. Usa `datos/cuadriculas_ookla_validadas.csv` si está incluido; de otro modo usa `datos/referencia_documentada.csv`, dos observaciones transcritas del informe y expresamente identificadas como tales. No se afirma que la copia documental conserve evidencia SHA-256.

## Ejecución local
Requiere Python 3.12 o 3.14 y pip. En Windows:

```powershell
py -m pip install -r requirements.txt
py -m unittest discover -s tests -v
py -m streamlit run app.py
```

Abrir http://localhost:8501. Para conectar a PostgreSQL seleccionar la fuente SQL e introducir datos de conexión en la interfaz local. Requiere una base ya creada con los esquemas `conectaito_real` y `conectaito_dw`; las consultas incluidas son de verificación y no crean las tablas. Nunca publicar contraseñas, tokens, archivos `.env` ni `.streamlit/secrets.toml`. Para usar datos de una carpeta externa en modo local, definir `CONECTAITO_DATOS` o cargar el CSV validado mediante la interfaz.

## Datos y atribución
Fuente: Speedtest by Ookla Global Fixed and Mobile Network Performance Map Tiles, consultada mediante ArcGIS el 19 de noviembre de 2026. Periodo de la copia documental: 2026-T1. Se trata de dos observaciones agregadas, que representan 132 pruebas reportadas; no son mediciones del campus.

- Fuente y descripción: https://github.com/teamookla/ookla-open-data
- Licencia de los datos abiertos Ookla: https://creativecommons.org/licenses/by-nc-sa/4.0/ (uso no comercial, atribución y compartir igual). Verificar también las condiciones de redistribución del servicio ArcGIS específico antes de publicar sus archivos originales.
- Los datos se distinguen del código. No se concede automáticamente una licencia de software al código.

La ampliación del histórico y el pipeline de carga se encuentran pendientes. No se incluyen observaciones inventadas ni un respaldo de la base de datos privada.
