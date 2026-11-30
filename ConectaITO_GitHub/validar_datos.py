from archivos import ROOT, CSV_NAME, encontrar_datos, leer_csv, integridad
from indicadores import validar
import json
if __name__=='__main__':
    folder=encontrar_datos()
    p=folder/CSV_NAME if folder else ROOT/'datos'/'referencia_documentada.csv'
    print('Fuente:',p)
    if folder is None: print('AVISO: referencia documental, no se comprueba origen.')
    df,r,issues=validar(leer_csv(p)); print(json.dumps(r,ensure_ascii=False,indent=2))
    if folder:
        h=integridad(df,folder)
        print(h[['Archivo','Estado']].to_string(index=False) if not h.empty else 'No hay huellas esperadas disponibles en el CSV.')
    if not issues.empty: print(issues.to_string(index=False))
