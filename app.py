from pathlib import Path
import json, os
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from indicadores import validar, ponderado, agrupar, historico_comparable, bounds, METRICAS
from archivos import ROOT, CSV_NAME, encontrar_datos, leer_csv, integridad
from conexion import leer_sql

st.set_page_config(page_title='ConectaITO 2.0',page_icon='📡',layout='wide')
COLORS={'Fija':'#087F8C','Móvil':'#E89A36'}
st.markdown('''<style>.block-container{padding-top:2rem;max-width:1450px} [data-testid="stMetric"]{background:white;border:1px solid #dce5ef;border-radius:13px;padding:14px 18px;min-height:112px} [data-testid="stMetricValue"]{font-size:1.75rem} .banner{background:linear-gradient(110deg,#142e4b,#146f7c);color:white;border-radius:16px;padding:22px 28px;margin-bottom:18px}.banner h1{font-size:2rem;color:white;margin:0}.banner p{margin:6px 0 0;color:#daedf2}.kicker{font-size:.72rem;font-weight:700;letter-spacing:.16em;color:#ade6e8}</style>''',unsafe_allow_html=True)

def figshow(fig):
    fig.update_layout(margin=dict(l=12,r=12,t=24,b=18),height=350,legend_title_text='Tipo de red',paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor='white')
    st.plotly_chart(fig,use_container_width=True)

def fmt(v,unit=''):
    return 'N/D' if v is None or pd.isna(v) else f'{v:,.2f} {unit}'.strip()

st.sidebar.title('📡 ConectaITO')
st.sidebar.caption('INTELIGENCIA TERRITORIAL · V2.0')
PUBLICO = os.environ.get('CONECTAITO_PUBLICO') == '1'
if PUBLICO:
    st.sidebar.caption('Demostración pública · datos publicados · solo lectura')
    mode='Archivos existentes'
    folder=ROOT/'datos' if (ROOT/'datos'/CSV_NAME).is_file() else None
else:
    mode=st.sidebar.radio('Fuente de información',['Archivos existentes','PostgreSQL'],help='La fuente seleccionada siempre se identifica. No se sustituye SQL silenciosamente por CSV.')
    folder=encontrar_datos()
conciliacion=None; report_folder=None
if mode=='PostgreSQL':
    try: secrets=dict(st.secrets.get('postgres',{}))
    except Exception: secrets={}
    with st.sidebar.expander('Conexión PostgreSQL',expanded=True):
        host=st.text_input('Servidor',secrets.get('host','localhost'))
        port=st.number_input('Puerto',min_value=1,max_value=65535,value=int(secrets.get('port',5432)))
        db=st.text_input('Base de datos',secrets.get('dbname','conectaito_db'))
        user=st.text_input('Usuario',secrets.get('user','postgres'))
        password=st.text_input('Contraseña',secrets.get('password',''),type='password')
        if os.getenv('CONECTAITO_DSN'): st.caption('Se utiliza CONECTAITO_DSN del entorno.')
        if st.button('Conectar / actualizar',use_container_width=True): st.session_state['sql_activo']=True
    if not st.session_state.get('sql_activo'):
        st.info('Configura la conexión y presiona Conectar / actualizar. La aplicación solo realiza consultas de lectura.'); st.stop()
    try:
        raw,conciliacion=leer_sql(dict(host=host,port=port,dbname=db,user=user,password=password))
    except Exception as e:
        st.error('No fue posible consultar PostgreSQL. Verifica el servicio, las credenciales y el esquema conectaito_dw.'); st.caption(type(e).__name__); st.stop()
    source='PostgreSQL · conectaito_dw'; source_kind='sql'
else:
    upload=None if PUBLICO else st.sidebar.file_uploader('CSV validado (opcional)',type=['csv'])
    if upload is not None:
        raw=leer_csv(upload); source='CSV cargado por el usuario'; source_kind='upload'
    elif folder:
        raw=leer_csv(folder/CSV_NAME); source='CSV publicado · datos/'+CSV_NAME if PUBLICO else 'CSV existente · '+str(folder); source_kind='csv'; report_folder=folder
    else:
        raw=leer_csv(ROOT/'datos'/'referencia_documentada.csv'); source='Copia de dos observaciones transcritas del informe'; source_kind='reference'
