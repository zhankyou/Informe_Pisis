# -*- coding: utf-8 -*-
import os
import requests
from dotenv import load_dotenv


def probar_conexion_telegram():
    # Cargar variables de entorno locales
    load_dotenv()

    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()

    print("==================================================")
    print("      TEST DE DIAGNÓSTICO: API TELEGRAM           ")
    print("==================================================")

    if not token or not chat_id:
        print("❌ ERROR CRÍTICO: Las variables TELEGRAM_BOT_TOKEN o TELEGRAM_CHAT_ID no están definidas.")
        return

    print(f"[*] Validando TOKEN   : {token[:8]}...{token[-4:]}")
    print(f"[*] Validando CHAT_ID : {chat_id}")
    print("[*] Conectando con los servidores de Telegram...\n")

    url = f"https://api.telegram.org/bot{token}/sendMessage"

    # Parámetro solicitado para el test
    nombre_responsable = "ADMINISTRADOR DEL SISTEMA (PRUEBA DE CONEXIÓN)"
    mensaje = f"Nuevo Registro procesado por {nombre_responsable}"

    payload = {
        "chat_id": chat_id,
        "text": mensaje,
        "parse_mode": "Markdown"
    }

    try:
        res = requests.post(url, json=payload, timeout=10)
        res.raise_for_status()
        print("✅ ÉXITO ABSOLUTO: El mensaje fue entregado.")
        print("-> Por favor, revisa tu aplicación de Telegram en este momento.")

    except requests.exceptions.HTTPError as err:
        print(f"❌ CÓDIGO DE ERROR: {res.status_code}")
        if res.status_code == 403:
            print("\n[DIAGNÓSTICO 403 FORBIDDEN]")
            print("- Causa: El bot está bloqueado por el usuario o nunca se ha iniciado el chat.")
            print("- Solución estricta:")
            print("  1. Abre Telegram en el celular o PC.")
            print("  2. Busca tu bot.")
            print("  3. Presiona 'Iniciar' o envíale el comando: /start")
            print("  4. Vuelve a ejecutar este script.")
        elif res.status_code == 400:
            print("\n[DIAGNÓSTICO 400 BAD REQUEST]")
            print(f"- Causa: El CHAT_ID '{chat_id}' es incorrecto o no corresponde a una cuenta válida.")
        else:
            print(f"Detalle del servidor: {res.text}")

    except Exception as e:
        print(f"❌ FALLA DE RED LOCAL: {e}")


if __name__ == "__main__":
    probar_conexion_telegram()