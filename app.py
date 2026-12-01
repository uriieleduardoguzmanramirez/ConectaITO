
import json
import os

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from indicadores import (
    validar, ponderado, agrupar,
    historico_comparable, bounds, METRICAS
)

from archivos import (
    ROOT, CSV_NAME, encontrar_datos,
    leer_csv, integridad
)

from conexion import leer_sql


# ==========================================================
# CONFIGURACION GENERAL
# ==========================================================

st.set_page_config(
    page_title="ConectaITO",
    page_icon="📡",
    layout="wide"
)

COLORS = {
    "Fija": "#087F8C",
    "Móvil": "#E89A36"
}

ORDEN_RED = ["Fija", "Móvil"]

UNIDADES = {
    "descarga_mbps": "Mbps",
    "subida_mbps": "Mbps",
    "latencia_ms": "ms"
}

st.markdown("""
<style>

.block-container {
    padding-top: 2rem;
    padding-bottom: 2rem;
    max-width: 1500px;
}

[data-testid="stMetric"] {
    background: white;
    border: 1px solid #dce5ef;
    border-radius: 12px;
    padding: 14px 18px;
    min-height: 100px;
}

[data-testid="stMetricValue"] {
    font-size: 1.65rem;
}

.banner {
    background: linear-gradient(110deg,#142e4b,#146f7c);
    color: white;
    border-radius: 14px;
    padding: 24px 28px;
    margin-bottom: 12px;
}

.banner h1 {
    font-size: 2rem;
    color: white;
    margin: 0;
}

.banner p {
    margin: 8px 0 0;
    color: #daedf2;
}

.kicker {
    font-size: .70rem;
    font-weight: 700;
    letter-spacing: .14em;
    color: #ade6e8;
    margin-bottom: 10px;
}

</style>
""", unsafe_allow_html=True)


# ==========================================================
# FUNCIONES DE PRESENTACION
# ==========================================================

def fmt(valor, unidad=""):
    if valor is None or pd.isna(valor):
        return "N/D"

    return f"{valor:,.2f} {unidad}".strip()


def figshow(fig, key=None):

    fig.update_layout(
        height=350,
        margin=dict(l=15, r=15, t=35, b=25),
        font=dict(size=12),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="white",
        legend_title_text="",
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="center",
            x=0.5
        )
    )

    if any(trace.type == "bar" for trace in fig.data):

        fig.update_layout(
            bargap=0.65,
            bargroupgap=0.30
        )

        if fig.layout.barmode == "group":
            fig.update_traces(
                width=None,
                selector=dict(type="bar")
            )
        else:
            fig.update_traces(
                width=0.24,
                selector=dict(type="bar")
            )

        fig.update_traces(
            textposition="outside",
            textfont=dict(size=12),
            cliponaxis=False,
            selector=dict(type="bar")
        )

        fig.update_xaxes(
            type="category",
            tickfont=dict(size=11),
            automargin=True
        )

        fig.update_yaxes(
            rangemode="tozero",
            gridcolor="#E5EDF4",
            tickfont=dict(size=11),
            automargin=True
        )

    st.plotly_chart(
        fig,
        width="stretch",
        key=key,
        config={"displaylogo": False}
    )


def mostrar_tabla(df):

    tabla = df.copy()

    nombres = {
        "quadkey": "Cuadrícula",
        "periodo": "Periodo",
        "anio": "Año",
        "trimestre": "Trimestre",
        "red": "Tipo de red",
        "descarga_mbps": "Descarga (Mbps)",
        "subida_mbps": "Subida (Mbps)",
        "latencia_ms": "Latencia (ms)",
        "pruebas": "Pruebas",
        "dispositivos": "Dispositivos",
        "observaciones": "Observaciones",
        "lon": "Longitud",
        "lat": "Latitud",
        "zona": "Zona"
    }

    for columna in METRICAS:
        if columna in tabla.columns:
            tabla[columna] = pd.to_numeric(
                tabla[columna], errors="coerce"
            ).round(2)

    if "quadkey" in tabla.columns:
        tabla["quadkey"] = tabla["quadkey"].astype(str)

    st.dataframe(
        tabla.rename(columns=nombres),
        hide_index=True,
        width="stretch"
    )


