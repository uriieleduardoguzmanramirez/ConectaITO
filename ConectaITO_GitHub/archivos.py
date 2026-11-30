from pathlib import Path
import os, json, hashlib, shutil
import pandas as pd
from indicadores import validar, CLAVE, METRICAS
ROOT=Path(__file__).resolve().parent
CSV_NAME='cuadriculas_ookla_validadas.csv'

def encontrar_datos():
    local=ROOT/'datos'
    configured=os.environ.get('CONECTAITO_DATOS')
    candidates=([Path(configured)] if configured else [])+[local,ROOT.parent/'ConectaITO_Dashboard_Real'/'datos',ROOT.parent/'ConectaITO_Real'/'etl_salidas']
    return next((p for p in candidates if (p/CSV_NAME).is_file()),None)

def leer_csv(p):
    return pd.read_csv(p,dtype=str,encoding='utf-8-sig')

def leer_json_original(p,red):
    obj=json.loads(p.read_text(encoding='utf-8-sig')); rows=[]
    if not isinstance(obj,dict) or 'features' not in obj or obj.get('error'): raise ValueError('JSON no es una respuesta válida de ArcGIS')
    sha=hashlib.sha256(p.read_bytes()).hexdigest()
    for f in obj['features']:
        a=f['attributes']; rows.append(dict(quadkey=a.get('QuadKey'),anio=a.get('CalYear'),trimestre=a.get('CalQuarter'),tipo_red=red,descarga_mbps=a.get('AvgDown'),subida_mbps=a.get('AvgUp'),latencia_ms=a.get('AvgLat'),pruebas=a.get('Tests'),dispositivos=a.get('Devices'),archivo_origen=p.name,sha256_archivo=sha,fuente='Ookla / ArcGIS'))
    return pd.DataFrame(rows,columns=CLAVE+list(METRICAS)+['pruebas','dispositivos','archivo_origen','sha256_archivo','fuente'])

def integridad(df,folder):
    rows=[]
    if 'sha256_archivo' not in df or 'archivo_origen' not in df: return pd.DataFrame(rows)
    for _,r in df[['archivo_origen','sha256_archivo']].drop_duplicates().iterrows():
        name=str(r.archivo_origen).replace('\\','/').rsplit('/',1)[-1]; expected=str(r.sha256_archivo).lower(); p=folder/name
        actual=hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None
        rows.append({'Archivo':name,'SHA-256 esperado':expected,'SHA-256 calculado':actual,'Estado':'Coincide' if actual and actual==expected else ('No coincide' if actual else 'Archivo no disponible')})
    return pd.DataFrame(rows)

def cargar_json_carpeta(folder):
    parts=[]
    for name,red in [('01_arcgis_fijo.json','fijo'),('02_arcgis_movil.json','movil')]:
        p=folder/name
        if p.is_file(): parts.append(leer_json_original(p,red))
    if not parts: raise ValueError('No se encontraron respuestas ArcGIS originales')
    return pd.concat(parts,ignore_index=True)
