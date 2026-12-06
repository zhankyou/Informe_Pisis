# -*- coding: utf-8 -*-
import os
import time
from sqlalchemy import create_engine, MetaData, select, func
from dotenv import load_dotenv


def ejecutar_migracion():
    load_dotenv()

    print("⏳ Configurando conexiones...")

    # 1. Conexión Local
    db_user_loc = os.getenv("DB_USER", "postgres")
    db_pass_loc = os.getenv("DB_PASSWORD", "")
    db_host_loc = os.getenv("DB_HOST", "localhost")
    db_port_loc = os.getenv("DB_PORT", "5432")
    db_name_loc = os.getenv("DB_NAME", "aps_local_db")
    url_local = f"postgresql://{db_user_loc}:{db_pass_loc}@{db_host_loc}:{db_port_loc}/{db_name_loc}?client_encoding=utf8"
    engine_local = create_engine(url_local)

    # 2. Conexión Producción (Aiven/Render)
    db_url_aiven = os.getenv("DATABASE_URL")
    if not db_url_aiven:
        db_user_aiv = os.getenv("DB_USER_AIVEN", "")
        db_pass_aiv = os.getenv("DB_PASSWORD_AIVEN", "")
        db_host_aiv = os.getenv("DB_HOST_AIVEN", "")
        db_port_aiv = os.getenv("DB_PORT_AIVEN", "5432")
        db_name_aiv = os.getenv("DB_NAME_AIVEN", "")
        db_url_aiven = f"postgresql://{db_user_aiv}:{db_pass_aiv}@{db_host_aiv}:{db_port_aiv}/{db_name_aiv}?sslmode=require&client_encoding=utf8"
    elif db_url_aiven.startswith("postgres://"):
        db_url_aiven = db_url_aiven.replace("postgres://", "postgresql://", 1)

    # pool_pre_ping evita caída de conexiones ("server closed the connection unexpectedly")
    engine_nube = create_engine(db_url_aiven, pool_pre_ping=True, pool_recycle=300)

    # 3. Reflexión de Esquema Local
    metadata_local = MetaData()
    metadata_local.reflect(bind=engine_local)
    tablas = metadata_local.sorted_tables

    print(f"⚙️ Se detectaron {len(tablas)} tablas. Sincronizando estructura en la Nube...")
    metadata_local.create_all(bind=engine_nube)

    BATCH_SIZE = 5000
    SLEEP_TIME = 2

    print("📥 Iniciando Sincronización Inteligente (Smart Sync)...")

    for tabla in tablas:
        # Identificar columnas calculadas (GENERATED ALWAYS) para excluirlas del INSERT
        columnas_excluir = [col.name for col in tabla.columns if col.computed is not None]
        # Forzar exclusión de clave_natural por normativa de esquema PISIS
        if 'clave_natural' not in columnas_excluir and 'clave_natural' in tabla.columns:
            columnas_excluir.append('clave_natural')

        # Contar registros en origen
        with engine_local.connect() as conn_loc:
            src_count = conn_loc.scalar(select(func.count()).select_from(tabla))

        # Contar registros en destino
        with engine_nube.connect() as conn_nub:
            dst_count = conn_nub.scalar(select(func.count()).select_from(tabla))

        # Lógica de reanudación
        if src_count == 0:
            print(f"⏩ Tabla {tabla.name}: Vacía en origen. Saltando.")
            continue

        if src_count == dst_count:
            print(f"✅ Tabla {tabla.name}: Ya migrada ({dst_count}/{src_count} filas). Saltando.")
            continue

        if 0 < dst_count < src_count:
            print(
                f"⚠️ Tabla {tabla.name}: Migración incompleta detectada ({dst_count}/{src_count}). Limpiando para reiniciar tabla...")
            with engine_nube.begin() as conn_nub:
                conn_nub.execute(tabla.delete())

        print(f"\n📊 Procesando tabla: {tabla.name} ({src_count} registros esperados)")

        # Extracción e Inserción con casteo estricto a mappings
        with engine_local.connect().execution_options(stream_results=True) as conn_loc:
            # .mappings() garantiza que la iteración devuelva estructuras RowMapping (diccionarios)
            resultado = conn_loc.execute(tabla.select()).mappings()
            total_insertados = 0

            while True:
                lote = resultado.fetchmany(BATCH_SIZE)
                if not lote:
                    break

                # Filtrar columnas generadas
                datos = []
                for fila in lote:
                    fila_dict = dict(fila)
                    for col_ex in columnas_excluir:
                        fila_dict.pop(col_ex, None)
                    datos.append(fila_dict)

                # Transacción aislada por lote
                try:
                    with engine_nube.begin() as conn_nub:
                        conn_nub.execute(tabla.insert(), datos)
                except Exception as e:
                    print(f"❌ Error en la inserción del lote: {str(e)[:200]}")
                    raise e

                total_insertados += len(datos)
                print(f"  -> Lote enviado: {len(datos)} registros | Acumulado: {total_insertados}/{src_count}")

                time.sleep(SLEEP_TIME)

    print("\n✅ Sincronización hacia Aiven/Render completada con éxito.")


if __name__ == "__main__":
    ejecutar_migracion()