try: data,report,issues=validar(raw)
except Exception as e: st.error(f'No se pudo validar la estructura de los datos: {e}'); st.stop()

st.sidebar.markdown('---')
page=st.sidebar.radio('Módulos',['Resumen ejecutivo','Rendimiento','Histórico','Geografía','Calidad de datos','Toma de decisiones'])
st.sidebar.markdown('---')
years=sorted(data.anio.unique().tolist()); periods=sorted(data.periodo.unique().tolist()); grids=sorted(data.quadkey.unique().tolist()); reds=sorted(data.red.unique().tolist())
year=st.sidebar.multiselect('Año',years,default=years); period=st.sidebar.multiselect('Periodo',periods,default=periods); red=st.sidebar.multiselect('Red',reds,default=reds); grid=st.sidebar.multiselect('Cuadrícula',grids,default=grids)
f=data[data.anio.isin(year)&data.periodo.isin(period)&data.red.isin(red)&data.quadkey.isin(grid)].copy()
st.sidebar.caption('Ámbito territorial · No representa redes internas del ITO.')
st.markdown('<div class="banner"><div class="kicker">INSTITUTO TECNOLÓGICO DE OAXACA · SISTEMA DE APOYO A DECISIONES</div><h1>ConectaITO 2.0</h1><p>Rendimiento de Internet · análisis territorial y calidad de información</p></div>',unsafe_allow_html=True)
st.caption('Fuente activa: '+source)
if source_kind=='reference': st.warning('Modo de referencia documental: dos observaciones transcritas del informe, sin JSON originales para comprobar integridad. La cobertura histórica se ampliará con datos auténticos.' if PUBLICO else 'Modo de referencia documental: cifras transcritas del informe, sin JSON originales para comprobar integridad. Importa el CSV original o conecta PostgreSQL para la demostración definitiva.')
if report['rechazados'] or report['duplicados']: st.warning(f"La validación excluyó {report['rechazados']} registros rechazados y {report['duplicados']} duplicados. Consulta Calidad de datos.")
if conciliacion is not None:
    if conciliacion['relacional']==conciliacion['estrella']: st.caption(f"Conciliación de conteos SQL: {conciliacion['relacional']} = {conciliacion['estrella']}. No prueba igualdad de contenido.")
    else: st.warning(f"Conteos SQL distintos: relacional {conciliacion['relacional']}, estrella {conciliacion['estrella']}. Revisa la carga dimensional.")
if f.empty and page!='Calidad de datos': st.info('No hay observaciones para los filtros seleccionados. Cambia los filtros o importa nuevos datos.'); st.stop()

def compare(metric):
    agg=agrupar(f,['red']); fig=px.bar(agg,x='red',y=metric,color='red',text_auto='.2f',color_discrete_map=COLORS,labels={'red':'Tipo de red',metric:METRICAS[metric]},hover_data=['pruebas','observaciones']); fig.update_layout(showlegend=False); figshow(fig)

def kpis():
    for c,(metric,unit) in zip(st.columns(3),[('descarga_mbps','Mbps'),('subida_mbps','Mbps'),('latencia_ms','ms')]): c.metric(METRICAS[metric].split(' (')[0]+' ponderada',fmt(ponderado(f,metric),unit))
    for c,label,value in zip(st.columns(4),['Pruebas reportadas','Observaciones','Cuadrículas','Periodos'],[int(f.pruebas.sum()),len(f),f.quadkey.nunique(),f.periodo.nunique()]): c.metric(label,f'{value:,}')
    st.caption('Las medias ponderan cada observación por su número de pruebas; latencia excluye valores nulos. Las pruebas son conteos agregados, no filas individuales.')

if page=='Resumen ejecutivo':
    st.header('Resumen ejecutivo'); kpis(); st.subheader('Comparación por tipo de red')
    a,b=st.columns(2)
    with a: compare('descarga_mbps')
    with b: compare('subida_mbps')
    st.subheader('Observaciones seleccionadas'); st.dataframe(f[['quadkey','periodo','red',*METRICAS,'pruebas','dispositivos']],hide_index=True,use_container_width=True)