# ==========================================================
# MENU LATERAL Y FUENTE DE INFORMACION
# ==========================================================

st.sidebar.title("📡 ConectaITO")

st.sidebar.caption(
    "ANÁLISIS TERRITORIAL DE CONECTIVIDAD"
)

PUBLICO = os.environ.get("CONECTAITO_PUBLICO") == "1"

if PUBLICO:

    st.sidebar.caption(
        "Consulta pública de indicadores"
    )

    mode = "Archivos existentes"

    folder = (
        ROOT / "datos"
        if (ROOT / "datos" / CSV_NAME).is_file()
        else None
    )

else:

    mode = st.sidebar.radio(
        "Fuente de información",
        ["Archivos existentes", "PostgreSQL"]
    )

    folder = encontrar_datos()

conciliacion = None
report_folder = None


# ==========================================================
# CONEXION A POSTGRESQL
# ==========================================================

if mode == "PostgreSQL":

    try:
        secrets = dict(st.secrets.get("postgres", {}))
    except Exception:
        secrets = {}

    with st.sidebar.expander(
        "Conexión PostgreSQL", expanded=True
    ):

        host = st.text_input(
            "Servidor", secrets.get("host", "localhost")
        )

        port = st.number_input(
            "Puerto",
            min_value=1,
            max_value=65535,
            value=int(secrets.get("port", 5432))
        )

        db = st.text_input(
            "Base de datos",
            secrets.get("dbname", "conectaito_db")
        )

        user = st.text_input(
            "Usuario", secrets.get("user", "postgres")
        )

        password = st.text_input(
            "Contraseña",
            secrets.get("password", ""),
            type="password"
        )

        if st.button(
            "Conectar / actualizar",
            width="stretch"
        ):
            st.session_state["sql_activo"] = True

    if not st.session_state.get("sql_activo"):
        st.info("Configura la conexión a PostgreSQL.")
        st.stop()

    try:

        raw, conciliacion = leer_sql({
            "host": host,
            "port": port,
            "dbname": db,
            "user": user,
            "password": password
        })

    except Exception as e:

        st.error(
            "No fue posible consultar PostgreSQL. "
            "Verifica el servicio y las credenciales."
        )

        st.caption(type(e).__name__)
        st.stop()

    source = "PostgreSQL · conectaito_dw"
    source_kind = "sql"


# ==========================================================
# LECTURA DE ARCHIVOS
# ==========================================================

else:

    upload = None if PUBLICO else st.sidebar.file_uploader(
        "Importar CSV", type=["csv"]
    )

    try:

        if upload is not None:

            raw = leer_csv(upload)
            source = "Archivo CSV importado"
            source_kind = "upload"

        elif folder:

            raw = leer_csv(folder / CSV_NAME)
            source = "Ookla Open Data · CSV procesado"
            source_kind = "csv"
            report_folder = folder

        else:

            raw = leer_csv(
                ROOT / "datos" / "referencia_documentada.csv"
            )

            source = "Ookla Open Data · Referencia documental"
            source_kind = "reference"

    except Exception:

        st.error("No fue posible leer el archivo de datos.")
        st.stop()


# ==========================================================
# VALIDACION
# ==========================================================

try:

    data, report, issues = validar(raw)

except Exception as e:

    st.error(
        f"No se pudo validar la información: {e}"
    )

    st.stop()


# ==========================================================
# NAVEGACION Y FILTROS
# ==========================================================

st.sidebar.divider()

page = st.sidebar.radio(
    "Módulos",
    [
        "Resumen ejecutivo",
        "Rendimiento",
        "Histórico",
        "Geografía",
        "Calidad de datos",
        "Toma de decisiones"
    ]
)

st.sidebar.divider()

years = sorted(data.anio.unique().tolist())
grids = sorted(data.quadkey.unique().tolist())

reds = [
    r for r in ORDEN_RED
    if r in data.red.unique()
]

zonas = {
    clave: f"Zona {i + 1:02d}"
    for i, clave in enumerate(grids)
}

year = st.sidebar.multiselect(
    "Año", years, default=years
)

periodos_disponibles = sorted(
    data.loc[
        data.anio.isin(year), "periodo"
    ].unique().tolist()
)

period = st.sidebar.multiselect(
    "Periodo",
    periodos_disponibles,
    default=periodos_disponibles,
    key="periodos_" + "_".join(map(str, year))
)

