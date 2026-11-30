# Consulta de solo lectura del modelo estrella documentado.
MODELO_ESTRELLA = '''
SELECT u.quadkey, p.anio, p.trimestre, t.codigo AS tipo_red,
       h.descarga_mbps, h.subida_mbps, h.latencia_ms, h.pruebas,
       h.dispositivos, f.fuente, f.recurso, u.municipio, u.entidad,
       h.id_registro_origen
FROM conectaito_dw.hecho_velocidad h
JOIN conectaito_dw.dim_periodo p ON p.sk_periodo=h.sk_periodo
JOIN conectaito_dw.dim_ubicacion u ON u.sk_ubicacion=h.sk_ubicacion
JOIN conectaito_dw.dim_tipo_red t ON t.sk_tipo=h.sk_tipo
JOIN conectaito_dw.dim_fuente f ON f.sk_fuente=h.sk_fuente
ORDER BY p.anio,p.trimestre,u.quadkey,t.codigo;
'''
CONCILIACION = '''SELECT (SELECT COUNT(*) FROM conectaito_real.registro_velocidad) AS relacional,
 (SELECT COUNT(*) FROM conectaito_dw.hecho_velocidad) AS estrella;'''