elif page=='Rendimiento':
    st.header('Rendimiento de Internet'); kpis()
    metric=st.selectbox('Indicador a comparar',list(METRICAS),format_func=METRICAS.get)
    compare(metric); st.subheader('Comparación territorial por red'); agg=agrupar(f,['quadkey','red']); figshow(px.bar(agg,x='quadkey',y=metric,color='red',barmode='group',color_discrete_map=COLORS,labels={'quadkey':'Cuadrícula',metric:METRICAS[metric]},hover_data=['pruebas','observaciones']))
    st.dataframe(agg,hide_index=True,use_container_width=True)
elif page=='Histórico':
    st.header('Evolución histórica'); metric=st.selectbox('Indicador',list(METRICAS),format_func=METRICAS.get)
    if f.periodo.nunique()<2: st.info('Solo hay un trimestre disponible. Se requieren al menos dos periodos para analizar cambios históricos. No se generan tendencias ficticias.')
    else:
        agg=agrupar(f,['periodo','red']); figshow(px.line(agg,x='periodo',y=metric,color='red',markers=True,color_discrete_map=COLORS,labels={'periodo':'Trimestre',metric:METRICAS[metric]},hover_data=['pruebas','observaciones'])); st.caption('La cobertura de cuadrículas puede cambiar entre periodos; la serie agregada es descriptiva.')
        st.subheader('Variación trimestral con cobertura comparable'); variation=historico_comparable(f,metric)
        if variation.empty: st.info('No hay trimestres consecutivos con cuadrículas comunes para este indicador.')
        else: st.dataframe(variation.round(3),hide_index=True,use_container_width=True)
    st.dataframe(agrupar(f,['periodo','red']),hide_index=True,use_container_width=True)
elif page=='Geografía':
    st.header('Análisis geográfico'); metric=st.selectbox('Indicador territorial',list(METRICAS),format_func=METRICAS.get)
    g=agrupar(f,['quadkey']); coords=[bounds(q) for q in g.quadkey]; g['lon']=[(v[0]+v[2])/2 for v in coords]; g['lat']=[(v[1]+v[3])/2 for v in coords]
    st.caption('El mapa representa los polígonos derivados del QuadKey, no edificios ni puntos individuales de pruebas. La referencia del ITO no delimita su campus.')
    fig=go.Figure()
    for i,r in g.iterrows():
        w,s,e,n=coords[i]; val=r[metric]; fig.add_trace(go.Scatter(x=[w,e,e,w,w],y=[s,s,n,n,s],mode='lines',fill='toself',fillcolor='rgba(8,127,140,.20)',line=dict(color='#087F8C'),name=r.quadkey,hoveron='fills',text=f'{r.quadkey}<br>{METRICAS[metric]}: {fmt(val)}<br>Pruebas: {r.pruebas}',hoverinfo='text',showlegend=False))
    known=g[g[metric].notna()]; unknown=g[g[metric].isna()]
    if not known.empty: fig.add_trace(go.Scatter(x=known.lon,y=known.lat,mode='markers',marker=dict(size=12,color=known[metric],colorscale='Teal',showscale=True,colorbar=dict(title=METRICAS[metric])),text=known.quadkey,hoverinfo='text',showlegend=False))
    if not unknown.empty: fig.add_trace(go.Scatter(x=unknown.lon,y=unknown.lat,mode='markers',marker=dict(size=10,color='#64748b',symbol='x'),text=unknown.quadkey+' · N/D',hoverinfo='text',showlegend=False))
    fig.update_xaxes(title='Longitud'); fig.update_yaxes(title='Latitud',scaleanchor='x',scaleratio=1); figshow(fig)
    if st.checkbox('Mostrar mapa base en línea',value=False): st.map(g[['lat','lon']],zoom=12)
    st.dataframe(g,hide_index=True,use_container_width=True)