red = st.sidebar.multiselect(
    "Red", reds, default=reds
)

grid = st.sidebar.multiselect(
    "Cuadrícula", grids, default=grids
)

f = data[
    data.anio.isin(year)
    & data.periodo.isin(period)
    & data.red.isin(red)
    & data.quadkey.isin(grid)
].copy()

st.sidebar.caption(
    "Instituto Tecnológico de Oaxaca"
)


# ==========================================================
# ENCABEZADO PRINCIPAL
# ==========================================================

st.markdown(
    '<div class="banner">'
    '<div class="kicker">'
    'INSTITUTO TECNOLÓGICO DE OAXACA · '
    'SISTEMA DE APOYO A DECISIONES'
    '</div>'
    '<h1>ConectaITO</h1>'
    '<p>Análisis territorial del rendimiento de Internet '
    'para la toma de decisiones</p>'
    '</div>',
    unsafe_allow_html=True
)

st.caption("Fuente activa: " + source)

if source_kind == "reference":

    st.caption(
        "Registros de Ookla reproducidos de la investigación. "
        "Los archivos originales no están vinculados."
    )

if report["rechazados"] or report["duplicados"]:

    st.warning(
        f"Registros rechazados: {report['rechazados']} | "
        f"Duplicados excluidos: {report['duplicados']}."
    )

if conciliacion is not None:

    relacional = conciliacion["relacional"]
    estrella = conciliacion["estrella"]

    if relacional == estrella:

        st.caption(
            f"Conciliación de conteos SQL: "
            f"{relacional} = {estrella}. "
            "No implica igualdad de todos los campos."
        )

    else:

        st.warning(
            "Existe una diferencia entre el modelo "
            "relacional y el dimensional."
        )

if f.empty and page != "Calidad de datos":

    st.info(
        "No hay registros para los filtros seleccionados."
    )

    st.stop()


# ==========================================================
# INDICADORES Y GRAFICAS
# ==========================================================

def kpis():

    for col, metric in zip(st.columns(3), METRICAS):

        col.metric(
            METRICAS[metric].split(" (")[0] + " ponderada",
            fmt(
                ponderado(f, metric),
                UNIDADES[metric]
            )
        )

    valores = [
        ("Pruebas reportadas", int(f.pruebas.sum())),
        ("Observaciones", len(f)),
        ("Cuadrículas", f.quadkey.nunique()),
        ("Periodos", f.periodo.nunique())
    ]

    for col, (label, value) in zip(
        st.columns(4), valores
    ):
        col.metric(label, f"{value:,}")

    st.caption(
        "Promedios ponderados por el número de pruebas. "
        "La latencia considera los valores disponibles."
    )


def grafica_red(metric):

    agg = agrupar(f, ["red"])

    fig = px.bar(
        agg,
        x="red",
        y=metric,
        color="red",
        text_auto=".2f",
        color_discrete_map=COLORS,
        category_orders={"red": ORDEN_RED},
        labels={
            "red": "Tipo de red",
            metric: METRICAS[metric]
        },
        hover_data=["pruebas", "observaciones"]
    )

    fig.update_layout(showlegend=False)

    return fig


def grafica_territorial(metric):

    agg = agrupar(f, ["quadkey", "red"])

    agg["quadkey"] = agg["quadkey"].astype(str)
    agg["zona"] = agg["quadkey"].map(zonas)

    fig = px.bar(
        agg,
        x="zona",
        y=metric,
        color="red",
        text_auto=".2f",
        barmode="group",
        color_discrete_map=COLORS,
        category_orders={
            "red": ORDEN_RED,
            "zona": list(zonas.values())
        },
        labels={
            "zona": "Zona territorial",
            "red": "Tipo de red",
            metric: METRICAS[metric],
            "quadkey": "QuadKey"
        },
        hover_data=[
            "quadkey",
            "pruebas",
            "observaciones"
        ]
    )

    fig.update_layout(showlegend=False)

    return fig, agg


def leyenda_red():

    st.markdown(
        '<div style="display:flex;justify-content:center;'
        'gap:25px;font-size:13px;">'
        '<span style="color:#087F8C;">'
        '■ Internet fijo</span>'
        '<span style="color:#E89A36;">'
        '■ Internet móvil</span>'
        '</div>',
        unsafe_allow_html=True
    )


