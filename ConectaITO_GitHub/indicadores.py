import pandas as pd
import numpy as np
import math

CLAVE=['quadkey','anio','trimestre','tipo_red']
METRICAS={'descarga_mbps':'Descarga (Mbps)','subida_mbps':'Subida (Mbps)','latencia_ms':'Latencia (ms)'}
ALIAS={'quadkey':['quadkey','quad_key','cuadricula'],'anio':['anio','año','calyear','year'],'trimestre':['trimestre','calquarter','quarter'],'tipo_red':['tipo_red','red','tipo_conexion','network_type','tipo'],'descarga_mbps':['descarga_mbps','avgdown'],'subida_mbps':['subida_mbps','avgup'],'latencia_ms':['latencia_ms','avglat'],'pruebas':['pruebas','tests','total_pruebas'],'dispositivos':['dispositivos','devices'],'archivo_origen':['archivo_origen','archivo','archivo_crudo'],'sha256_archivo':['sha256_archivo','sha256','hash_sha256']}

def validar(df):
    df=df.copy(); df.columns=[str(c).strip().lower() for c in df.columns]
    for canonical, aliases in ALIAS.items():
        if canonical not in df:
            found=next((a for a in aliases if a in df),None)
            if found: df=df.rename(columns={found:canonical})
    mandatory=CLAVE+['descarga_mbps','subida_mbps','pruebas']
    missing=[c for c in mandatory if c not in df]
    if missing: raise ValueError('Columnas obligatorias ausentes: '+', '.join(missing))
    for c in ['latencia_ms','dispositivos']:
        if c not in df: df[c]=np.nan
    original=df.copy()
    df['quadkey']=df.quadkey.astype('string').str.strip()
    df['tipo_red']=df.tipo_red.astype('string').str.strip().str.lower().replace({'fixed':'fijo','mobile':'movil','móvil':'movil','internet fijo':'fijo','internet móvil':'movil','internet movil':'movil'})
    num=['anio','trimestre','descarga_mbps','subida_mbps','latencia_ms','pruebas','dispositivos']
    for c in num: df[c]=pd.to_numeric(df[c],errors='coerce')
    valid=df.quadkey.str.fullmatch(r'[0-3]{1,30}').fillna(False)&df.tipo_red.isin(['fijo','movil'])
    valid &= df.anio.between(2019,2100)&(df.anio%1==0)&df.trimestre.isin([1,2,3,4])
    for c in ['descarga_mbps','subida_mbps','pruebas']:
        valid &= np.isfinite(df[c]) & (df[c]>=0)
    valid &= (df.pruebas>0)&(df.pruebas%1==0)
    for c in ['latencia_ms','dispositivos']:
        absent=original[c].isna()|original[c].astype(str).str.strip().eq('')
        valid &= absent | (np.isfinite(df[c]) & (df[c]>=0))
    valid &= df.dispositivos.isna()|(df.dispositivos%1==0)
    valid=valid.fillna(False)
    rejected=original.loc[~valid].copy(); rejected['motivo']='Campo inválido, incompleto o fuera de dominio'
    ok=df.loc[valid].copy()
    dup=ok.duplicated(CLAVE,keep='first')
    # Si una clave se repite con valores diferentes, se excluyen todas sus versiones.
    conflict_keys=ok.groupby(CLAVE,dropna=False)[list(METRICAS)+['pruebas','dispositivos']].nunique(dropna=False).gt(1).any(axis=1)
    conflict_index=set(conflict_keys[conflict_keys].index)
    conflict=pd.Series([tuple(v) in conflict_index for v in ok[CLAVE].itertuples(index=False,name=None)],index=ok.index,dtype=bool)
    duplicates=ok.loc[dup & ~conflict].copy(); duplicates['motivo']='Clave repetida; métricas coincidentes'
    conflicts=ok.loc[conflict].copy(); conflicts['motivo']='Versiones contradictorias de la misma clave; revisar fuente'
    ok=ok.loc[~dup & ~conflict].copy()
    for c in ['anio','trimestre','pruebas']: ok[c]=ok[c].astype(int)
    ok['periodo']=ok.anio.astype(str)+'-T'+ok.trimestre.astype(str)
    ok['red']=ok.tipo_red.map({'fijo':'Fija','movil':'Móvil'})
    parts=[x for x in [rejected,duplicates,conflicts] if not x.empty]
    issues=pd.concat(parts,ignore_index=True) if parts else rejected.iloc[:0].copy()
    report=dict(recibidos=len(df),aceptados=len(ok),rechazados=len(rejected)+len(conflicts),duplicados=len(duplicates),conflictos=len(conflicts))
    return ok, report, issues

def ponderado(df, col):
    use=df.loc[df[col].notna() & df.pruebas.gt(0)]
    return float((use[col]*use.pruebas).sum()/use.pruebas.sum()) if len(use) else None

def agrupar(df, cols):
    rows=[]
    for key,g in df.groupby(cols,sort=True):
        if not isinstance(key,tuple): key=(key,)
        row=dict(zip(cols,key)); row.update({c:ponderado(g,c) for c in METRICAS}); row.update(pruebas=int(g.pruebas.sum()),observaciones=len(g)); rows.append(row)
    return pd.DataFrame(rows,columns=list(cols)+list(METRICAS)+['pruebas','observaciones'])

def historico_comparable(df, col):
    # Variación entre trimestres consecutivos, usando las mismas cuadrículas.
    rows=[]
    for red,g in df.groupby('red'):
        periods=sorted(g.periodo.unique())
        for a,b in zip(periods,periods[1:]):
            ia=int(a[:4])*4+int(a[-1]); ib=int(b[:4])*4+int(b[-1]);
            if ib-ia!=1: continue
            ga=g[(g.periodo==a)&g[col].notna()]; gb=g[(g.periodo==b)&g[col].notna()]
            common=set(ga.quadkey)&set(gb.quadkey)
            if not common: continue
            va=ponderado(ga[ga.quadkey.isin(common)],col); vb=ponderado(gb[gb.quadkey.isin(common)],col)
            rows.append({'Red':red,'Anterior':a,'Actual':b,'Cuadrículas comunes':len(common),'Valor anterior':va,'Valor actual':vb,'Variación %':(vb/va-1)*100 if va else None})
    return pd.DataFrame(rows)

def bounds(q):
    x=y=0; n=len(q)
    for i,ch in enumerate(q):
        mask=1<<(n-i-1); d=int(ch)
        if d&1: x|=mask
        if d&2: y|=mask
    scale=2**n
    lon=lambda a: a/scale*360-180
    lat=lambda a: math.degrees(math.atan(math.sinh(math.pi*(1-2*a/scale))))
    return lon(x),lat(y+1),lon(x+1),lat(y)