elif page=='Calidad de datos':
    st.header('Calidad, procedencia y ETL'); st.caption('Validación de lectura del dashboard para la fuente completa, independiente de los filtros. No equivale necesariamente a la bitácora de extracción original.')
    for c,k in zip(st.columns(4),['recibidos','aceptados','rechazados','duplicados']): c.metric(k.capitalize(),report[k])
    st.metric('Tasa de aceptación de lectura',f"{report['aceptados']/report['recibidos']:.1%}" if report['recibidos'] else 'N/D')
    if not issues.empty: st.dataframe(issues,hide_index=True,use_container_width=True); st.download_button('Descargar incidencias de lectura',issues.to_csv(index=False).encode('utf-8-sig'),'incidencias_lectura.csv','text/csv')
    st.subheader('Reporte del ETL original')
    if report_folder and (report_folder/'reporte_calidad.json').is_file():
        try: st.json(json.loads((report_folder/'reporte_calidad.json').read_text(encoding='utf-8-sig')),expanded=False)
        except Exception: st.warning('No se pudo interpretar el reporte original.')
    else: st.info('No hay un reporte del ETL original vinculado a esta fuente. Los conteos anteriores corresponden a la validación de lectura.')
    st.subheader('Comprobación SHA-256')
    if report_folder:
        hashes=integridad(data,report_folder)
        if hashes.empty: st.info('El CSV no contiene los campos de archivo y huella requeridos para verificar los JSON.')
        else: st.dataframe(hashes,hide_index=True,use_container_width=True)
    else: st.info('Sin JSON originales y huellas esperadas vinculadas a la fuente activa, no se afirma integridad verificada.')
    st.subheader('Procedencia de registros'); st.dataframe(data,hide_index=True,use_container_width=True)
elif page=='Toma de decisiones':
    st.header('Apoyo a la toma de decisiones'); st.caption('Hallazgos descriptivos de la selección actual. No constituyen diagnósticos de infraestructura interna ni pruebas causales.')
    for metric,label in METRICAS.items():
        by=agrupar(f,['red']).set_index('red')
        if {'Fija','Móvil'}.issubset(by.index) and pd.notna(by.loc['Fija',metric]) and pd.notna(by.loc['Móvil',metric]):
            # Compare only matched cells and periods.
            fixed=f[f.red=='Fija']; mobile=f[f.red=='Móvil']; keys=set(zip(fixed.quadkey,fixed.periodo))&set(zip(mobile.quadkey,mobile.periodo)); fixed=fixed[[k in keys for k in zip(fixed.quadkey,fixed.periodo)]]; mobile=mobile[[k in keys for k in zip(mobile.quadkey,mobile.periodo)]]
            if keys:
                x=ponderado(fixed,metric); y=ponderado(mobile,metric)
                if x is not None and y is not None: st.markdown(f'**{label}:** fija {x:.2f}; móvil {y:.2f}; diferencia fija − móvil {x-y:+.2f} en {len(keys)} pares territoriales y temporales.'); st.caption('Acción sugerida: contrastar con mediciones adicionales antes de seleccionar o modificar una conexión.')
    if f.periodo.nunique()<2: st.info('No se dispone de evidencia temporal suficiente para recomendar acciones basadas en tendencias.')
    if f.quadkey.nunique()<2: st.info('No es posible priorizar zonas por comparación territorial: solo se dispone de una cuadrícula.')
    st.subheader('Cobertura y muestra'); agg=agrupar(f,['quadkey','periodo','red']); st.dataframe(agg.sort_values('pruebas'),hide_index=True,use_container_width=True); st.caption('Prioriza la verificación de observaciones con menor número de pruebas; no se aplica un umbral de calidad arbitrario.')
    st.markdown('**Siguiente acción:** obtener mediciones propias por edificio si se requiere evaluar la infraestructura del ITO.')

st.divider(); st.download_button('Descargar selección en CSV',f.to_csv(index=False).encode('utf-8-sig'),'conectaito_seleccion.csv','text/csv'); st.caption('ConectaITO 2.0 · Fuente de rendimiento: Ookla Open Data / ArcGIS · Uso académico. No se generan observaciones sintéticas.')
st.markdown('Datos: [Speedtest by Ookla Open Data](https://github.com/teamookla/ookla-open-data) · [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) · Consulta de referencia: 19 de noviembre de 2026; periodo 2026-T1.')