# ==========================================================
# MODULO 1. RESUMEN EJECUTIVO
# ==========================================================

if page == "Resumen ejecutivo":

    st.header("Resumen ejecutivo")

    st.caption(
        "Indicadores generales de conectividad "
        "para las zonas y periodos seleccionados."
    )

    kpis()

    st.subheader("Comparación por tipo de red")

    a, b = st.columns(2, gap="medium")

    with a:

        st.markdown("**Velocidad de descarga**")

        figshow(
            grafica_red("descarga_mbps"),
            key="resumen_descarga"
        )

    with b:

        st.markdown("**Velocidad de subida**")

        figshow(
            grafica_red("subida_mbps"),
            key="resumen_subida"
        )

    leyenda_red()

    st.divider()

    st.subheader("Observaciones seleccionadas")

    mostrar_tabla(
        f[[
            "quadkey",
            "periodo",
            "red",
            *METRICAS,
            "pruebas",
            "dispositivos"
        ]]
    )


# ==========================================================
# MODULO 2. RENDIMIENTO
# ==========================================================

elif page == "Rendimiento":

    st.header("Rendimiento de Internet")

    st.caption(
        "Comparación del comportamiento de las redes "
        "fijas y móviles mediante sus indicadores."
    )

    kpis()

    metric = st.selectbox(
        "Indicador a comparar",
        list(METRICAS),
        format_func=METRICAS.get
    )

    st.subheader("Análisis comparativo")

    fig1 = grafica_red(metric)
    fig2, agg = grafica_territorial(metric)

    valores = pd.to_numeric(
        pd.concat(
            [
                agrupar(f, ["red"])[metric],
                agg[metric]
            ],
            ignore_index=True
        ),
        errors="coerce"
    ).dropna()

    limite = (
        max(float(valores.max()) * 1.20, 1)
        if not valores.empty
        else 1
    )

    fig1.update_yaxes(range=[0, limite])
    fig2.update_yaxes(range=[0, limite])

    izquierda, derecha = st.columns(
        2, gap="medium"
    )

    with izquierda:

        st.markdown("**Comparación por tipo de red**")

        figshow(
            fig1,
            key="rendimiento_red"
        )

    with derecha:

        st.markdown("**Comparación territorial por red**")

        figshow(
            fig2,
            key="rendimiento_zona"
        )

    leyenda_red()

    st.caption(
        "Ambas gráficas utilizan la misma escala vertical "
        "para facilitar la comparación."
    )

    st.divider()

    st.subheader("Detalle del rendimiento por zona")

    mostrar_tabla(
        agg[[
            "zona",
            "quadkey",
            "red",
            *METRICAS,
            "pruebas",
            "observaciones"
        ]]
    )

    st.caption(
        "Cada zona corresponde a una cuadrícula "
        "geográfica identificada mediante QuadKey."
    )


# ==========================================================
# MODULO 3. HISTORICO
# ==========================================================

