from pathlib import Path
import os
import pandas as pd
from consultas import MODELO_ESTRELLA, CONCILIACION

ROOT = Path(__file__).resolve().parent

def leer_sql(config):
    import psycopg
    from psycopg.rows import dict_row
    dsn = os.getenv('CONECTAITO_DSN','')
    kwargs = {} if dsn else dict(host=config.get('host','localhost'), port=int(config.get('port',5432)), dbname=config.get('dbname','conectaito_db'), user=config.get('user','postgres'), password=config.get('password',''))
    with psycopg.connect(dsn, **kwargs, connect_timeout=5, options='-c default_transaction_read_only=on', row_factory=dict_row) as conn:
        with conn.cursor() as cur:
            cur.execute(MODELO_ESTRELLA)
            df=pd.DataFrame(cur.fetchall(),columns=[c.name for c in cur.description])
            cur.execute(CONCILIACION)
            conciliacion=cur.fetchone()
    return df, conciliacion
