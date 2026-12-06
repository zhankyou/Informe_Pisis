# -*- coding: utf-8 -*-
import os
import logging
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

logging.basicConfig(level=logging.INFO, format='%(asctime)s | [%(levelname)s] | %(message)s')

def inicializar_base_datos():
    load_dotenv()

    # Construcción dinámica de la URL usando tus variables actuales
    user = os.getenv("DB_USER", "postgres")
    password = os.getenv("DB_PASSWORD", "")
    host = os.getenv("DB_HOST", "127.0.0.1")
    port = os.getenv("DB_PORT", "5432")
    db_name = os.getenv("DB_NAME", "postgres")

    if not password:
        logging.error("CRÍTICO: No se encontró DB_PASSWORD en el archivo .env. Verifica tus credenciales.")
        return

    db_url = f"postgresql://{user}:{password}@{host}:{port}/{db_name}"
    logging.info(f"Conectando al host {host}...")

    engine = create_engine(db_url)

    query_crear_tablas = text("""
    CREATE TABLE IF NOT EXISTS territorios_cobertura (
        territorio VARCHAR(3) PRIMARY KEY,
        codigo_ingreso VARCHAR(8) UNIQUE NOT NULL,
        intentos_fallidos INT DEFAULT 0,
        bloqueado BOOLEAN DEFAULT FALSE
    );

    CREATE TABLE IF NOT EXISTS indicadores_cobertura (
        id SERIAL PRIMARY KEY,
        territorio VARCHAR(3) REFERENCES territorios_cobertura(territorio),
        mes VARCHAR(20) NOT NULL,
        id_indicador INT NOT NULL,
        numerador FLOAT,
        denominador FLOAT,
        porcentaje FLOAT,
        observaciones VARCHAR(500),
        UNIQUE(territorio, mes, id_indicador)
    );
    """)

    territorios_data = [
        {'t': 'T01', 'c': '84729103'}, {'t': 'T02', 'c': '19384756'}, {'t': 'T03', 'c': '56291048'}, {'t': 'T04', 'c': '38475019'},
        {'t': 'T05', 'c': '92837465'}, {'t': 'T06', 'c': '47582910'}, {'t': 'T07', 'c': '10293847'}, {'t': 'T08', 'c': '58473920'},
        {'t': 'T09', 'c': '29384756'}, {'t': 'T10', 'c': '74859201'}, {'t': 'T11', 'c': '30495867'}, {'t': 'T12', 'c': '85940312'},
        {'t': 'T13', 'c': '40596871'}, {'t': 'T14', 'c': '95041326'}, {'t': 'T15', 'c': '51602738'}, {'t': 'T16', 'c': '06713849'},
        {'t': 'T17', 'c': '62804951'}, {'t': 'T18', 'c': '17956082'}, {'t': 'T19', 'c': '73061594'}, {'t': 'T20', 'c': '28174905'},
        {'t': 'T21', 'c': '84295016'}, {'t': 'T22', 'c': '39506127'}, {'t': 'T23', 'c': '95617238'}, {'t': 'T24', 'c': '50728349'},
        {'t': 'T25', 'c': '06839451'}, {'t': 'T26', 'c': '61940572'}, {'t': 'T27', 'c': '17058693'}, {'t': 'T28', 'c': '72169804'},
        {'t': 'T29', 'c': '28370915'}, {'t': 'T30', 'c': '83481026'}, {'t': 'T31', 'c': '39592147'}, {'t': 'T32', 'c': '94603258'},
        {'t': 'T33', 'c': '50714369'}, {'t': 'T34', 'c': '05825471'}, {'t': 'T35', 'c': '61936582'}, {'t': 'T36', 'c': '17047693'},
        {'t': 'T37', 'c': '72158904'}, {'t': 'T38', 'c': '28369015'}, {'t': 'T39', 'c': '83470126'}, {'t': 'T40', 'c': '39581247'},
        {'t': 'T41', 'c': '94692358'}, {'t': 'T42', 'c': '50803469'}, {'t': 'T43', 'c': '05914571'}, {'t': 'T44', 'c': '61025682'},
        {'t': 'T45', 'c': '17236894'}, {'t': 'T46', 'c': '72348905'}, {'t': 'T47', 'c': '28459016'}, {'t': 'T48', 'c': '83560127'},
        {'t': 'T49', 'c': '39671248'}, {'t': 'T50', 'c': '94782350'}, {'t': 'T51', 'c': '50893461'}, {'t': 'T52', 'c': '05904572'},
        {'t': 'T53', 'c': '61015683'}, {'t': 'T54', 'c': '17126794'}, {'t': 'T55', 'c': '72237805'}, {'t': 'T56', 'c': '28348916'},
        {'t': 'T57', 'c': '84459027'}, {'t': 'T58', 'c': '39560138'}, {'t': 'T59', 'c': '95671240'}, {'t': 'T60', 'c': '51782351'},
        {'t': 'T61', 'c': '06893462'}, {'t': 'T62', 'c': '62004573'}, {'t': 'T63', 'c': '17115684'}, {'t': 'T64', 'c': '73226795'}
    ]

    query_insertar = text("""
        INSERT INTO territorios_cobertura (territorio, codigo_ingreso, intentos_fallidos, bloqueado)
        VALUES (:t, :c, 0, FALSE)
        ON CONFLICT (territorio) DO NOTHING;
    """)

    try:
        with engine.begin() as conn:
            logging.info("Validando y creando tablas de Indicadores PISIS...")
            conn.execute(query_crear_tablas)

            logging.info("Sincronizando 64 territorios y pines de acceso...")
            for data in territorios_data:
                conn.execute(query_insertar, data)

        logging.info("EJECUCIÓN EXITOSA: Base de datos configurada e instanciada.")
    except Exception as e:
        logging.error(f"Falla técnica durante la instanciación: {e}")

if __name__ == "__main__":
    inicializar_base_datos()