elif page == "Histórico":

    st.header("Evolución histórica")

    st.caption(
        "Comportamiento de los indicadores a través "
        "de los periodos disponibles."
    )

    metric = st.selectbox(
        "Indicador histórico",
        list(METRICAS),
        format_func=METRICAS.get
    )

    a, b, c = st.columns(3)

    a.metric("Periodos", f.periodo.nunique())
    b.metric("Cuadrículas", f.quadkey.nunique())

    c.metric(
        "Pruebas reportadas",
        f"{int(f.pruebas.sum()):,}"
    )

    agg = agrupar(
        f, ["periodo", "red"]
    ).sort_values("periodo")

    if f.periodo.nunique() < 2:

        st.info(
            "Para analizar la evolución temporal "
            "se requieren al menos dos trimestres."
        )

    else:

        # Se conservan los periodos sin información como
        # valores ausentes para evitar unir datos inexistentes.

        inicio = int(f.anio.min())
        fin = int(f.anio.max())

        calendario = [
            f"{a}-T{t}"
            for a in range(inicio, fin + 1)
            for t in range(1, 5)
        ]

        calendario = [
            p for p in calendario
            if min(f.periodo) <= p <= max(f.periodo)
        ]

        indice = pd.MultiIndex.from_product(
            [
                calendario,
                sorted(f.red.unique())
            ],
            names=["periodo", "red"]
        )

        graf = (
            agg.set_index(["periodo", "red"])
            .reindex(indice)
            .reset_index()
        )

        fig = px.line(
            graf,
            x="periodo",
            y=metric,
            color="red",
            markers=True,
            color_discrete_map=COLORS,
            category_orders={
                "red": ORDEN_RED,
                "periodo": calendario
            },
            labels={
                "periodo": "Trimestre",
                "red": "Tipo de red",
                metric: METRICAS[metric]
            }
        )

        fig.update_traces(
            line=dict(width=2.5),
            marker=dict(size=7),
            connectgaps=False
        )

        fig.update_xaxes(type="category")

        figshow(
            fig,
            key="historico_lineas"
        )

        st.caption(
            "La cobertura territorial puede variar "
            "entre los periodos disponibles."
        )

        st.subheader("Variación trimestral comparable")

        variation = historico_comparable(f, metric)

        if variation.empty:

            st.info(
                "No existen trimestres consecutivos "
                "con cuadrículas comunes para este indicador."
            )

        else:

            mostrar_tabla(variation.round(2))

    st.subheader("Registros por periodo")

    mostrar_tabla(agg)


# ==========================================================
# MODULO 4. GEOGRAFIA
# ==========================================================

