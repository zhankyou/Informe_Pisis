# -*- coding: utf-8 -*-
import os
from flask import Blueprint, request, jsonify
from sqlalchemy import text
from modulos.nucleo.db import engine
from modulos.nucleo.respuestas import error_interno

# Importación de submódulos
from modulos.cronograma.mensual import registrar_rutas_mensual
from modulos.cronograma.diario_vacunacion import registrar_rutas_diario

cronograma_bp = Blueprint('cronograma', __name__)


# --- CATÁLOGO DE ACTIVIDADES ---
@cronograma_bp.route('/api/cronograma/actividades', methods=['GET'])
def get_actividades():
    try:
        with engine.connect() as conn:
            rows = conn.execute(text("SELECT id, nombre FROM cro_actividades ORDER BY id ASC")).mappings().fetchall()
        return jsonify({"status": "success", "data": [dict(r) for r in rows]}), 200
    except Exception as e:
        return error_interno(e)

@cronograma_bp.route('/api/cronograma/actividades', methods=['POST'])
def save_actividad():
    nombre = request.json.get('nombre', '').strip().upper()
    if not nombre:
        return jsonify({"status": "error", "msg": "El nombre de la actividad es obligatorio."}), 400
    try:
        with engine.begin() as conn:
            conn.execute(text("INSERT INTO cro_actividades (nombre) VALUES (:n)"), {"n": nombre})
        return jsonify({"status": "success", "msg": "Actividad registrada exitosamente."}), 200
    except Exception as e:
        return error_interno(e)

# Inyección de rutas delegadas
registrar_rutas_mensual(cronograma_bp)
registrar_rutas_diario(cronograma_bp)