elif page == "Geografía":

    st.header("Análisis geográfico")

    st.caption(
        "Distribución territorial de los indicadores "
        "de conectividad en las zonas seleccionadas."
    )

    metric = st.selectbox(
        "Indicador territorial",
        list(METRICAS),
        format_func=METRICAS.get
    )

    g = agrupar(
        f, ["quadkey"]
    ).reset_index(drop=True)

    g["quadkey"] = g["quadkey"].astype(str)
    g["zona"] = g["quadkey"].map(zonas)

    coords = [
        bounds(q)
        for q in g.quadkey
    ]

    g["lon"] = [
        (v[0] + v[2]) / 2
        for v in coords
    ]

    g["lat"] = [
        (v[1] + v[3]) / 2
        for v in coords
    ]

    a, b, c = st.columns(3)

    a.metric(
        "Cuadrículas analizadas",
        len(g)
    )

    b.metric(
        "Pruebas reportadas",
        f"{int(f.pruebas.sum()):,}"
    )

    c.metric(
        METRICAS[metric],
        fmt(
            ponderado(f, metric),
            UNIDADES[metric]
        )
    )

    vista = st.radio(
        "Vista geográfica",
        ["Mapa de calles", "Plano de coordenadas"],
        horizontal=True
    )

    valores = pd.to_numeric(
        g[metric], errors="coerce"
    ).dropna()

    minimo = float(valores.min()) if len(valores) else 0
    maximo = float(valores.max()) if len(valores) else 0

    def color_zona(valor):

        if pd.isna(valor):
            return "#94A3B8"

        if maximo == minimo:
            return "#087F8C"

        escala = (
            (valor - minimo)
            / (maximo - minimo)
        )

        return px.colors.sample_colorscale(
            "Teal",
            [0.25 + escala * 0.65]
        )[0]

    def transparencia(color, alpha=0.18):

        if color.startswith("#"):
            rgb = px.colors.hex_to_rgb(color)
        else:
            rgb = px.colors.unlabel_rgb(color)

        return (
            f"rgba({int(rgb[0])},"
            f"{int(rgb[1])},"
            f"{int(rgb[2])},{alpha})"
        )

    fig = go.Figure()

    es_mapa = vista == "Mapa de calles"

    # Primero se dibujan los limites territoriales.

    for i, r in g.iterrows():

        w, s, e, n = coords[i]

        color = color_zona(r[metric])
        relleno = transparencia(color, 0.18)

        if es_mapa:

            fig.add_trace(
                go.Scattermap(
                    lon=[w, e, e, w, w],
                    lat=[s, s, n, n, s],
                    mode="lines",
                    fill="toself",
                    fillcolor=relleno,
                    line=dict(
                        color=color,
                        width=2
                    ),
                    hoverinfo="skip",
                    showlegend=False
                )
            )

        else:

            fig.add_trace(
                go.Scatter(
                    x=[w, e, e, w, w],
                    y=[s, s, n, n, s],
                    mode="lines",
                    fill="toself",
                    fillcolor=relleno,
                    line=dict(
                        color=color,
                        width=2
                    ),
                    hoverinfo="skip",
                    showlegend=False
                )
            )

    # Despues se dibujan los centros de las cuadriculas.

    detalles = [
        (
            f"<b>{r.zona}</b><br>"
            f"QuadKey: {r.quadkey}<br>"
            f"{METRICAS[metric]}: {fmt(r[metric])}<br>"
            f"Pruebas: {int(r.pruebas)}<br>"
            f"Observaciones: {int(r.observaciones)}"
        )
        for _, r in g.iterrows()
    ]

    colores = [
        color_zona(v)
        for v in g[metric]
    ]

    if es_mapa:

        # Circulo exterior.

        fig.add_trace(
            go.Scattermap(
                lon=g.lon,
                lat=g.lat,
                mode="markers",
                marker=dict(
                    size=19,
                    color=colores
                ),
                hoverinfo="skip",
                showlegend=False
            )
        )

        # Centro blanco e informacion interactiva.

        fig.add_trace(
            go.Scattermap(
                lon=g.lon,
                lat=g.lat,
                mode="markers",
                marker=dict(
                    size=10,
                    color="#FFFFFF"
                ),
                text=detalles,
                hovertemplate="%{text}<extra></extra>",
                showlegend=False
            )
        )

        fig.update_layout(
            map=dict(
                style="open-street-map",
                center=dict(
                    lat=float(g.lat.mean()),
                    lon=float(g.lon.mean())
                ),
                zoom=14 if len(g) == 1 else 12
            ),
            height=460,
            margin=dict(l=0, r=0, t=0, b=0)
        )

    else:

        fig.add_trace(
            go.Scatter(
                x=g.lon,
                y=g.lat,
                mode="markers",
                marker=dict(
                    size=12,
                    color="#FFFFFF",
                    line=dict(
                        color=colores,
                        width=2
                    )
                ),
                text=detalles,
                hovertemplate="%{text}<extra></extra>",
                showlegend=False
            )
        )

        fig.update_xaxes(
            title="Longitud",
            tickformat=".5f",
            gridcolor="#E5EDF4"
        )

        fig.update_yaxes(
            title="Latitud",
            tickformat=".5f",
            scaleanchor="x",
            scaleratio=1,
            gridcolor="#E5EDF4"
        )

        fig.update_layout(
            height=440,
            plot_bgcolor="white",
            margin=dict(l=20, r=20, t=20, b=25)
        )

    fig.update_layout(
        hoverlabel=dict(
            bgcolor="white",
            font_size=13,
            font_color="#142e4b",
            bordercolor="#087F8C"
        )
    )

    st.plotly_chart(
        fig,
        width="stretch",
        config={"displaylogo": False},
        key="mapa_geografico"
    )

    if es_mapa:

        st.caption(
            "Cartografía: © OpenStreetMap contributors."
        )

    # Escala de colores para varias zonas.

    if maximo > minimo:

        gradiente = (
            '<div style="height:9px;border-radius:6px;'
            'background:linear-gradient(to right,'
            + color_zona(minimo) + ','
            + color_zona(maximo) + ');"></div>'
        )

        st.markdown(
            gradiente,
            unsafe_allow_html=True
        )

        a, b = st.columns(2)

        a.caption(
            f"Mínimo: {minimo:.2f} {UNIDADES[metric]}"
        )

        b.caption(
            f"Máximo: {maximo:.2f} {UNIDADES[metric]}"
        )

        st.caption(
            "Los tonos más oscuros representan valores "
            "mayores del indicador, no necesariamente "
            "un mejor rendimiento."
        )

    else:

        st.caption(
            "No hay diferencias de valor suficientes "
            "para establecer una escala territorial."
        )

    st.caption(
        "Los polígonos representan áreas territoriales. "
        "Los marcadores indican sus centros geográficos, "
        "no la ubicación individual de las mediciones."
    )

    st.subheader("Indicadores por zona")

    mostrar_tabla(
        g[[
            "zona",
            "quadkey",
            *METRICAS,
            "pruebas",
            "observaciones",
            "lon",
            "lat"
        ]].round(5)
    )

    with st.expander(
        "Metodología del análisis territorial"
    ):

        st.write(
            "Los límites geográficos se calculan mediante "
            "identificadores QuadKey. Cada cuadrícula "
            "representa un área de observación territorial."
        )

        st.write(
            "Los indicadores se calculan mediante "
            "promedios ponderados por el número de pruebas."
        )

        st.write(
            "Los resultados permiten comparar zonas con "
            "información disponible. No corresponden "
            "directamente a edificios o departamentos "
            "del Instituto Tecnológico de Oaxaca."
        )


# ==========================================================
# MODULO 5. CALIDAD DE DATOS
# ==========================================================

elif page == "Calidad de datos":

    st.header("Calidad de datos")

    st.caption(
        "Validación, consistencia, integridad y "
        "procedencia de la información."
    )

    for col, k in zip(
        st.columns(4),
        [
            "recibidos",
            "aceptados",
            "rechazados",
            "duplicados"
        ]
    ):
        col.metric(k.capitalize(), report[k])

    tasa = (
        report["aceptados"] / report["recibidos"]
        if report["recibidos"]
        else None
    )

    st.metric(
        "Tasa de aceptación de lectura",
        f"{tasa:.1%}" if tasa is not None else "N/D"
    )

    if tasa is not None:
        st.progress(tasa)

    st.caption(
        "La validación considera todos los registros "
        "de la fuente activa antes de aplicar los filtros."
    )

    if not issues.empty:

        st.subheader("Incidencias de validación")

        mostrar_tabla(issues)

        st.download_button(
            "Descargar incidencias",
            issues.to_csv(
                index=False
            ).encode("utf-8-sig"),
            "incidencias_lectura.csv",
            "text/csv"
        )

    izquierda, derecha = st.columns(2)

    with izquierda:

        st.subheader("Proceso ETL")

        if (
            report_folder
            and (
                report_folder / "reporte_calidad.json"
            ).is_file()
        ):

            try:

                reporte_etl = json.loads(
                    (
                        report_folder
                        / "reporte_calidad.json"
                    ).read_text(
                        encoding="utf-8-sig"
                    )
                )

                st.success(
                    "Reporte de extracción disponible."
                )

                with st.expander(
                    "Consultar reporte de extracción"
                ):
                    st.json(reporte_etl)

            except Exception:

                st.warning(
                    "No se pudo leer el reporte ETL."
                )

        else:

            st.caption(
                "El reporte de extracción no está "
                "vinculado a la fuente seleccionada."
            )

    with derecha:

        st.subheader("Integridad SHA-256")

        if report_folder:

            hashes = integridad(
                data, report_folder
            )

            if hashes.empty:

                st.caption(
                    "No se dispone de huellas digitales "
                    "para esta fuente."
                )

            else:

                coincidencias = int(
                    hashes["Estado"].eq("Coincide").sum()
                )

                st.metric(
                    "Comprobaciones coincidentes",
                    f"{coincidencias} de {len(hashes)}"
                )

                with st.expander(
                    "Consultar huellas digitales"
                ):

                    st.dataframe(
                        hashes,
                        hide_index=True,
                        width="stretch"
                    )

        else:

            st.caption(
                "Los archivos originales no están "
                "vinculados para comprobar su integridad."
            )

    st.divider()

    st.subheader("Procedencia de registros")

    mostrar_tabla(data)


# ==========================================================
# MODULO 6. TOMA DE DECISIONES
# ==========================================================

elif page == "Toma de decisiones":

    st.header("Apoyo a la toma de decisiones")

    st.caption(
        "Interpretación de los indicadores para orientar "
        "evaluaciones de conectividad en el área de estudio."
    )

    fijo = f[f.red == "Fija"].copy()
    movil = f[f.red == "Móvil"].copy()

    claves = (
        set(zip(fijo.quadkey, fijo.periodo))
        & set(zip(movil.quadkey, movil.periodo))
    )

    if claves:

        st.subheader("Diferencias entre redes")

        cols = st.columns(3)
        comparaciones = []

        for col, metric in zip(cols, METRICAS):

            ff = fijo[fijo[metric].notna()]
            mm = movil[movil[metric].notna()]

            pares = (
                set(zip(ff.quadkey, ff.periodo))
                & set(zip(mm.quadkey, mm.periodo))
            )

            ff = ff[
                [
                    k in pares
                    for k in zip(ff.quadkey, ff.periodo)
                ]
            ]

            mm = mm[
                [
                    k in pares
                    for k in zip(mm.quadkey, mm.periodo)
                ]
            ]

            x = ponderado(ff, metric)
            y = ponderado(mm, metric)

            if x is None or y is None:

                col.metric(
                    METRICAS[metric], "N/D"
                )

                continue

            diferencia = x - y

            col.metric(
                METRICAS[metric],
                f"{diferencia:+.2f} {UNIDADES[metric]}"
            )

            comparaciones.append({
                "Indicador": METRICAS[metric],
                "Internet fijo": round(x, 2),
                "Internet móvil": round(y, 2),
                "Diferencia fija - móvil": round(
                    diferencia, 2
                ),
                "Pares comparables": len(pares)
            })

        st.caption(
            "Diferencia entre los promedios ponderados de "
            "Internet fijo y móvil, utilizando observaciones "
            "de zonas y periodos comunes."
        )

        if comparaciones:

            st.dataframe(
                pd.DataFrame(comparaciones),
                hide_index=True,
                width="stretch"
            )

        st.subheader("Interpretación de resultados")

        for fila in comparaciones:

            indicador = fila["Indicador"]

            diferencia = fila[
                "Diferencia fija - móvil"
            ]

            if diferencia == 0:

                mensaje = (
                    "Ambas redes presentan el mismo "
                    "valor con la precisión mostrada."
                )

            elif "Latencia" in indicador:

                mejor = (
                    "fija" if diferencia < 0 else "móvil"
                )

                mensaje = (
                    f"La conexión {mejor} presenta "
                    "un menor tiempo de respuesta."
                )

            else:

                mejor = (
                    "fija" if diferencia > 0 else "móvil"
                )

                mensaje = (
                    f"La conexión {mejor} presenta una "
                    "mayor velocidad en esta comparación."
                )

            st.markdown(
                f"**{indicador}:** {mensaje}"
            )

    else:

        st.info(
            "Se requieren observaciones de ambas redes "
            "en zonas y periodos comunes para comparar "
            "sus indicadores directamente."
        )

    st.divider()

    st.subheader("Cobertura de información")

    a, b = st.columns(2)

    with a:

        st.metric(
            "Periodos disponibles",
            f.periodo.nunique()
        )

        if f.periodo.nunique() < 2:

            st.caption(
                "Cobertura temporal insuficiente "
                "para establecer tendencias."
            )

    with b:

        st.metric(
            "Zonas disponibles",
            f.quadkey.nunique()
        )

        if f.quadkey.nunique() < 2:

            st.caption(
                "Se requiere mayor cobertura para "
                "comparar diferentes zonas."
            )

    st.subheader("Evaluación y recomendaciones")

    st.write(
        "Los resultados permiten orientar la evaluación "
        "de alternativas de conectividad considerando "
        "la velocidad, el tiempo de respuesta y el "
        "volumen de mediciones disponibles."
    )

    st.write(
        "Para evaluar la infraestructura interna del ITO, "
        "se recomienda complementar esta información "
        "territorial con mediciones propias por edificio "
        "o área de servicio."
    )

    st.subheader("Detalle de observaciones")

    mostrar_tabla(
        agrupar(
            f, ["quadkey", "periodo", "red"]
        ).sort_values("pruebas")
    )


# ==========================================================
# EXPORTACION Y REFERENCIAS
# ==========================================================

st.divider()

st.download_button(
    "Descargar selección en CSV",
    f.to_csv(
        index=False
    ).encode("utf-8-sig"),
    "conectaito_seleccion.csv",
    "text/csv"
)

st.caption(
    "ConectaITO | Instituto Tecnológico de Oaxaca | "
    "Ingeniería en Sistemas Computacionales"
)

st.markdown(
    "Fuente de información: "
    "[Speedtest by Ookla Open Data]"
    "(https://github.com/teamookla/ookla-open-data)"
    " · "
    "[Licencia CC BY-NC-SA 4.0]"
    "(https://creativecommons.org/licenses/by-nc-sa/4.0/)"
)
